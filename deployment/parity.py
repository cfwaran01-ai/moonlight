"""Run in the disposable build database or the backed-up Railway staging copy."""
from odoo import Command


def check(ok, what):
    if not ok:
        raise RuntimeError(what)


def exercise(env):
    check(env.cr.dbname == 'payment_test', 'Disposable tests only')
    attr = env['product.attribute'].create({'name': 'Size QA', 'create_variant': 'always'})
    values = env['product.attribute.value'].create([{'name': x, 'attribute_id': attr.id} for x in ('Small','Large')])
    template = env['product.template'].create(dict(name='QA coffee', list_price=5, type='consu',
        invoice_policy='order', attribute_line_ids=[Command.create(dict(
            attribute_id=attr.id,value_ids=[Command.set(values.ids)]))]))
    check(len(template.product_variant_ids)==2, 'Missing variants')
    customer = env['res.partner'].create({'name':'QA customer'})
    sale = env['sale.order'].create(dict(partner_id=customer.id, order_line=[Command.create(dict(
        product_id=template.product_variant_ids[0].id, product_uom_qty=2, price_unit=5))]))
    check(sale.state == 'draft' and sale.amount_untaxed == 10, 'Quotation')
    sale.action_confirm()
    check(sale.state == 'sale' and sale.picking_ids, 'Sales delivery')
    invoice = sale._create_invoices()
    check(invoice.move_type == 'out_invoice' and invoice.amount_untaxed == 10, 'Invoice')
    print('Parity QA passed: two variants, customer, quotation, confirmed sale, picking and invoice', flush=True)


def ensure_sales(env):
    root = env.ref('sale.sale_menu_root')
    admins = env['res.users'].search([('share','=',False), ('active','=',True)]).filtered(
        lambda u: u.id != 1 and u.has_group('base.group_system'))
    check(admins, 'No active settings administrator')
    if not root.active:
        root.active = True
    added = 0
    for user in admins:
        if not user.has_group('sales_team.group_sale_salesman'):
            user.write({'group_ids':[Command.link(env.ref('sales_team.group_sale_salesman').id)]})
            added += 1
        menus = env['ir.ui.menu'].with_user(user).load_web_menus(False)
        check(root.id in menus['root']['children'] and menus[root.id]['actionID'], 'Sales missing in administrator launcher')
    print('Parity Sales launcher administrators and new basic grants',len(admins),added,flush=True)


def configure(env):
    test = env.cr.dbname == 'payment_test'
    if test:
        cfg = env['pos.config'].create(dict(name='QA register', module_pos_restaurant=True, module_pos_hr=True))
    else:
        from menu_bridge import validate
        validate(env.cr.dbname)
        if env['ir.config_parameter'].get_param('moonlight.parity.version') == '1':
            ensure_sales(env)
            env['ir.config_parameter'].set_param('moonlight.parity.version','2')
            env.cr.commit()
            return
        cfg = env.ref('moonlight_menu.settings').register_id
        check(cfg.id == 4 and cfg.module_pos_restaurant, 'Wrong register')
    menu = env.ref('moonlight_menu.settings')
    prior = menu._snapshot()
    sessions = cfg.current_session_id.ids
    price = cfg._moonlight_setup()
    check(cfg.use_presets and cfg.use_pricelist and cfg.default_preset_id == env.ref('moonlight_workspace.dine'), 'Register flags')
    check(len(cfg.available_preset_ids)==2 and not cfg.available_preset_ids.fiscal_position_id
          and not cfg.available_preset_ids.pricelist_id, 'Unexpected price or tax override')
    check(cfg.current_session_id.ids == sessions and prior == menu._snapshot(), 'Session or catalog changed')
    for item in prior['items']:
        product = env['product.product'].browse(item['id'])
        check(cfg.currency_id.compare_amounts(price._get_product_price(product, 1), item['price']) == 0, 'Price mismatch')
    print('Parity verified register flags, sessions and prices',len(sessions),len(prior['items']),flush=True)
    ensure_sales(env)
    admin = env.ref('base.user_admin')
    visible = env['ir.ui.menu'].with_user(admin)._visible_menu_ids()
    for xmlid in ('point_of_sale.pos_config_menu_action_product_product','point_of_sale.menu_pos_preset',
                  'point_of_sale.pos_config_menu_action_product_pricelist','sale.sale_menu_root',
                  'sale.menu_sale_quotations','sale.menu_sale_order'):
        check(env.ref(xmlid).id in visible, 'Missing menu '+xmlid)
    check(env['ir.ui.menu'].search_count([('id','in',list(visible)),
        ('parent_id','=',env.ref('point_of_sale.pos_menu_products_configuration').id),
        ('action','=', 'ir.actions.act_window,%s' % env.ref('product.attribute_action').id)]), 'Missing attributes')
    print('Parity verified administrator menus: variants attributes presets pricelists sales',flush=True)
    for name in ('web.assets_web','web.assets_web_print','point_of_sale.assets_prod'):
        bundle = env['ir.qweb']._get_asset_bundle(name, js=False)
        css = bundle.css()
        check(css and not bundle.css_errors and b'## CSS error message' not in css.raw, 'CSS error '+name)
        print('Parity verified CSS', name, len(css.raw),flush=True)
    if test:
        exercise(env)
        env.cr.rollback()
    else:
        env['ir.config_parameter'].set_param('moonlight.parity.version','2')
        env.cr.commit()
    print('Parity complete',flush=True)


if 'env' in globals():
    configure(env)
