import unittest
from datetime import datetime
from unittest.mock import Mock
from drive_backup import meta, run, ZONE, LIMIT

def row(day, size, kind='auto'):
    key = '2026-12' + (f'-{day:02}-06' if kind=='auto' else '')
    return dict(meta(kind,kind,key,'a'*64), id=str(day), size=str(size), ownedByMe=True,
                shared=False,trashed=False,createdTime=str(day).zfill(2),sha256Checksum='a'*64)

class Policy(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026,12,22,7,tzinfo=ZONE)
        self.rows = [row(i,2_000_000_000) for i in [22,15,10]]
        self.manual = dict(row(1,LIMIT),appProperties={})
        self.month = row(2,2_000_000_000,'monthly')
        self.d = Mock()
        self.d.listing.side_effect=lambda folder: self.rows+[self.manual] if folder=='auto' else [self.month]
        self.d.read.side_effect=lambda fid:next(x for x in self.rows+[self.month] if x['id']==fid)
    def go(self):
        run(self.d,'auto','monthly',self.now)
    def test_oldest_only(self):
        self.go()
        self.d.call.assert_called_once_with('DELETE','/10')
    def test_exact_limit(self):
        self.rows[-1]['size']='1000000000'
        self.go()
        self.d.call.assert_not_called()
    def test_missing_month(self):
        self.d.listing.side_effect=[self.rows,[],self.rows]
        self.d.call.return_value={'id':'2'}
        self.go()
        self.assertEqual([x.args[0] for x in self.d.call.call_args_list],['POST','DELETE'])
    def test_bad_month(self):
        self.month['sha256Checksum']='b'*64
        with self.assertRaises(RuntimeError): self.go()
        self.d.call.assert_not_called()
    def test_changed_before_delete(self):
        self.d.read.side_effect=[self.rows[0],self.manual]
        with self.assertRaises(RuntimeError): self.go()
        self.d.call.assert_not_called()
    def test_oversized(self):
        self.rows[0]['size']=str(LIMIT+1)
        with self.assertRaises(RuntimeError): self.go()
        self.d.call.assert_not_called()
