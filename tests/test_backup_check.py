import io
import json
import unittest
import zipfile
from tools.backup_check import inspect


class Backup(unittest.TestCase):
    def fixture(self,version='19.0',path='filestore/01/example'):
        data=io.BytesIO()
        with zipfile.ZipFile(data,'w') as z:
            z.writestr('manifest.json',json.dumps(dict(version=version,
                modules=dict.fromkeys(['base','account','point_of_sale'],version))))
            z.writestr('dump.sql','-- synthetic fixture')
            z.writestr(path,'test')
        data.seek(0)
        return data

    def test_complete(self):
        self.assertEqual(inspect(self.fixture())['filestore_files'],1)

    def test_invalid(self):
        for f in [self.fixture('18.0'),self.fixture(path='../bad'),self.fixture(path='empty')]:
            with self.assertRaises(ValueError):
                inspect(f)
