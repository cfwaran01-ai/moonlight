FROM odoo:19.0 AS payment_checks
USER root
# Use only server binaries. The Odoo image pins a newer PostgreSQL client.
RUN cd /tmp && apt-get update && apt-get download postgresql-16 && dpkg-deb -x postgresql-16_*.deb / && /usr/lib/postgresql/16/bin/postgres --version
COPY --chown=root:root addons/ /mnt/extra-addons/
COPY deployment/parity.py /tmp/parity.py
COPY deployment/test_payments.sh /tmp/test_payments.sh
USER odoo
RUN sh /tmp/test_payments.sh && touch /tmp/payments-passed

FROM odoo:19.0
COPY --from=payment_checks /tmp/payments-passed /usr/local/share/payments-passed
COPY --chown=root:root addons/ /mnt/extra-addons/
COPY deployment/restore.py /usr/local/bin/restore.py
COPY deployment/drive_backup.py /usr/local/bin/drive_backup.py
COPY deployment/parity_backup.py /usr/local/bin/parity_backup.py
COPY deployment/parity.py /usr/local/bin/parity.py
COPY deployment/menu_bridge.py /usr/local/bin/menu_bridge.py
USER root
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-client-16 && rm -rf /var/lib/apt/lists/*
RUN python3 -c "import sass,pathlib; sass.compile(string=pathlib.Path('/mnt/extra-addons/moonlight_accounting/static/src/finance.scss').read_text())"
RUN python3 -c "import requests" && python3 -m py_compile /usr/local/bin/drive_backup.py /usr/local/bin/restore.py && /usr/lib/postgresql/16/bin/pg_restore --version
ENTRYPOINT ["python3","/usr/local/bin/restore.py"]

