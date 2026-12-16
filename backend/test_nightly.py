import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import Mock
from . import nightly
from . import server


class Nightly(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / 'test.sqlite'
        server.refresh(self.root,self.path)
        self.now = datetime(2026,12,17,22,tzinfo=nightly.ZONE)
        self.gmail = Mock()
        self.gmail.ids.return_value=['parent','single']
        self.messages={
            'parent':(server.MAIL/'AI Bot Making.eml').read_bytes(),
            'single':(server.MAIL/'Fund Prices and Performance- December 15, 2026.eml').read_bytes()
        }
        self.gmail.raw.side_effect=self.messages.__getitem__

    def run_sync(self,when):
        return nightly.sync(self.path,self.gmail,server.parse_reports,when)

    def test_schedule(self):
        self.assertEqual(nightly.slot(self.now-timedelta(seconds=1)),'2026-12-16')
        self.assertEqual(nightly.slot(self.now),'2026-12-17')
        self.assertEqual(self.run_sync(self.now),50)
        self.assertIsNone(self.run_sync(self.now+timedelta(hours=23)))
        self.gmail.ids.assert_called_once()
        self.assertEqual(self.run_sync(self.now+timedelta(days=3)),0)
        self.assertEqual(self.gmail.raw.call_count,2)
        data=server.refresh(self.root,self.path)
        self.assertEqual(data['reports'],50)
        self.assertFalse(data['errors'])
        self.assertEqual(len(data['funds']),58)

    def test_retry(self):
        self.gmail.raw.side_effect=[self.messages['parent'],TimeoutError()]
        with self.assertRaises(TimeoutError):
            self.run_sync(self.now)
        self.gmail.raw.side_effect=self.messages.__getitem__
        self.assertEqual(self.run_sync(self.now),0)
        self.assertEqual(self.gmail.raw.call_count,3)

    def test_existing(self):
        (self.root/'original.eml').write_bytes(self.messages['single'])
        server.refresh(self.root,self.path)
        self.assertEqual(self.run_sync(self.now),49)
        self.assertEqual(server.refresh(self.root,self.path)['reports'],50)


if __name__=='__main__':
    unittest.main()
