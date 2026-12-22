"""Private staging backups. Only files marked by this OAuth app can expire."""
import hashlib
import json
import os
import re
import subprocess
import tempfile
import threading
import time
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

ZONE = timezone(timedelta(hours=3))
LIMIT = 5_000_000_000
DB = 'moonlight_restore'
ROOT = Path('/var/lib/odoo/filestore') / DB
API = 'https://www.googleapis.com/drive/v3/files'
FIELDS = 'id,name,parents,size,sha256Checksum,appProperties,trashed,ownedByMe,shared,createdTime'
TAG = 'moonlight-staging-v1'


def require(ok):
    if not ok:
        raise RuntimeError('backup validation failed')


def snapshot(dest):
    import psycopg2
    with psycopg2.connect(dbname=DB) as conn, conn.cursor() as cur:
        cur.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        cur.execute('SELECT pg_export_snapshot()')
        snap = cur.fetchone()[0]
        cur.execute('SELECT DISTINCT store_fname,checksum FROM ir_attachment WHERE store_fname IS NOT NULL')
        rows = cur.fetchall()
        require(rows)
        dump = dest.with_suffix('.sql')
        subprocess.run(['/usr/lib/postgresql/16/bin/pg_dump', '--snapshot='+snap,
                        '--no-owner','--no-privileges','-f',str(dump),DB],
                       timeout=1800, check=True)
        require(dump.stat().st_size > 0)
        with zipfile.ZipFile(dest, 'x', zipfile.ZIP_DEFLATED) as z:
            z.write(dump, 'dump.sql')
            for key, checksum in rows:
                require(re.fullmatch(r'[a-f0-9]{2}/[a-f0-9]{40}', key))
                src = (ROOT/key).resolve()
                require(ROOT.resolve() in src.parents)
                data = src.read_bytes()
                require(hashlib.sha1(data).hexdigest() == (checksum or key[3:]))
                z.writestr('filestore/'+key, data)
    with zipfile.ZipFile(dest) as z:
        require(z.testzip() is None)
    with dest.open('rb') as f:
        digest = hashlib.sha256()
        for chunk in iter(lambda: f.read(1048576), b""):
            digest.update(chunk)
        return digest.hexdigest()


class Drive:
    def __init__(self, cfg):
        import requests
        self.http = requests.Session()
        r = self.http.post('https://oauth2.googleapis.com/token', timeout=30,
            data=dict(grant_type='refresh_token', **{k:cfg[k] for k in
                 ('client_id','client_secret','refresh_token')}))
        r.raise_for_status()
        self.http.headers['Authorization'] = 'Bearer '+r.json()['access_token']

    def call(self, method, suffix='', **kw):
        r = self.http.request(method, API+suffix, timeout=90, **kw)
        r.raise_for_status()
        return r.json() if r.content else None

    def folder(self, fid):
        require(re.fullmatch(r'[A-Za-z0-9_-]+', fid))
        f = self.call('GET','/'+fid,params={'fields':'mimeType,ownedByMe,trashed,shared'})
        require(f['ownedByMe'] and not f['shared'] and not f['trashed']
                and f['mimeType']=='application/vnd.google-apps.folder')

    def listing(self, folder):
        params = dict(q=f"'{folder}' in parents and trashed=false",pageSize=1000,
                      fields=f'nextPageToken,incompleteSearch,files({FIELDS})')
        rows = []
        while True:
            page = self.call('GET',params=params)
            require(not page.get('incompleteSearch'))
            rows.extend(page['files'])
            if not page.get('nextPageToken'):
                return rows
            params['pageToken'] = page['nextPageToken']

    def read(self, fid):
        return self.call('GET','/'+fid,params={'fields':FIELDS})

    def upload(self, path, meta):
        url = 'https://www.googleapis.com/upload/drive/v3/files?uploadType=resumable'
        r = self.http.post(url, json=meta, timeout=60,
            headers={'X-Upload-Content-Type':'application/zip',
                     'X-Upload-Content-Length':str(path.stat().st_size)})
        r.raise_for_status()
        target = r.headers['Location']
        require(urlparse(target).scheme=='https' and urlparse(target).hostname=='www.googleapis.com')
        with path.open('rb') as f:
            r = self.http.put(target, data=f, timeout=1800, allow_redirects=False,
                              headers={'Content-Type':'application/zip'})
        require(r.status_code in (200,201))
        return self.read(r.json()['id'])


def meta(folder, kind, key, digest):
    return dict(name=f'Moonlight-{kind}-{key}.zip',parents=[folder],
                appProperties=dict(source=TAG,kind=kind,key=key,digest=digest))


def valid(f, folder, kind):
    p = f.get('appProperties', {})
    key = p.get('key','')
    sha = f.get('sha256Checksum','')
    pattern = r'\d{4}-\d\d' if kind=='monthly' else r'\d{4}-\d\d-\d\d-(00|06|12|18)'
    return (bool(re.fullmatch(pattern,key)) and bool(re.fullmatch('[a-f0-9]{64}',sha))
            and f.get('ownedByMe') and not f['shared'] and not f['trashed']
            and int(f['size'])>0 and all(f.get(k)==v for k,v in meta(folder,kind,key,sha).items()))


def run(d, auto, masters, now):
    require(auto != masters)
    d.folder(auto)
    d.folder(masters)
    slot = now.replace(hour=now.hour//6*6).strftime('%Y-%m-%d-%H')
    month = slot[:7]
    current = next((f for f in d.listing(auto) if valid(f,auto,'auto')
                    and f['appProperties']['key']==slot), None)
    if not current:
        with tempfile.TemporaryDirectory(dir='/tmp') as tmp:
            path = Path(tmp)/'backup.zip'
            sha = snapshot(path)
            current = d.upload(path, meta(auto,'auto',slot,sha))
            require(valid(current,auto,'auto') and current['sha256Checksum']==sha
                    and int(current['size'])==path.stat().st_size)
    monthly = [f for f in d.listing(masters) if f['name']==f'Moonlight-monthly-{month}.zip']
    if monthly:
        require(any(valid(f,masters,'monthly') for f in monthly))
    else:
        sha = current['sha256Checksum']
        copy = d.call('POST','/'+current['id']+'/copy',json=meta(masters,'monthly',month,sha))
        m = d.read(copy['id'])
        require(valid(m,masters,'monthly') and m['sha256Checksum']==sha and m['size']==current['size'])
    rows = [f for f in d.listing(auto) if valid(f,auto,'auto')]
    require(current in rows and int(current['size'])<=LIMIT)
    total = sum(int(f['size']) for f in rows)
    for old in sorted(rows, key=lambda f:f['createdTime']):
        if total<=LIMIT:
            break
        require(old['id']!=current['id'] and old['appProperties']['key']<slot)
        require(d.read(current['id'])==current and d.read(old['id'])==old)
        d.call('DELETE','/'+old['id'])
        total -= int(old['size'])
    require(total<=LIMIT)
    print('Drive backup verified', slot, 'rolling bytes', total, flush=True)


def start(secret):
    def worker():
        while True:
            try:
                cfg = json.loads(secret)
                now = datetime.now(ZONE)
                run(Drive(cfg), cfg['automatic'], cfg['masters'], now)
                start = now.replace(hour=now.hour//6*6, minute=0,second=0,microsecond=0)
                time.sleep(max(1,(start+timedelta(hours=6)).timestamp()-time.time()))
            except Exception as exc:
                print('Drive backup failed, retry in 15 minutes', type(exc).__name__,flush=True)
                time.sleep(900)
    threading.Thread(target=worker,daemon=True).start()
