import asyncio, email, html, json, re, sqlite3, logging, os, math
from contextlib import asynccontextmanager, closing
from datetime import datetime
from email import policy
from pathlib import Path
import uvicorn
from . import nightly
from .forecast import forecast
from .portfolio import Portfolio
from .portfolio_api import portfolio_router
from fastapi import FastAPI
from starlette.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parent
MAIL = ROOT.parent / "AI Bot Making"
DB = Path(os.getenv("FUNDSCOPE_DB", ROOT / "data" / "reports.sqlite"))
PORTFOLIO = Portfolio(DB.with_name(DB.name + '.portfolio.sqlite'))
PUBLIC_SNAPSHOT = ROOT.parent / 'published' / 'funds.json'
ALIASES = {
    "meezandailyincomeplani":"meezandailyincomefundmdipi",
    "meezanislamicincomefundtypecunits":"meezanislamicincomefundtypec",
    "meezanassetallocationplani":"mfpfmeezanassetallocationplani",
    "mtpfequitysubfund":"equitysubfund",
    "mtpfdebtsubfund":"meezantahaffuzpensionfunddebt",
    "mtpfmoneymarketsubfund":"meezantahaffuzpensionfundmm",
    "mtpfgoldsubfund":"meezantahaffuzpensionfundgsf",
    "mgokppfmoneymarketsubfund":"meezangokppensionfundmmsf",
}
def identity(name):
    key = re.sub('[^a-z0-9]', '', name.lower()).replace('paidaar','paidar')
    if key.startswith('meezanstrategicallocation'): key = 'msaf'+key
    return ALIASES.get(key,key)

def date(s):
    for fmt in ('%d %b %Y','%b %d, %Y','%B %d, %Y'):
        try: return datetime.strptime(s.strip(),fmt).date().isoformat()
        except ValueError: pass
    raise ValueError(s)

def price(s):
    s = s.replace(',','').strip('* ')
    return float(s) if re.fullmatch(r'\d+(?:\.\d+)?',s) else None

def parse(msg):
    report = date(str(msg['Subject']).split('Performance-')[-1])
    body = msg.get_body(('html',)).get_content()
    rows = []
    category = ''
    for row in re.findall(r'<tr\b[^>]*>(.*?)</tr>',body,re.S|re.I):
        cells = [' '.join(html.unescape(re.sub('<[^>]*>',' ',c)).split())
                 for c in re.findall(r'<t[dh]\b[^>]*>(.*?)</t[dh]>',row,re.S|re.I)]
        if not cells: continue
        name = cells[0].rstrip('* ')
        if len(cells)<=2 and name and len(name)<70 and not name.startswith('Meezan '):
            category = name
        if len(cells)<12 or name.startswith('Funds Category'): continue
        if 'Capital Secure' in name: category='Capital protected'
        if category.startswith('Open End'): category='Paidar Munafa'
        rows.append(dict(id=identity(name),name=name,category=category,report=report,
                         date=date(cells[2]),bid=price(cells[3]),offer=price(cells[4]),
                         nav=price(cells[5]),mtd=cells[6],fytd=cells[7],cytd=cells[8],
                         launched=cells[1], prior=cells[9], older=cells[10], inception=cells[11]))
    if not rows or len({r['id'] for r in rows})!=len(rows): raise ValueError('Invalid fund table')
    return rows

def refresh(folder=MAIL, db=DB):
    Path(db).parent.mkdir(parents=True,exist_ok=True)
    errors=[]
    with closing(sqlite3.connect(db)) as con, con:
        con.execute('CREATE TABLE IF NOT EXISTS reports(path TEXT PRIMARY KEY, stamp TEXT, data TEXT)')
        con.execute('CREATE TABLE IF NOT EXISTS emails(path TEXT PRIMARY KEY, stamp TEXT, subject TEXT, sender TEXT, sent TEXT, message_id TEXT, original BLOB)')
        con.execute('''CREATE VIEW IF NOT EXISTS prices AS SELECT path,
            json_extract(value,'$.id') fund_id,json_extract(value,'$.name') fund,
            json_extract(value,'$.report') report_date,json_extract(value,'$.date') validity_date,
            json_extract(value,'$.nav') nav,json_extract(value,'$.bid') repurchase,
            json_extract(value,'$.offer') offer,value details FROM reports,json_each(reports.data)'''.replace('SELECT path','SELECT reports.path'))
        known=dict(con.execute('SELECT path,stamp FROM emails'))
        for path in folder.glob('*.eml'):
            stat=path.stat()
            stamp=f'{stat.st_mtime_ns}-{stat.st_size}'
            if known.get(path.name)==stamp: continue
            raw=path.read_bytes()
            msg=email.message_from_bytes(raw,policy=policy.default)
            fields=[str(msg.get(h,'')) for h in ('Subject','From','Date','Message-ID')]
            con.execute('REPLACE INTO emails VALUES(?,?,?,?,?,?,?)',(path.name,stamp,*fields,raw))
            con.execute('DELETE FROM reports WHERE path=?',(path.name,))
            if 'Fund Prices and Performance-' not in fields[0]: continue
            try: rows=parse(msg)
            except Exception as exc:
                logging.warning('%s: %s',path.name,exc)
                errors.append(path.name)
                continue
            con.execute('REPLACE INTO reports VALUES(?,?,?)',(path.name,stamp,json.dumps(rows)))
        count=con.execute('SELECT count(*) FROM emails').fetchone()[0]
        errors=[p for p, in con.execute("SELECT path FROM emails WHERE path NOT LIKE 'gmail/%' AND subject LIKE '%Fund Prices and Performance-%' EXCEPT SELECT path FROM reports")]
        records=[json.loads(s) for s, in con.execute('SELECT data FROM reports ORDER BY path')]
    return chart_data(records,count,['Report could not be read']*len(errors))

def chart_data(records,count,errors):
    funds={}
    for rows in sorted(records,key=lambda x:x[0]['report']):
        for r in rows:
            funds.setdefault(r['id'],{})[r['date']]=r
    series={k:sorted(v.values(),key=lambda x:x['date']) for k,v in funds.items()}
    today=datetime.now(nightly.ZONE).date()
    latest=max((v[-1]['report'] for v in series.values()),default='')
    return dict(emails=count,reports=len(records),errors=errors,funds=series,
                forecasts={k:forecast(v,today,latest) for k,v in series.items()})

snapshot={}

def load_snapshot():
    current = refresh()
    if current['funds'] or not PUBLIC_SNAPSHOT.is_file():
        return current
    public = json.loads(PUBLIC_SNAPSHOT.read_text(encoding='utf-8'))
    today = datetime.now(nightly.ZONE).date().isoformat()
    if public['snapshot'] != today:
        public['forecasts'] = {key: {'reason': 'Forecast expired. A fresh data snapshot is needed.'}
                               for key in public['funds']}
    return public

def signature():
    return (datetime.now(nightly.ZONE).date(), DB.stat().st_mtime_ns if DB.exists() else None,
            sorted((p.name,p.stat().st_mtime_ns,p.stat().st_size) for p in MAIL.glob('*.eml')))

async def watch(previous):
    global snapshot
    while True:
        await asyncio.sleep(2)
        try:
            current=signature()
            if current!=previous:
                snapshot=await asyncio.to_thread(load_snapshot)
                previous=current
        except Exception: logging.exception('Refresh failed')

@asynccontextmanager
async def lifespan(app):
    global snapshot
    before=signature()
    PORTFOLIO.initialize()
    snapshot=load_snapshot()
    task=asyncio.create_task(watch(before))
    job=asyncio.create_task(nightly.schedule(DB,nightly.config(owner_client_id()),parse_reports))
    try: yield
    finally:
        task.cancel()
        job.cancel()
        await asyncio.gather(task,job,return_exceptions=True)

app=FastAPI(lifespan=lifespan)
hosts=['localhost','127.0.0.1','testserver']
if os.getenv('FUNDSCOPE_HOSTNAME'):
    hosts.append(os.environ['FUNDSCOPE_HOSTNAME'])
app.add_middleware(TrustedHostMiddleware,allowed_hosts=hosts)

def owner_client_id():
    client_id = os.getenv('FUNDSCOPE_GOOGLE_CLIENT_ID')
    config = ROOT / 'google-client-id.txt'
    if client_id is None and config.is_file():
        client_id = config.read_text(encoding='utf-8-sig').strip()
    return client_id if re.fullmatch(r'[0-9]+-[a-zA-Z0-9_-]+\.apps\.googleusercontent\.com', client_id or '') else ''

def parse_reports(raw):
    message=email.message_from_bytes(raw,policy=policy.default)
    records=[]
    skipped=0
    for part in message.walk():
        if 'Fund Prices and Performance-' not in str(part.get('Subject','')):
            continue
        try:
            rows=parse(part)
            if any(not r['id'] or r['id']=='constructor' or
                   not all(v is None or (math.isfinite(v) and v>0) for v in (r['nav'],r['bid'],r['offer']))
                   or not (r['nav'] or r['bid']) for r in rows):
                raise ValueError('Invalid price')
            records.append(rows)
        except (ValueError,TypeError,AttributeError,LookupError):
            skipped+=1
    return {'records':records,'skipped':skipped}

@app.get('/api/funds')
def funds(): return snapshot

@app.get('/api/events')
async def events():
    async def stream():
        last=None
        while True:
            if snapshot is not last:
                last=snapshot
                yield 'data: '+json.dumps(last)+'\n\n'
            else: yield ': ping\n\n'
            await asyncio.sleep(2)
    return StreamingResponse(stream(),media_type='text/event-stream',headers={'Cache-Control':'no-store'})

app.include_router(portfolio_router(PORTFOLIO, lambda: snapshot.get('funds', {})))


@app.get('/signin', include_in_schema=False)
@app.get('/signin/', include_in_schema=False)
@app.get('/signup', include_in_schema=False)
@app.get('/signup/', include_in_schema=False)
def account_page():
    return FileResponse(ROOT.parent / 'dist' / 'index.html', media_type='text/html')


app.mount('/',StaticFiles(directory=ROOT.parent/'dist',html=True,check_dir=False))
if __name__=='__main__': uvicorn.run(app,host='127.0.0.1',port=8765)
