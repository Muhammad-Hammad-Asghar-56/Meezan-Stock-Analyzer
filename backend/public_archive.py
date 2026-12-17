from email.message import EmailMessage
from email.policy import SMTP
from hashlib import sha256
from html import escape
import json
import re
from datetime import date
from zipfile import ZipFile, ZIP_DEFLATED

def export_archive(root, funds):
    reports = {}
    labels = set()
    for series in funds.values():
        for r in series:
            for field in ('report','date'):
                date.fromisoformat(r[field])
            for field in ('mtd','fytd','cytd','prior','older','inception'):
                if not re.fullmatch(r'-?[0-9,.]+%',r[field]):
                    raise ValueError('Invalid percentage')
            labels.add((r['id'], r['name'], r['category'], r['launched']))
            reports.setdefault(r['report'], []).append(r)
    digest = sha256(json.dumps(sorted(labels)).encode()).hexdigest()
    if digest != '9b821fab0d8c4b9c82988e89db49de838320a48f04fc27f6539195a754d91f71':
        raise ValueError('Review fund labels before publication: '+digest)
    columns = ['name','launched','date','bid','offer','nav','mtd','fytd','cytd','prior','older','inception']
    headings = ['Fund','Launch','Validity','Repurchase','Offer','NAV','MTD','FYTD','CYTD','FY26','FY25','Since inception']
    links = []
    folder = root/'reports'
    folder.mkdir(exist_ok=True)
    with ZipFile(folder/'reports.zip','w',ZIP_DEFLATED) as archive:
        for day,rows in sorted(reports.items(),reverse=True):
            subject = 'Fund Prices and Performance- '+day
            body = '<h2>Al Meezan Investments</h2><h3>'+subject+'</h3>'
            body += '<p>Reconstructed report from the promotional newsletter. Prices in PKR. Money market and fixed income returns are annualized. Other returns are absolute.</p>'
            body += '<table border="1" cellpadding="5" cellspacing="0"><tr>'+''.join('<th>'+h+'</th>' for h in headings)+'</tr>'
            category = None
            for row in rows:
                if category != row['category']:
                    category = row['category']
                    body += '<tr><th colspan="12">'+escape(category)+'</th></tr>'
                body += '<tr>'
                for key in columns:
                    value = row[key]
                    if key in ('bid','offer','nav'):
                        value = '-' if value is None else format(value,'.4f')
                    body += '<td>'+escape(value)+'</td>'
                body += '</tr>'
            body += '</table><p>Original links, images, contact details and footnotes omitted. Mutual funds carry market risk. Past performance does not guarantee future results.</p>'
            msg = EmailMessage(policy=SMTP)
            msg['Subject'] = subject+' (sanitized copy)'
            msg.set_content(body,subtype='html')
            archive.writestr(day+'.eml',msg.as_bytes())
            (folder/(day+'.html')).write_text('<!doctype html><meta charset="utf-8"><title>'+subject+'</title><a href="./">All reports</a>'+body,encoding='utf8')
            links.append(f'<a href="{day}.html">{day} &middot; {len(rows)} funds</a>')
    page = """<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>Fundscope | Report archive</title><style>body{font:16px system-ui;background:#f2f6f7;color:#163343;margin:5% auto;width:90%;max-width:920px}a{color:#006854}section{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:10px;margin-top:24px}section a{background:white;padding:15px;border-radius:10px;text-decoration:none}section a:hover{background:#dcf3ed}</style>
    <a href="/">Back to Fundscope</a><h1>Al Meezan report archive</h1><p>View the fund tables by date or download reconstructed newsletter copies without recipient details, tracking links or images.</p>
    <a href="reports.zip" download>Download sanitized emails (.zip)</a><section>"""
    (folder/'index.html').write_text(page+''.join(links)+'</section>',encoding='utf8')
