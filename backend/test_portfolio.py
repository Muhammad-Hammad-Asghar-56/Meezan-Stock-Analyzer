from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from .portfolio import Portfolio, SESSION_AGE, tracking


class AccountTests(TestCase):
    def setUp(self):
        temporary = TemporaryDirectory(dir=Path.cwd())
        self.addCleanup(temporary.cleanup)
        self.store = Portfolio(Path(temporary.name) / 'portfolio.sqlite')
        self.store.initialize()

    def test_account_and_session_lifecycle(self):
        password = 'fixture password only'
        account = self.store.register('fixture', password)
        self.assertEqual(self.store.authenticate('fixture', password), account)
        self.assertIsNone(self.store.authenticate('fixture', 'wrong password'))
        self.assertIsNone(self.store.authenticate('missing', password))
        with patch('backend.portfolio.time.time', return_value=1_000):
            token = self.store.start_session(account)
            replacement = self.store.start_session(account, token)
            self.assertIsNone(self.store.account(token))
            self.assertEqual(self.store.account(replacement)['id'], account)
            self.store.end_session(replacement)
            self.assertIsNone(self.store.account(replacement))
            expired = self.store.start_session(account)
        with patch('backend.portfolio.time.time', return_value=1_000 + SESSION_AGE):
            self.assertIsNone(self.store.account(expired))

    def test_investments_persist_and_are_account_scoped(self):
        first = self.store.register('first', 'fixture password only')
        second = self.store.register('second', 'fixture password only')
        item = self.store.save(first, 'fund-a', 12345, '2026-12-01')
        reopened = Portfolio(self.store.path)
        self.assertEqual(dict(reopened.investments(first)[0]),
                         dict(id=item, fund_id='fund-a', amount_minor=12345, date='2026-12-01'))
        self.assertFalse(reopened.investments(second))
        self.assertFalse(reopened.remove(second, item))
        self.assertTrue(reopened.remove(first, item))
        self.assertFalse(reopened.investments(first))


class TrackingTests(TestCase):
    def test_values_and_comparisons_use_same_dates_and_amount(self):
        start, middle, latest = '2026-12-01', '2026-12-02', '2026-12-05'
        funds = {
            'a': [dict(date=start, nav=10, name='A'), dict(date=middle, nav=11, name='A'),
                  dict(date=latest, nav=12, name='A')],
            'b': [dict(date=start, bid=20, name='B'), dict(date=latest, bid=25, name='B'),
                  dict(date='2026-12-06', bid=30, name='B')],
            'c': [dict(date=middle, nav=10, name='C'), dict(date=latest, nav=20, name='C')],
        }
        result = tracking(dict(fund_id='a', date=start, amount_minor=10_000), funds)
        self.assertEqual(result['history'], [
            dict(date=start, value=100, gain=0, change=None),
            dict(date=middle, value=110, gain=10, change=10),
            dict(date=latest, value=120, gain=20, change=10),
        ])
        self.assertEqual(result['alternatives'],
                         [dict(fund_id='b', fund_name='B', value=125, gain=25, difference=5)])

    def test_missing_start_price_keeps_the_saved_investment(self):
        investment = dict(fund_id='a', date='2026-12-01', amount_minor=2000)
        result = tracking(investment, {})
        self.assertEqual(result, dict(investment, fund_name='a', history=[], alternatives=[]))
