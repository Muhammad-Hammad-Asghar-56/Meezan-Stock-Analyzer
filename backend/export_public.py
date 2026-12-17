"""Publish only fund observations and model output. No email or SQLite files."""
import json
from datetime import datetime
from pathlib import Path
from .server import refresh, nightly

data = refresh()
if not data['funds'] or data['errors']:
    raise SystemExit('Check report import before publishing')
keys = 'name id category report date bid offer nav mtd fytd cytd launched prior older inception'.split()
funds = {k:[{key:r[key] for key in keys} for r in v] for k,v in data['funds'].items()}
payload = dict(funds=funds, forecasts=data['forecasts'], reports=data['reports'],
               snapshot=datetime.now(nightly.ZONE).date().isoformat(), errors=[])
text = json.dumps(payload,allow_nan=False,separators=(',',':'))
if any(marker in text for marker in ['@','GOCSPX','Message-ID','.eml','apps.googleusercontent.com']):
    raise SystemExit('Unexpected content in export')
Path('published').mkdir(exist_ok=True)
Path('published/funds.json').write_text(text,encoding='utf8')
print('Published dataset:',len(funds),'series and',data['reports'],'reports')
