from odoo import api, SUPERUSER_ID
from odoo.addons.moonlight_online.admin_access import grant_moonlight_admin


def migrate(cr, version):
    # This is a business-specific authorization, not a generic addon policy.
    if cr.dbname in ('moonlight_dev', 'moonlight_restore'):
        grant_moonlight_admin(api.Environment(cr, SUPERUSER_ID, {}))
