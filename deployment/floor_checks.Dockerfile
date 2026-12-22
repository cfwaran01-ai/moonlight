FROM odoo:19.0 AS payment_checks
USER root
# Use only server binaries. The Odoo image pins a newer PostgreSQL client.
RUN cd /tmp && apt-get update && apt-get download postgresql-16 && dpkg-deb -x postgresql-16_*.deb / && /usr/lib/postgresql/16/bin/postgres --version
COPY --chown=root:root addons/ /mnt/extra-addons/
COPY deployment/parity.py /tmp/parity.py
COPY deployment/test_payments.sh /tmp/test_payments.sh
USER odoo
RUN sh /tmp/test_payments.sh && touch /tmp/payments-passed

USER root
ENV PLAYWRIGHT_BROWSERS_PATH=/opt/browsers
RUN apt-get update && apt-get install -y python3-pip && python3 -m pip install --break-system-packages playwright==1.55.0 && python3 -m playwright install --with-deps chromium --only-shell
COPY tests/qa_browser.py /tmp/browser.py
COPY deployment/check_browser.sh /tmp/check_browser.sh
USER odoo
RUN sh /tmp/check_browser.sh
ENTRYPOINT ["cat","/tmp/payments-passed"]
