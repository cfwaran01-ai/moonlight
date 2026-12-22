"""Private recovery point on the isolated staging volume before feature changes."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def backup(root, db, files, name='pre-parity-20261221'):
    import psycopg2
    if db != 'moonlight_restore' or os.environ.get('PGHOST') != 'restore-db.railway.internal' or not root.is_mount():
        raise RuntimeError('Staging only')
    target = root / name
    if not target.exists():
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            work = Path(tmp)
            dump, archive = work/'database.dump', work/'files.tgz'
            with psycopg2.connect(dbname=db) as conn, conn.cursor() as c:
                c.execute("SELECT current_setting('server_version_num'),pg_database_size(current_database())")
                version, size = c.fetchone()
                print('Parity database version, size, free',version,size,shutil.disk_usage(root).free,flush=True)
                c.execute("SELECT name,state FROM ir_module_module WHERE name IN ('sale','sale_management','sale_stock')")
                print('Parity prior sales',c.fetchall(),flush=True)
                c.execute("SELECT use_presets,use_pricelist,pricelist_id FROM pos_config WHERE id=4")
                print('Parity prior register',c.fetchone(),flush=True)
                c.execute("SELECT count(*) FROM pos_session WHERE config_id=4 AND state='opened'")
                print('Parity open sessions',c.fetchone()[0],flush=True)
                c.execute("SELECT store_fname,checksum FROM ir_attachment WHERE store_fname IS NOT NULL")
                refs = dict(c.fetchall())
            subprocess.run(['pg_dump','-Fc','-f',str(dump),db],check=True)
            subprocess.run(['pg_restore','-f','/dev/null',str(dump)],check=True)
            with tarfile.open(archive,'w:gz') as out:
                out.add(files,arcname=db)
            with tarfile.open(archive) as src:
                for member in src:
                    if member.isfile():
                        name = member.name[len(db)+1:]
                        checksum = hashlib.file_digest(src.extractfile(member),'sha1').hexdigest()
                        expected = refs.pop(name, None)
                        if expected and expected != checksum:
                            raise RuntimeError('Attachment checksum mismatch')
            if refs:
                raise RuntimeError('Incomplete filestore')
            (work/'manifest.json').write_text(json.dumps({p.name:digest(p) for p in (dump,archive)}))
            work.rename(target)
    manifest = json.loads((target/'manifest.json').read_text())
    for name in ('database.dump','files.tgz'):
        if digest(target/name) != manifest[name]:
            raise RuntimeError('Recovery copy changed')
    print('Parity verified backup',[(n,(target/n).stat().st_size) for n in manifest],flush=True)
