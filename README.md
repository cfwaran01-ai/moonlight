# Moonlight Café · Odoo 19 Community

See [scope](PROJECT.md) and [verification status](PROGRESS.md). This development stack uses synthetic data only. No live connectors.

## First installation
On a private machine with Docker Compose v2, run from the repository root in Bash or WSL.

```sh
(umask 077 && set -C && echo "DB_PASSWORD=$(openssl rand -hex 32)" > .env)
sh tests/install.sh
docker compose up -d web
```

Open http://127.0.0.1:8069 and change the initial Odoo administrator password immediately. Keep the server on loopback. The database user is privileged for isolated testing. Do not expose this stack or reuse production secrets. Scheduled jobs are disabled. Use `docker compose stop` and `docker compose start` to retain the database and filestore. Keep the original .env for restarts.

The installer checks module state, not business workflows. CI uses disposable storage. Persistent free hosting has not been verified. Store private exports outside the checkout.

## Moonlight Accounting

See [installation, access and reporting](docs/accounting.md) for the Community app. Standalone reconciliation is outside the current scope.
