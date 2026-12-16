import asyncio, json, sqlite3, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from . import server

class Archive(unittest.IsolatedAsyncioTestCase):
    def test_archive(self):
        data=server.refresh()
        self.assertFalse(data['errors'])
        with sqlite3.connect(server.DB) as db:
            for p in server.MAIL.glob('*.eml'):
                self.assertEqual(db.execute('SELECT original FROM emails WHERE path=?',(p.name,)).fetchone()[0],p.read_bytes())
            self.assertEqual(db.execute('pragma integrity_check').fetchone()[0],'ok')
        for points in data['funds'].values():
            self.assertTrue(all((p['nav'] or p['bid'])>0 for p in points))
            self.assertEqual(len({p['nav'] is None for p in points}),1)
        self.assertIn(54.0424,[p['nav'] for p in data['funds']['meezancashfund'] if p['report']=='2026-12-15'])

    async def test_stream(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            refresh=server.refresh
            with patch.object(server,'MAIL',folder), patch.object(server,'refresh',lambda:refresh(folder,folder/'test.db')):
                async with server.lifespan(server.app):
                    stream=(await server.events()).body_iterator
                    self.assertEqual(json.loads((await anext(stream))[6:])['reports'],0)
                    (folder/'new.eml').write_bytes(next(refresh_mail.glob('Fund*.eml')).read_bytes())
                    async with asyncio.timeout(10):
                        async for event in stream:
                            if event.startswith('data:'):
                                self.assertEqual(json.loads(event[6:])['reports'],1)
                                break
                    await stream.aclose()

refresh_mail=server.MAIL
if __name__=='__main__': unittest.main()
