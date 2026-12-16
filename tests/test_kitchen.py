from unittest import TestCase
from tools.kitchen import tickets


class Kitchen(TestCase):
    def test_route(self):
        lines = [dict(id=i, product='Demo', qty=1, note='No sugar', categories=keys)
                 for i, keys in enumerate([[1,2], [3], [], [1,3], [2]])]
        lines[-1]['qty'] = -1
        result = tickets(lines, {1:'Bar', 2:'Bar', 3:'Kitchen'})
        self.assertEqual(result['Bar'][0]['note'], 'No sugar')
        self.assertEqual(result['Kitchen'][0]['id'], 1)
        self.assertEqual([x['id'] for x in result['REVIEW']], [2,3,4])

    def test_duplicate(self):
        line = dict(id=4, product='Demo', qty=1, note='', categories=[])
        with self.assertRaises(ValueError):
            tickets([line, line], {})
