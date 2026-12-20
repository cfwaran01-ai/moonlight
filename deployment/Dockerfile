FROM odoo:19.0
COPY --chown=root:root addons/ /mnt/extra-addons/
COPY deployment/restore.py /usr/local/bin/restore.py
USER root
RUN python3 -m py_compile /usr/local/bin/restore.py && pg_restore --version
ENTRYPOINT ["python3","/usr/local/bin/restore.py"]
