"""Owner-only Gmail sync. Clock and checkpoint use Pakistan local time."""
import asyncio
import base64
import email
import hashlib
import json
import logging
import os
import secrets
import sqlite3
import time
from contextlib import closing
from datetime import datetime, timedelta
from email import policy
from email.utils import parseaddr
from urllib.parse import urlencode, parse_qs, urlsplit
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

ZONE = ZoneInfo("Asia/Karachi")
TOKEN = "https://oauth2.googleapis.com/token"
API = "https://gmail.googleapis.com/gmail/v1/users/me/messages"
QUERY = '{subject:"Fund Prices and Performance" subject:"AI Bot Making"}'
CALLBACK = "http://127.0.0.1:8766/callback"
SCOPE = "https://www.googleapis.com/auth/gmail.readonly"


def config(client_id):
    return dict(client_id=client_id, client_secret=os.getenv("FUNDSCOPE_GOOGLE_CLIENT_SECRET"),
                refresh_token=os.getenv("FUNDSCOPE_GOOGLE_REFRESH_TOKEN"))


def exchange(fields):
    req = Request(TOKEN, data=urlencode(fields).encode())
    with urlopen(req, timeout=30) as response:
        return json.load(response)


class Gmail:
    def __init__(self, credentials):
        self.credentials = credentials
        self.expires = 0

    def get(self, url):
        if time.monotonic() >= self.expires:
            token = exchange(dict(self.credentials, grant_type="refresh_token"))
            self.token = token["access_token"]
            self.expires = time.monotonic() + int(token["expires_in"]) - 60
        req = Request(url, headers={"Authorization": "Bearer " + self.token})
        with urlopen(req, timeout=60) as response:
            return json.load(response)

    def ids(self):
        params = dict(q=QUERY, maxResults=500)
        while True:
            page = self.get(API + "?" + urlencode(params))
            yield from (m["id"] for m in page.get("messages", []))
            if not page.get("nextPageToken"):
                return
            params["pageToken"] = page["nextPageToken"]

    def raw(self, mid):
        raw = self.get(API + "/" + mid + "?format=raw")["raw"]
        return base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4))


def slot(now):
    local = now.astimezone(ZONE)
    return (local - timedelta(hours=22)).date().isoformat()


def state(db):
    db.execute("CREATE TABLE IF NOT EXISTS gmail_seen(mid TEXT PRIMARY KEY)")
    db.execute("CREATE TABLE IF NOT EXISTS nightly_run(id INTEGER PRIMARY KEY, day TEXT)")
    row = db.execute("SELECT day FROM nightly_run WHERE id=1").fetchone()
    return row[0] if row else ""


def save(db, mid, raw, parse):
    msg = email.message_from_bytes(raw, policy=policy.default)
    subject = str(msg.get("Subject", ""))
    reports = []
    if "AI Bot Making" in subject or "Fund Prices and Performance-" in subject:
        for part in msg.walk():
            if "Fund Prices and Performance-" not in str(part.get("Subject", "")):
                continue
            if parseaddr(str(part.get("From", "")))[1].lower() != "newsletters@almeezangroup.com":
                continue
            result = parse(part.as_bytes(policy=policy.SMTP))
            if result["skipped"] or not result["records"]:
                raise ValueError("Unreadable report")
            reports.extend(result["records"])
    added = 0
    with db:
        if reports:
            key = "gmail/" + mid
            fields = [str(msg.get(h, "")) for h in ("Subject","From","Date","Message-ID")]
            if not fields[-1] or not db.execute("SELECT 1 FROM emails WHERE message_id=?", (fields[-1],)).fetchone():
                db.execute("INSERT OR IGNORE INTO emails VALUES (?,?,?,?,?,?,?)", (key,mid,*fields,raw))
            for rows in reports:
                data = json.dumps(rows)
                if db.execute("SELECT 1 FROM reports WHERE data=?", (data,)).fetchone():
                    continue
                digest = hashlib.sha256(data.encode()).hexdigest()
                db.execute("INSERT INTO reports VALUES(?,?,?)", (key+"/"+digest,mid,data))
                added += 1
        db.execute("INSERT OR IGNORE INTO gmail_seen VALUES(?)", (mid,))
    return added


def sync(path, gmail, parse, now, force=False):
    day = slot(now)
    with closing(sqlite3.connect(path, timeout=30)) as db:
        if state(db) >= day and not force:
            return None
        added = failures = 0
        for mid in gmail.ids():
            if db.execute("SELECT 1 FROM gmail_seen WHERE mid=?", (mid,)).fetchone():
                continue
            raw = gmail.raw(mid)
            try:
                added += save(db, mid, raw, parse)
            except (ValueError, LookupError, email.errors.MessageError, RecursionError):
                failures += 1
        if failures:
            raise ValueError(f"{failures} report messages could not be parsed")
        with db:
            db.execute("REPLACE INTO nightly_run VALUES(1,?)", (day,))
        return added


async def schedule(path, credentials, parse):
    if not all(credentials.values()):
        logging.warning("Nightly Gmail sync inactive: owner OAuth credentials missing")
        return
    while True:
        try:
            added = await asyncio.to_thread(sync, path, Gmail(credentials), parse, datetime.now(ZONE))
            if added is not None:
                logging.getLogger("uvicorn.error").info("Gmail sync complete, %d new reports", added)
            now = datetime.now(ZONE)
            tomorrow = now.replace(hour=22, minute=0, second=0, microsecond=0)
            if tomorrow <= now:
                tomorrow += timedelta(days=1)
            await asyncio.sleep(min(60, (tomorrow-now).total_seconds()))
        except Exception as exc:
            logging.error("Gmail sync failed (%s), retrying in 15 minutes", type(exc).__name__)
            await asyncio.sleep(900)


def authorize(client_id):
    from http.server import BaseHTTPRequestHandler, HTTPServer
    from getpass import getpass
    import webbrowser
    secret = getpass("Rotated Google web client secret (hidden): ")
    nonce = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    class Callback(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass
        def do_GET(self):
            url = urlsplit(self.path)
            args = parse_qs(url.query)
            if url.path != "/callback" or args.get("state") != [nonce] or not args.get("code"):
                self.send_error(400)
                return
            self.server.code = args["code"][0]
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"Return to your private terminal to finish setup.")
    params = dict(client_id=client_id, redirect_uri=CALLBACK, scope=SCOPE, response_type="code",
                  access_type="offline", prompt="consent", state=nonce, code_challenge=challenge,
                  code_challenge_method="S256")
    with HTTPServer(("127.0.0.1",8766), Callback) as http:
        http.timeout = 180
        url = "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(params)
        if not webbrowser.open(url):
            print(url)
        http.handle_request()
        if not hasattr(http,"code"):
            raise SystemExit("Consent failed or timed out")
        token = exchange(dict(client_id=client_id,client_secret=secret,code=http.code,
                              grant_type="authorization_code",redirect_uri=CALLBACK,code_verifier=verifier))
    if "refresh_token" not in token:
        raise SystemExit("Google did not grant offline access")
    print("Private value for FUNDSCOPE_GOOGLE_REFRESH_TOKEN. Never share in chat or logs.")
    print(token["refresh_token"])


if __name__ == "__main__":
    import sys
    from . import server
    client = server.owner_client_id()
    if sys.argv[1:] == ["authorize"] and client:
        authorize(client)
    elif sys.argv[1:] == ["sync"] and all(config(client).values()):
        server.refresh()
        print("New reports:", sync(server.DB, Gmail(config(client)), server.parse_reports,
                                   datetime.now(ZONE), force=True))
    else:
        raise SystemExit("Use authorize with a client ID, or sync with all owner credentials configured")
