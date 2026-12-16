import unittest
from datetime import datetime, timedelta
from tempfile import TemporaryDirectory
from pathlib import Path
from openpyxl import Workbook
from tools.reconcile import match, rows

T = datetime(2026, 1, 1, 12)
P = (T, 3)


class Review(unittest.TestCase):
    def test_boundary(self):
        for delay, expected in [(300, 'candidate'), (301, 'pos_only')]:
            self.assertEqual(next(match({'A': P}, {'B': (T + timedelta(seconds=delay), 3)}))[0], expected)

    def test_ambiguous(self):
        for a, b in [(1, 2), (2, 1), (2, 2)]:
            states = [r[0] for r in match(dict.fromkeys(range(a), P), dict.fromkeys(range(b), P))]
            self.assertEqual(states, ['review'] * (a+b))

    def test_difference(self):
        self.assertEqual(list(match({'A': P}, {'B': (T, 4)})),
                         [('pos_only', 'A', ''), ('bank_only', '', 'B')])

    def test_excel(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'test.xlsx'
            book = Workbook()
            sheet = book.active
            sheet.append(['id', 'time', 'amount', 'direction'])
            sheet.append(['C', T, 3, 'CREDIT'])
            sheet.append(['D', T, 3, 'DEBIT'])
            book.save(path)
            self.assertEqual(rows(path, True), {'C': P})
            sheet.append(['C', T, 3, 'CREDIT'])
            book.save(path)
            with self.assertRaises(ValueError):
                rows(path, True)
