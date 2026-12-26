"""Isolated Odoo 19 restore. Never point this service at the active PostgreSQL instance."""
import hashlib
import os
import pwd
import subprocess
import tarfile
import tempfile
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path('/var/lib/odoo')
DB = 'moonlight_restore'
ROLE = 'ml_restore'
FILES = ROOT / 'filestore' / DB
MODULES = {'moonlight_'+m for m in ('history','pos_saver','base','kitchen','credit','accounting')}
COUNTS = {'pos_order':5,'restaurant_table':96,'restaurant_floor':4,
          'hr_employee':7,'ir_attachment':1436,'res_users':9,'product_template':164,
          'account_move':0,'pos_payment_method':8,'stock_move':0,'pos_config':2,'pos_category':15,
          'res_groups_users_rel':43,'moonlight_history':85781}


def check(ok, label):
    if not ok:
        raise RuntimeError(label)


def receive(folder, spec):
    class Receiver(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(40)

        def do_PUT(self):
            key = self.path[1:]
            if key not in spec or self.headers.get('Transfer-Encoding'):
                return self.send_error(404)
            size, digest = spec[key]
            if self.headers.get_all('Content-Length') != [str(size)]:
                return self.send_error(400)
            dest = folder / key
            if dest.exists():
                return self.send_error(409)
            data = self.rfile.read(size)
            if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
                return self.send_error(422)
            with tempfile.NamedTemporaryFile(dir=folder,delete=False) as tmp:
                tmp.write(data)
                tmp.flush()
                os.fsync(tmp.fileno())
            os.link(tmp.name,dest)
            os.unlink(tmp.name)
            print('Validated',key,flush=True)
            self.send_response(201)
            self.end_headers()

        def log_message(self,*args):
            pass

    if not all((folder/n).is_file() for n in spec):
        deadline = folder / '.deadline'
        if not deadline.exists():
            deadline.write_text(str(time.time()+1200))
        with HTTPServer(('0.0.0.0',9090),Receiver) as server:
            server.timeout=2
            print('Waiting for pinned archives',flush=True)
            while not all((folder/n).is_file() for n in spec):
                check(time.time()<float(deadline.read_text()),'Upload window expired')
                server.handle_request()
    for name,(size,digest) in spec.items():
        data=(folder/name).read_bytes()
        check(len(data)==size and hashlib.sha256(data).hexdigest()==digest,'Archive mismatch')


def extract(archive, target):
    if target.exists():
        return
    target.parent.mkdir(parents=True,exist_ok=True)
    temp=Path(tempfile.mkdtemp(dir=target.parent))
    with tarfile.open(archive,'r:gz') as src:
        for item in src:
            if item.isdir():
                continue
            p=Path(item.name)
            check(item.isfile() and not p.is_absolute() and '..' not in p.parts,'Invalid member')
            path=temp/p
            path.parent.mkdir(parents=True,exist_ok=True)
            with path.open('xb') as out:
                out.write(src.extractfile(item).read())
    temp.rename(target)


def verify(c):
    for table,count in COUNTS.items():
        c.execute('SELECT count(*) FROM '+table)
        check(c.fetchone()[0]==count,table+' count changed')
    c.execute("SELECT count(*) FROM ir_attachment WHERE res_model='product.template' AND res_field='image_1920'")
    check(c.fetchone()[0]==162,'Product images')
    c.execute('SELECT store_fname,checksum FROM ir_attachment WHERE store_fname IS NOT NULL')
    rows=c.fetchall()
    check(len(rows)==1431,'Attachment count')
    for name,digest in rows:
        path=(FILES/name).resolve()
        check(FILES.resolve() in path.parents and path.is_file(),'Missing attachment')
        if digest:
            check(hashlib.sha1(path.read_bytes()).hexdigest()==digest,'Odoo checksum mismatch')
    c.execute("SELECT name FROM ir_module_module WHERE state='installed'")
    check(MODULES.issubset({r[0] for r in c.fetchall()}),'Missing source modules')
    c.execute('SELECT count(*) FROM moonlight_history')
    print('Original records verified',COUNTS,'filestore',len(rows),'history',c.fetchone()[0],flush=True)


def main():
    drive_secret = os.environ.pop("ML_DRIVE_OAUTH", "")
    import psycopg2
    os.umask(0o077)
    check(ROOT.is_mount() and os.environ['PGHOST']=='restore-db.railway.internal','Isolation check')
    user=pwd.getpwnam('odoo')
    os.chown(ROOT,user.pw_uid,user.pw_gid)
    os.setgroups([])
    os.setgid(user.pw_gid)
    os.setuid(user.pw_uid)
    os.environ.update(HOME=str(ROOT),PGDATABASE=DB,PGUSER=ROLE)
    folder=ROOT/'transfer'
    folder.mkdir(exist_ok=True)
    spec={'db.dump':(10115461,os.environ['DUMP_HASH']),'files.tgz':(23427172,os.environ['FILES_HASH'])}
    if os.getenv('ALLOW_INITIAL_UPLOAD') != 'yes':
        check(all((folder/name).is_file() for name in spec),'Initial upload disabled')
    receive(folder,spec)
    extract(folder/'files.tgz',FILES)
    bootstrap=os.environ.pop('RESTORE_BOOTSTRAP','')
    if bootstrap:
        with psycopg2.connect(dbname=DB,user='postgres',password=bootstrap) as conn:
            with conn.cursor() as c:
                c.execute("SELECT 1 FROM pg_roles WHERE rolname='ml_restore'")
                if not c.fetchone():
                    c.execute("CREATE ROLE ml_restore LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD %s",(os.environ['PGPASSWORD'],))
                    c.execute('ALTER DATABASE moonlight_restore OWNER TO ml_restore')
                    c.execute('CREATE EXTENSION IF NOT EXISTS unaccent')
                    c.execute('CREATE EXTENSION IF NOT EXISTS pg_trgm')
        conn.close()
    with psycopg2.connect(dbname=DB) as conn:
        with conn.cursor() as c:
            c.execute("SELECT current_setting('is_superuser'),to_regclass('public.ir_module_module')")
            superuser,base=c.fetchone()
            check(superuser=='off','Unsafe database role')
            if not base:
                c.execute("SELECT count(*) FROM pg_tables WHERE schemaname='public'")
                check(c.fetchone()[0]==0,'Refusing nonempty destination')
                conn.commit()
                subprocess.run(['/usr/lib/postgresql/16/bin/pg_restore','--no-comments','--single-transaction','--no-owner','--no-acl',
                                '--exit-on-error','-d',DB,str(folder/'db.dump')],check=True)
            if not (folder/'verified').exists():
                verify(c)
                (folder/'verified').touch()
    conn.close()
    from parity_backup import backup
    backup(ROOT, DB, FILES)
    with tempfile.NamedTemporaryFile(mode='w',delete=False) as config:
        print('[options]',file=config)
        for k,v in [('admin_passwd','ODOO_MASTER_PASSWORD'),('db_host','PGHOST'),
                    ('db_user','PGUSER'),('db_password','PGPASSWORD')]:
            print(k,'=',os.environ[v],file=config)
    args=['odoo','-c',config.name,'-d',DB,'--db-filter=^moonlight_restore$','--no-database-list',
          '--addons-path=/mnt/extra-addons','--data-dir=/var/lib/odoo','--max-cron-threads=0',
          '--proxy-mode','--http-port=8069']
    def inventory():
        with psycopg2.connect(dbname=DB) as db, db.cursor() as cur:
            cur.execute("SELECT latest_version FROM ir_module_module WHERE name='moonlight_online' AND state='installed'")
            installed = cur.fetchone()
            records = {}
            for table in ('restaurant_floor','restaurant_table','hr_employee','pos_order'):
                cur.execute('SELECT id FROM '+table)
                records[table] = set(cur.fetchall())
            return installed, records

    if (folder/'upgraded').exists():
        installed, before = inventory()
        if installed != ('19.0.1.2.0',):
            check(installed in [('19.0.1.0.0',),('19.0.1.1.0',)],'Unexpected online version')
            check(len(before['restaurant_floor'])==4 and len(before['restaurant_table'])==96,'Unexpected layout')
            backup(ROOT, DB, FILES, 'pre-floor-'+str(time.time_ns()))
            subprocess.run(args+['--no-http','--stop-after-init','--without-demo=all','-u','moonlight_online'],check=True)
            installed, after = inventory()
            check(installed==('19.0.1.2.0',) and before==after,'Floor upgrade verification failed')
            print('Floor access upgrade verified',flush=True)
    if not (folder/'upgraded').exists():
        subprocess.run(args+['--no-http','--stop-after-init','--without-demo=all','-i','moonlight_online','-u',','.join(sorted(MODULES))],check=True)
        with psycopg2.connect(dbname=DB) as db, db.cursor() as c:
            c.execute("SELECT name FROM ir_module_module WHERE state='installed'")
            check((MODULES|{'moonlight_online','moonlight_menu'}).issubset({r[0] for r in c.fetchall()}),'Incomplete upgrade')
        with psycopg2.connect(dbname=DB) as db, db.cursor() as c:
            c.execute("SELECT (SELECT count(*) FROM moonlight_history), (SELECT count(*) FROM restaurant_table), (SELECT count(*) FROM hr_employee), (SELECT count(*) FROM pos_order)")
            check(c.fetchone()==(85781,96,7,5),'Rehearsal counts changed')
            print('Rehearsal startup verified',flush=True)
        (folder/'upgraded').touch()
    if os.environ.get('CHECK_RESTORED_COPY') == 'yes':
        with psycopg2.connect(dbname=DB) as db, db.cursor() as c:
            c.execute("SELECT name FROM ir_module_module WHERE state='installed'")
            check((MODULES|{'moonlight_online','moonlight_menu'}).issubset({r[0] for r in c.fetchall()}),'Missing modules on restart')
            for table in ('pos_order','restaurant_table','restaurant_floor','hr_employee','moonlight_history','res_users','product_template'):
                c.execute('SELECT count(*) FROM '+table)
                count = c.fetchone()[0]
                # Normal POS testing adds orders after the one-time restore.
                check(count >= COUNTS[table] if table == 'pos_order' else count == COUNTS[table], table+' changed')
            c.execute("SELECT store_fname,checksum FROM ir_attachment WHERE store_fname IS NOT NULL")
            rows=c.fetchall()
            for key,digest in rows:
                path=(FILES/key).resolve()
                check(FILES.resolve() in path.parents and path.is_file(),'Missing file after restart')
                if digest:
                    check(hashlib.sha1(path.read_bytes()).hexdigest()==digest,'File differs after restart')
            c.execute("SELECT count(*) FROM ir_attachment WHERE res_model='product.template' AND res_field='image_1920'")
            check(c.fetchone()[0]==162,'Product image count after restart')
            c.execute("SELECT module_pos_hr,module_pos_restaurant,active FROM pos_config WHERE id=4")
            print('Restart verification passed, attachments:',len(rows),'register 4 HR/restaurant/active:',c.fetchone(),flush=True)
    if os.getenv('ML_PRIVATE_STAGING_SYNC') == 'yes':
        from menu_bridge import validate
        validate(DB)
        # Refresh the settings and queue views once on the restored staging copy.
        with psycopg2.connect(dbname=DB) as db, db.cursor() as cursor:
            cursor.execute("SELECT latest_version FROM ir_module_module WHERE name='moonlight_online' AND state='installed'")
            version = cursor.fetchone()
        if version == ('19.0.1.0.0',):
            subprocess.run(args + ['--no-http', '--stop-after-init', '--without-demo=all',
                                   '-u', 'moonlight_online'], check=True)
        with psycopg2.connect(dbname=DB) as db, db.cursor() as cursor:
            cursor.execute("SELECT value FROM ir_config_parameter WHERE key='moonlight.parity.version'")
            ready = cursor.fetchone()
        if ready != ('2',):
            subprocess.run(args + ['--no-http','--stop-after-init','--without-demo=all',
                                   '-i','moonlight_workspace'],check=True)
            with open('/usr/local/bin/parity.py') as script:
                subprocess.run(['odoo','shell',*args[1:],'--no-http'],stdin=script,check=True,
                               env=dict(os.environ, PYTHONPATH='/usr/local/bin'))
        # No general cron workers on restored data. Supervise just the menu loop.
        import signal
        with open('/usr/local/bin/menu_bridge.py') as script:
            server = subprocess.Popen(args)
            bridge = subprocess.Popen(['odoo','shell',*args[1:],'--no-http'],stdin=script)
            if drive_secret:
                from drive_backup import start
                start(drive_secret)
            def stop(*_):
                for child in (bridge, server):
                    if child.poll() is None:
                        child.terminate()
            signal.signal(signal.SIGTERM, stop)
            try:
                while server.poll() is None and bridge.poll() is None:
                    time.sleep(2)
            finally:
                stop()
            raise SystemExit(1)
    os.execvp('odoo',args)


if __name__=='__main__':
    main()

