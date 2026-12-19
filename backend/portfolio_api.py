"""Same-origin account and investment endpoints."""
from datetime import date as Date
import re
import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from .portfolio import MAX_AMOUNT_MINOR, SESSION_AGE, fund_prices, tracking


COOKIE = 'fundscope_session'


def mutation(request: Request):
    if request.headers.get('X-Fundscope-Request') != '1':
        raise HTTPException(403, 'Request verification failed.')


async def credentials(request: Request):
    try:
        payload = await request.json()
    except ValueError:
        raise HTTPException(400, 'Enter a username and password.') from None
    if not isinstance(payload, dict):
        raise HTTPException(400, 'Enter a username and password.')
    username, password = payload.get('username'), payload.get('password')
    if not isinstance(username, str) or not isinstance(password, str):
        raise HTTPException(400, 'Enter a username and password.')
    username = username.strip().lower()
    if not re.fullmatch(r'[a-z0-9_-]{3,32}', username) or not 12 <= len(password) <= 128:
        raise HTTPException(400, 'Use a 3–32 character username and a 12–128 character password.')
    try:
        password.encode()
    except UnicodeEncodeError:
        raise HTTPException(400, 'Enter a valid password.') from None
    return username, password


class InvestmentInput(BaseModel):
    fund_id: str = Field(min_length=1, max_length=128)
    amount_minor: int = Field(strict=True, ge=1, le=MAX_AMOUNT_MINOR)
    date: Date


def portfolio_router(store, get_funds):
    router = APIRouter(prefix='/api')

    def optional_account(request: Request, response: Response):
        response.headers['Cache-Control'] = 'no-store'
        return store.account(request.cookies.get(COOKIE))

    def require_account(account=Depends(optional_account)):
        if account is None:
            raise HTTPException(401, 'Log in to access your investments.')
        return account

    def sign_in(request, response, account_id, username):
        token = store.start_session(account_id, request.cookies.get(COOKIE))
        response.headers['Cache-Control'] = 'no-store'
        response.set_cookie(COOKIE, token, max_age=SESSION_AGE, httponly=True,
                            samesite='strict', secure=request.url.scheme == 'https')
        return {'username': username}

    @router.get('/account')
    def account(current=Depends(optional_account)):
        return {'username': current['username'] if current else None}

    @router.post('/account/register', status_code=201, dependencies=[Depends(mutation)])
    def register(request: Request, response: Response, login=Depends(credentials)):
        username, password = login
        try:
            account_id = store.register(username, password)
        except sqlite3.IntegrityError:
            raise HTTPException(409, 'That username is already in use.') from None
        return sign_in(request, response, account_id, username)

    @router.post('/account/login', dependencies=[Depends(mutation)])
    def login(request: Request, response: Response, login=Depends(credentials)):
        username, password = login
        account_id = store.authenticate(username, password)
        if account_id is None:
            raise HTTPException(401, 'Username or password is incorrect.')
        return sign_in(request, response, account_id, username)

    @router.post('/account/logout', dependencies=[Depends(mutation)])
    def logout(request: Request, response: Response):
        token = request.cookies.get(COOKIE)
        if token:
            store.end_session(token)
        response.delete_cookie(COOKIE, httponly=True, samesite='strict',
                               secure=request.url.scheme == 'https')
        response.headers['Cache-Control'] = 'no-store'
        return {'username': None}

    @router.get('/investments')
    def investments(account=Depends(require_account)):
        funds = get_funds()
        return [tracking(item, funds) for item in store.investments(account['id'])]

    @router.post('/investments', status_code=201, dependencies=[Depends(mutation)])
    def save(investment: InvestmentInput, account=Depends(require_account)):
        rows = get_funds().get(investment.fund_id, [])
        start = investment.date.isoformat()
        if start not in fund_prices(rows):
            raise HTTPException(422, 'Choose a reported price date for this fund.')
        investment_id = store.save(account['id'], investment.fund_id, investment.amount_minor, start)
        return {'id': investment_id}

    @router.delete('/investments/{investment_id}', dependencies=[Depends(mutation)])
    def remove(investment_id: int, account=Depends(require_account)):
        if not 0 < investment_id <= 2**63 - 1 or not store.remove(account['id'], investment_id):
            raise HTTPException(404, 'Investment not found.')
        return {'id': investment_id}

    return router
