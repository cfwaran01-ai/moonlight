from odoo import api, SUPERUSER_ID
from odoo.addons.moonlight_online.identity import unify_admin_identity


def migrate(cr, version):
    # A one-time, business-specific display name migration.
    if cr.dbname in ('moonlight_dev', 'moonlight_restore'):
        unify_admin_identity(api.Environment(cr, SUPERUSER_ID, {}))
