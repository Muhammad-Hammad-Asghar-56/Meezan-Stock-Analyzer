"""Build static files only from the reviewed price snapshot."""
import json
from pathlib import Path
from email import policy, message_from_bytes
from zipfile import ZipFile
from .public_archive import export_archive

root = Path('public-build')
source = Path('published/funds.json').read_bytes()
data = json.loads(source)
export_archive(root, data['funds'])
with ZipFile(root/'reports/reports.zip') as archive:
    if len(archive.namelist()) != data['reports']:
        raise ValueError('Report count mismatch')
    for name in archive.namelist():
        msg = message_from_bytes(archive.read(name), policy=policy.default)
        if set(msg.keys()) != {'Subject','MIME-Version','Content-Type','Content-Transfer-Encoding'}:
            raise ValueError('Unexpected header')
        if any(marker in msg.get_content().lower() for marker in ('@','http:', 'https:', '<img','<script','<a ', 'unsubscribe')):
            raise ValueError('Unexpected email content')
(root/'funds.json').write_bytes(source)
print('Verified', data['reports'], 'reconstructed reports')
