import base64
import csv
import tempfile
import unittest
from pathlib import Path

from PIL import Image
from tools.catalog import build


class Catalog(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.out = self.root / 'out'
        self.categories = self.root / 'categories.csv'
        self.products = self.root / 'products.csv'
        self.categories.write_text('key,name,parent\nb,Tea,a\na,Tea,\n')
        self.header = 'key,name,price,categories,description,photo\n'
        self.products.write_text(self.header + '01,Café,1.50,a|b,"hot, fresh",x.png\n02,Café,0,,,\n')
        Image.new('RGB', (4, 4)).save(self.root / 'x.png')

    def test_import(self):
        self.assertEqual(build(self.root, self.out), (2, 2))
        with (self.out / 'pos.category.csv').open() as stream:
            a, b = csv.DictReader(stream)
        self.assertEqual(a['id'], b['parent_id/id'])
        with (self.out / 'product.template.csv').open() as stream:
            x, y = csv.DictReader(stream)
        self.assertNotEqual(x['id'], y['id'])
        self.assertEqual(x['pos_categ_ids/id'], a['id'] + ',' + b['id'])
        self.assertEqual(x['description_sale'], 'hot, fresh')
        self.assertEqual(base64.b64decode(x['image_1920']), (self.root / 'x.png').read_bytes())
        self.assertEqual(y['image_1920'], '')
        other = self.root / 'repeat'
        build(self.root, other)
        for path in self.out.iterdir():
            self.assertEqual(path.read_bytes(), (other / path.name).read_bytes())
        with self.assertRaises(FileExistsError):
            build(self.root, self.out)

    def test_bad_products(self):
        for value in ['x,A,1,z,,', 'x,A,-1,,,', 'x,A,1.234,,,', 'x,A,2,,,../x.png',
                      'x,A,1,,,\nx,B,2,,,', 'x,A,1,a|a,,']:
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.products.write_text(self.header + value)
                build(self.root, self.out)
            self.assertFalse(self.out.exists())

    def test_bad_parents(self):
        for value in ['a,A,b\nb,B,a', 'a,A,missing']:
            self.categories.write_text('key,name,parent\n' + value)
            with self.assertRaises(ValueError):
                build(self.root, self.out)
            self.assertFalse(self.out.exists())
