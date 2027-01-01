{
    "name": "Moonlight Kitchen",
    "version": "19.0.1.3.0",
    "author": "Moonlight Café",
    "license": "LGPL-3",
    "depends": ["moonlight_base"],
    "data": ["kitchen.xml"],
    "assets": {"web.assets_backend": ["moonlight_kitchen/static/src/board.*", "moonlight_kitchen/static/src/print/ticket.js", "moonlight_kitchen/static/src/print/history.*"],
               "point_of_sale._assets_pos": ["moonlight_kitchen/static/src/print/ticket.js", "moonlight_kitchen/static/src/print/control.*"]},
    "application": True,
}


