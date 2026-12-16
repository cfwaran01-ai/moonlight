import base64
import csv
import io
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from PIL import Image
from tools.source_bundle import collect


class Export(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        buf = io.BytesIO()
        Image.new('RGB', (8, 8)).save(buf, 'WEBP')
        photo = base64.b64encode(buf.getvalue()).decode()
        self.write('categories', ['1','Demo','1','2','',''], ['2','Demo','1','3','',''])
        self.write('extra', ['1','True','True','True','True','','Demo','',''])
        self.write('products', ['1','Tea','2.9999999999999996','','','Units','Goods','1','1',photo,'1'],
                   ['']*10 + ['2'])
        self.write('floors', ['1','Demo','1','','','','2','88','3','Square','0.015','44','60','78','','True'])
        self.write('methods', ['3','Test','','Bank'])
        self.write('payments', ['1','3','Test','','Bank'])
        self.write('config', ['1','Demo','USD','True','True','True','','','QR menu + Ordering','Table','1'])
        self.write('kitchen', ['1','','',''])

    def write(self, name, *records):
        with (self.root / (name+'.csv')).open('w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(['ID']+['']*(len(records[0])-1))
            writer.writerows(records)

    def test_relationships(self):
        data = collect(self.root)
        self.assertEqual(data['products']['1']['cats'], ['1','2'])
        self.assertEqual(data['products']['1']['list_price'], 3)
        self.assertEqual(data['tables']['2']['position_h'], .015)

    def test_unknown_tax(self):
        self.write('extra', ['1','True','True','True','True','','Demo','15%',''])
        with self.assertRaises(ValueError):
            collect(self.root)

    def test_payment_mapping(self):
        self.write('payments', ['1','8','Other','','Bank'])
        with self.assertRaises(ValueError):
            collect(self.root)
