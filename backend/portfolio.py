"""Account storage and price-based investment tracking."""
from contextlib import closing, contextmanager
from hashlib import scrypt, sha256
from hmac import compare_digest
from secrets import token_bytes, token_urlsafe
import sqlite3
import time


SESSION_AGE = 7 * 24 * 60 * 60
MAX_AMOUNT_MINOR = 100_000_000_000
_DUMMY_SALT = bytes(16)


def password_hash(password, salt):
    return scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)


def token_hash(token):
    return sha256(token.encode()).digest()


class Portfolio:
    def __init__(self, path):
        self.path = path

    @contextmanager
    def connect(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute('PRAGMA foreign_keys=ON')
            yield db

    def initialize(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS accounts (
                    id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL,
                    salt BLOB NOT NULL, password_hash BLOB NOT NULL
                );
                CREATE TABLE IF NOT EXISTS sessions (
                    token_hash BLOB PRIMARY KEY, account_id INTEGER NOT NULL REFERENCES accounts(id),
                    expires INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS investments (
                    id INTEGER PRIMARY KEY, account_id INTEGER NOT NULL REFERENCES accounts(id),
                    fund_id TEXT NOT NULL, amount_minor INTEGER NOT NULL, date TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS investments_account_idx ON investments(account_id);
            """)

    def register(self, username, password):
        salt = token_bytes(16)
        hashed = password_hash(password, salt)
        with self.connect() as db:
            account_id = db.execute('INSERT INTO accounts(username,salt,password_hash) VALUES(?,?,?)',
                                    (username, salt, hashed)).lastrowid
        return account_id

    def authenticate(self, username, password):
        with self.connect() as db:
            account = db.execute('SELECT * FROM accounts WHERE username=?', (username,)).fetchone()
        actual = password_hash(password, account['salt'] if account else _DUMMY_SALT)
        if account and compare_digest(actual, account['password_hash']):
            return account['id']
        return None

    def start_session(self, account_id, previous=None):
        token = token_urlsafe(32)
        now = int(time.time())
        with self.connect() as db:
            db.execute('DELETE FROM sessions WHERE expires<=?', (now,))
            if previous:
                db.execute('DELETE FROM sessions WHERE token_hash=?', (token_hash(previous),))
            db.execute('INSERT INTO sessions VALUES(?,?,?)', (token_hash(token), account_id, now + SESSION_AGE))
        return token

    def end_session(self, token):
        with self.connect() as db:
            db.execute('DELETE FROM sessions WHERE token_hash=?', (token_hash(token),))

    def account(self, token):
        if not token:
            return None
        with self.connect() as db:
            return db.execute(
                'SELECT id, username FROM sessions JOIN accounts ON account_id=id WHERE token_hash=? AND expires>?',
                (token_hash(token), int(time.time())),
            ).fetchone()

    def save(self, account_id, fund_id, amount_minor, date):
        with self.connect() as db:
            return db.execute(
                'INSERT INTO investments(account_id,fund_id,amount_minor,date) VALUES(?,?,?,?)',
                (account_id, fund_id, amount_minor, date),
            ).lastrowid

    def investments(self, account_id):
        with self.connect() as db:
            return db.execute(
                'SELECT id,fund_id,amount_minor,date FROM investments WHERE account_id=? ORDER BY date DESC,id DESC',
                (account_id,),
            ).fetchall()

    def remove(self, account_id, investment_id):
        with self.connect() as db:
            return bool(db.execute('DELETE FROM investments WHERE id=? AND account_id=?',
                                   (investment_id, account_id)).rowcount)


def fund_prices(rows):
    return {row['date']: row.get('nav') or row['bid'] for row in rows
            if (row.get('nav') or row.get('bid') or 0) > 0}


def tracking(investment, funds):
    result = dict(investment)
    fund_id, start = result['fund_id'], result['date']
    rows = funds.get(fund_id, [])
    result.update(fund_name=rows[-1]['name'] if rows else fund_id, history=[], alternatives=[])
    prices = fund_prices(rows)
    if start not in prices:
        return result

    principal = result['amount_minor'] / 100
    baseline = prices[start]
    previous = None
    for date in sorted(prices):
        if date < start:
            continue
        value = principal * (prices[date] / baseline)
        result['history'].append(dict(
            date=date, value=round(value, 2), gain=round(value - principal, 2),
            change=None if previous is None else round(value - previous, 2),
        ))
        previous = value

    latest = result['history'][-1]
    if latest['date'] == start:
        return result
    for alternative_id, alternative_rows in funds.items():
        if alternative_id == fund_id or not alternative_rows:
            continue
        alternative = fund_prices(alternative_rows)
        if start not in alternative or latest['date'] not in alternative:
            continue
        value = principal * (alternative[latest['date']] / alternative[start])
        result['alternatives'].append(dict(
            fund_id=alternative_id, fund_name=alternative_rows[-1]['name'], value=round(value, 2),
            gain=round(value - principal, 2), difference=round(value - previous, 2),
        ))
    result['alternatives'].sort(key=lambda option: (-option['gain'], option['fund_name']))
    return result
