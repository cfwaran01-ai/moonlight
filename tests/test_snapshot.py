import json
import runpy
import unittest
from pathlib import Path

snapshot = runpy.run_path(str(Path(__file__).parents[1]/'addons/moonlight_kitchen/snapshot.py'))['snapshot']


class KitchenSnapshot(unittest.TestCase):
    def test_unsent(self):
        for raw in [None, 'bad', {}, {'lines':{}}, {'lines':{'a':{'name':'Tea','quantity':0}}}]:
            self.assertIsNone(snapshot(raw))

    def test_revision(self):
        line = dict(name='Tea',quantity=2,note='[{"text":"Hot"}]',price=12)
        raw = dict(lines={'a':line},internal_note='First')
        before = snapshot(json.dumps(raw))
        self.assertEqual(before['items'],[dict(name='Tea',qty=2,note='Hot')])
        self.assertEqual(before, snapshot(raw))
        line['quantity']=1
        self.assertNotEqual(before['revision'],snapshot(raw)['revision'])
