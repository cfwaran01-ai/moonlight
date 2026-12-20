import unittest,tempfile,io,threading,hashlib,tarfile,http.client,time
from pathlib import Path
import restore

class Restore(unittest.TestCase):
    def test_upload(self):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)
            spec={k:(len(k),hashlib.sha256(k.encode()).hexdigest()) for k in ('one','two')}
            t=threading.Thread(target=restore.receive,args=(folder,spec),daemon=True)
            t.start()
            def request(method,name,data):
                c=http.client.HTTPConnection('localhost',9090,timeout=2)
                c.request(method,'/'+name,data)
                status=c.getresponse().status
                c.close()
                return status
            for i in range(40):
                try:
                    status=request('GET','one',b'')
                    break
                except ConnectionRefusedError: time.sleep(.05)
            self.assertEqual(status,501)
            for name,data,expected in [('../x','abc',404),('one','a',400),('one','bad',422),
                                       ('one','one',201),('one','one',409),('two','two',201)]:
                self.assertEqual(request('PUT',name,data),expected)
            t.join(3)
            self.assertFalse(t.is_alive())
            self.assertEqual((folder/'one').read_bytes(),b'one')
            (folder/'two').write_bytes(b'bad')
            with self.assertRaises(RuntimeError): restore.receive(folder,spec)

    def test_archive(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            for name in ['../escape','/absolute','ab/file']:
                with tarfile.open(p/'x','w:gz') as f:
                    m=tarfile.TarInfo(name)
                    m.size=1
                    f.addfile(m,io.BytesIO(b'x'))
                if name=='ab/file':
                    restore.extract(p/'x',p/'dest')
                else:
                    with self.assertRaises(RuntimeError): restore.extract(p/'x',p/'dest')
            self.assertEqual((p/'dest/ab/file').read_bytes(),b'x')
