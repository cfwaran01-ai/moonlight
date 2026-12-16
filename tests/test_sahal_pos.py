from datetime import date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import MagicMock
from openpyxl import Workbook

from tools.sahal_pos import review, utc_start


class Staging(TestCase):
    def test_window(self):
        self.assertEqual(utc_start(date(2026, 1, 1)), datetime(2025, 12, 31, 21))

    def test_guard(self):
        with self.assertRaises(ValueError):
            review(SimpleNamespace(cr=SimpleNamespace(dbname='other')), 1, None, None, None)

    def test_match(self):
        env = MagicMock()
        env.cr.dbname = 'moonlight_dev'
        model = env.__getitem__.return_value
        model.browse.return_value.exists.return_value = SimpleNamespace(
            name='Sahal', company_id=env.company, id=7)
        payment = MagicMock(id=11, amount=2.5, payment_date=datetime(2026, 1, 1, 21, 1))
        payment.pos_order_id.currency_id.name = 'USD'
        model.search.return_value = [payment]
        with TemporaryDirectory() as tmp:
            bank, out = Path(tmp)/'bank.xlsx', Path(tmp)/'out.csv'
            book = Workbook()
            book.active.append(['id','time','amount','direction'])
            book.active.append(['A',datetime(2026, 1, 2, 0, 2),2.5,'CREDIT'])
            book.save(bank)
            review(env, 7, date(2026, 1, 2), bank, out)
            self.assertIn('candidate,11,A', out.read_text())
            self.assertIn(('payment_method_id', '=', 7), model.search.call_args.args[0])
