{
    "name": "Moonlight POS Screensaver",
    "version": "19.0.1.1.0",
    "license": "LGPL-3",
    "depends": ["point_of_sale"],
    "data": ["views/res_config_settings.xml"],
    "assets": {"point_of_sale._assets_pos": [
        "moonlight_pos_saver/static/src/saver_policy.js",
        "moonlight_pos_saver/static/src/saver.js",
        "moonlight_pos_saver/static/src/saver.xml",
        "moonlight_pos_saver/static/src/saver.css",
    ]},
    "installable": True,
}
