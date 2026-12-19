# syntax=docker/dockerfile:1
FROM odoo:19.0
COPY --chown=root:root addons/ /mnt/extra-addons/
USER root
RUN cat > /usr/local/bin/moonlight.py <<'PY'
import os, pwd, re, tempfile
from pathlib import Path

def required(key):
    value = os.environ.get(key, "")
    if not value or any(c in value for c in "\r\n\0"):
        raise SystemExit("Missing or invalid " + key)
    return value

def main():
    user = pwd.getpwnam("odoo")
    root = Path("/var/lib/odoo")
    if required("RAILWAY_VOLUME_MOUNT_PATH") != str(root) or not root.is_mount():
        raise SystemExit("Mount the persistent Odoo volume at /var/lib/odoo")
    name = required("PGDATABASE")
    if not re.fullmatch("[a-zA-Z0-9_]+", name) or required("PGUSER") == "postgres":
        raise SystemExit("Use a dedicated database and non-superuser Odoo role")
    port = int(required("PORT"))
    if not 1024 <= port <= 65535:
        raise SystemExit("Use an unprivileged PORT")
    os.chown(root, user.pw_uid, user.pw_gid)
    os.initgroups(user.pw_name, user.pw_gid)
    os.setgid(user.pw_gid)
    os.setuid(user.pw_uid)
    os.environ["HOME"] = str(root)
    import psycopg2
    with psycopg2.connect(host=required("PGHOST"), port=int(required("PGPORT")),
                          user=required("PGUSER"), password=required("PGPASSWORD"),
                          dbname=name, connect_timeout=10) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT current_setting('is_superuser'), to_regclass('public.ir_module_module')")
            if cur.fetchone() != ("off", "ir_module_module"):
                raise SystemExit("Check database restore and Odoo role")
            cur.execute("SELECT latest_version FROM ir_module_module WHERE name='base' AND state='installed'")
            version = cur.fetchone()
            if not version or not version[0].startswith("19.0."):
                raise SystemExit("Expected Odoo 19 database")
            cur.execute("SELECT store_fname FROM ir_attachment WHERE store_fname IS NOT NULL AND store_fname <> '' LIMIT 1")
            row = cur.fetchone()
            if row and not (root / "filestore" / name / row[0]).is_file():
                raise SystemExit("Check matching filestore restore")
    conn.close()
    with tempfile.NamedTemporaryFile(mode="w", delete=False, dir="/tmp") as conf:
        print("[options]", file=conf)
        for option, key in (("admin_passwd","ODOO_MASTER_PASSWORD"), ("db_host","PGHOST"),
                            ("db_port","PGPORT"), ("db_user","PGUSER"), ("db_password","PGPASSWORD")):
            print(option, "=", required(key), file=conf)
    os.execvp("odoo", ["odoo", "-c", conf.name, "-d", name, "--db-filter=^"+name+"$",
        "--no-database-list", "--proxy-mode", "--http-port="+str(port),
        "--data-dir="+str(root), "--addons-path=/mnt/extra-addons",
        "--max-cron-threads="+("1" if os.getenv("ML_ENABLE_CRON")=="1" else "0")])

if __name__ == "__main__":
    main()
PY
RUN python3 -m py_compile /usr/local/bin/moonlight.py
ENTRYPOINT ["python3","/usr/local/bin/moonlight.py"]
