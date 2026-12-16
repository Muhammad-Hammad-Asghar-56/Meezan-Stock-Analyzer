import unittest
from datetime import date
from .forecast import forecast, following
from .server import refresh

class ForecastTests(unittest.TestCase):
    def test_archive(self):
        funds=refresh()['funds']
        today=date(2026,12,17)
        for rows in funds.values():
            rows=[r for r in rows if r['report']<='2026-12-15']
            if not rows: continue
            result=forecast(rows,today,'2026-12-15')
            if 'reason' in result:
                self.assertTrue(result['reason'])
                continue
            base=rows[-1]['nav'] or rows[-1]['bid']
            self.assertEqual([p['date'] for p in result['points']],
                             ['2026-12-'+str(i) for i in (18,21,22,23,24)])
            for p in result['points']:
                self.assertLessEqual(p['low'],p['price'])
                self.assertGreaterEqual(p['high'],p['price'])
                self.assertAlmostEqual(p['gain'],p['price']-base)
                self.assertAlmostEqual(p['percent'],100*p['gain']/base)
            self.assertIn('reason',forecast(rows[:5],today,rows[4]['report']))
        self.assertEqual(following(date(2026,12,24)),date(2026,12,28))
