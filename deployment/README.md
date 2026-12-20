# Moonlight restore rehearsal

Use only an isolated PostgreSQL 16 service called restore-db, with its own persistent PGDATA volume and initial database moonlight_restore. Create a separate restore service with the repository root as build context, deployment/Dockerfile and a dedicated volume at /var/lib/odoo. Never reuse the active service volume. No restore should run on the production branch.

Run python3 -m unittest discover -s deployment -v before deploying. Set PGHOST to restore-db.railway.internal, PGPORT to 5432, and use independent random PGPASSWORD and ODOO_MASTER_PASSWORD secrets. Temporarily reference the new PostgreSQL service password in RESTORE_BOOTSTRAP for initial role setup only. Never copy the source database credentials. Supply DUMP_HASH and FILES_HASH from the privately verified SHA256SUMS. These checks and expected counts are specific to the original port 8070 snapshot.

Keep the database private. Set ALLOW_INITIAL_UPLOAD=yes only for the authorized transfer. Set CHECK_RESTORED_COPY=yes only during the immutable restart check, before entering any test transactions. Only after authorization, map a temporary Railway HTTPS domain to 9090. Send the two exact binary bodies as PUT /db.dump and PUT /files.tgz with Content-Length. Do not use multipart encoding. The listener rejects downloads and shuts down after both digests match or the 20-minute window expires. Remove that domain after the transfer. Do not route traffic to 8069 during the restore.

Validate the database counts and every referenced attachment before enabling the menu modules. Confirm all eight modules load and check the history record count separately from posted journal entries. Remove the bootstrap reference and redeploy with /web/login as health check. Verify login, access restrictions, files, POS, kitchen routing and accounting against the original. Scheduled jobs stay disabled. Use only test transactions on a separate copy.

## Recovery and rollback

Preserve the original source dumps, matching filestore, checksums and exact addon revision privately. For a new snapshot quiesce writes first, take a custom PostgreSQL dump and tar the matching database filestore, checksum both and restore into new empty isolated volumes. Reconcile changes since the prior snapshot. Do not reuse a partially upgraded target or delete original volumes.

Before any approved cutover, back up the currently active database and filestore together and verify the restore independently. Retain old Railway deployments, domain mappings and Cloudflare versions. If validation fails, leave existing traffic unchanged. After a switch, suspend new writes, reconcile orders and payments recorded after the switch, and only then return traffic to the former services. Never replay receipts or replace a database to roll back application code.
