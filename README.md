# Moonlight ERP — Odoo 19 Community

Custom restaurant ERP extensions for Moonlight Café, based on **Odoo 19 Community Edition**.

**Status:** Initial project setup. The existing production Odoo instance has not yet been audited. This repository does not yet include a runnable Odoo installation or a completed POS application.

## Goals
- Reproduce the existing restaurant POS workflows and floor/table layout, based on a read-only audit.
- Import authorized product names, categories, prices, and images from the existing system.
- Support desktop, tablets, and phones.
- Prefer standard Odoo 19 Community capabilities, adding compatible community modules or custom addons only for proven gaps.
- Assess offline POS and safe reconnection/synchronization behavior before implementation.
- Start with Sahal Excel reconciliation; add an API adapter only when official documentation and credentials are available.
- Keep all production access and customer/business records private.

## Getting started
1. Review [PROJECT.md](PROJECT.md) and [PROGRESS.md](PROGRESS.md).
2. Inspect the source Odoo system through an authorized read-only session; never enter credentials in public files.
3. Document the precise feature differences between the source and Odoo 19 Community.
4. Build isolated custom addons and repeatable local test/deployment configuration.

**Never commit** `.env`, backups, API tokens, production data, or confidential exports. A public repository is for source code only.
