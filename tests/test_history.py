import unittest

from tools.check_history import index, lines


class HistoryTests(unittest.TestCase):
    def test_duplicate(self):
        with self.assertRaises(ValueError):
            index([{'ID': '1'}, {'ID': '1'}])

    def test_missing_parent(self):
        with self.assertRaises(ValueError):
            list(lines([{'ID': '', 'Order Lines/ID': '1'}]))

    def test_parent_and_empty_order(self):
        rows = [{'ID': p, 'Order Lines/ID': k}
                for p, k in [('1', '8'), ('', '9'), ('2', ''), ('3', '10')]]
        self.assertEqual([r['ID'] for r in lines(rows)], ['1', '1', '3'])
        self.assertEqual(rows[1]['ID'], '')
