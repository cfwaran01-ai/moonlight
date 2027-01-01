import runpy
from pathlib import Path
from unittest import TestCase

routing = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'addons/moonlight_kitchen/routing.py'))
changes = routing['changes']
routes = dict(Dinner='KITCHEN', Breakfast='KITCHEN', Cold='BARISTA', Hot='BARISTA')


def item(name, qty=1):
    return dict(id=name, product_id=name, product=name, qty=qty, section=routes[name], note='Test', categories=[name])


class Sections(TestCase):
    def test_food_drinks_mixed(self):
        for names, expected in [(['Dinner', 'Breakfast'], {'KITCHEN'}), (['Hot', 'Cold'], {'BARISTA'}),
                                (['Dinner', 'Cold'], {'KITCHEN', 'BARISTA'})]:
            after = {n: item(n) for n in names}
            self.assertEqual(set(routing['tickets'](after.values(), routes)), expected)
            self.assertEqual(set(changes({}, after)), expected)

    def test_add_increase_repeat_cancel(self):
        first = {'a': item('Dinner')}
        more = dict(first, b=item('Hot'))
        self.assertFalse(changes(first, first))
        self.assertFalse(changes({}, {}))
        self.assertEqual(list(changes(first, more)), ['BARISTA'])
        self.assertEqual(changes(first, {'a': item('Dinner', 4)})['KITCHEN'][0]['qty'], 3)
        self.assertTrue(changes(first, {})['KITCHEN'][0]['cancel'])

    def test_partial_delivery(self):
        before = {'a': item('Dinner', 2), 'b': item('Hot')}
        after = {'a': item('Dinner'), 'b': item('Hot', 2)}
        partial = routing['partial_baseline'](before, after, 'KITCHEN')
        self.assertEqual(list(changes(partial, after)), ['BARISTA'])
        self.assertEqual(changes(partial, after)['BARISTA'][0]['qty'], 1)

    def test_updated_ticket_old_quantities_display_only(self):
        before = {'a': item('Dinner', 2), 'b': item('Hot')}
        after = {'a': item('Dinner', 3), 'b': item('Hot')}
        pages = routing['with_previous'](before, after, changes(before, after))
        self.assertEqual(list(pages), ['KITCHEN'])
        self.assertEqual([(x['qty'], x['previous']) for x in pages['KITCHEN']], [(2, True), (1, False)])
        copies = routing['full_pages'](after)
        self.assertEqual(copies['KITCHEN'][0]['qty'], 3)
        self.assertFalse(copies['KITCHEN'][0]['previous'])
        self.assertEqual(copies['BARISTA'][0]['qty'], 1)

