import csv
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from tools.layout import TABLE, convert


class Layout(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / 'out'
        (self.root / 'floors.csv').write_text('key,name\nx,Test\ny,Other\n')
        self.source = self.root / 'tables.csv'
        self.header = ','.join(TABLE) + '\n'

    def test_preserve(self):
        self.source.write_text(self.header + 'a,99,x,3,round,-7,8,80,90\nb,99,y,1,square,0,1,8,9\n')
        self.assertEqual(convert(self.root, self.out), (2, 2))
        with (self.out / 'restaurant.table.csv').open() as f:
            a, b = list(csv.reader(f))[1:]
        self.assertEqual(a[2:], ['99','3','round','-7','8','80','90'])
        self.assertNotEqual(a[1], b[1])

    def test_grid(self):
        self.source.write_text(self.header + ''.join(f't{i},{i},x,1,square,,,,\n' for i in range(1,97)))
        with self.assertRaises(ValueError):
            convert(self.root, self.out)
        convert(self.root, self.out, provisional=True)
        with (self.out / 'restaurant.table.csv').open() as f:
            self.assertEqual(len({tuple(r[5:7]) for r in list(csv.reader(f))[1:]}), 96)

    def test_reject(self):
        for bad in ['b,1,x,1,square,1,1,5,5','b,2,z,1,square,1,1,5,5',
                    'b,2,x,1,square,1,,5,5','b,2,x,1,round,1,1,0,5']:
            self.source.write_text(self.header + 'a,1,x,1,square,0,0,5,5\n' + bad)
            with self.assertRaises(ValueError):
                convert(self.root, self.out, provisional=True)
            self.assertFalse(self.out.exists())
