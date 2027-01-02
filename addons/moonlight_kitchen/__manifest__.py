{
    "name": "Moonlight Kitchen",
    "version": "19.0.1.5.0",
    "author": "Moonlight Café",
    "license": "LGPL-3",
    "depends": ["moonlight_base"],
    "data": ["kitchen.xml"],
    "post_init_hook": "post_init_hook",
    "assets": {"web.assets_backend": ["moonlight_kitchen/static/src/board.*", "moonlight_kitchen/static/src/print/ticket.js", "moonlight_kitchen/static/src/print/history.*"],
               "point_of_sale._assets_pos": ["moonlight_kitchen/static/src/print/ticket.js", "moonlight_kitchen/static/src/print/control.*", "moonlight_kitchen/static/src/order_number.*"]},
    "application": True,
}


