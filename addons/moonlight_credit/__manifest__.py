{
    "name": "Moonlight POS Customer Credit",
    "version": "19.0.1.0.0",
    "license": "LGPL-3",
    "depends": ["point_of_sale", "pos_hr", "account"],
    "data": ["security/ir.model.access.csv", "views/credit.xml"],
    "assets": {"point_of_sale._assets_pos": [
        "moonlight_credit/static/src/credit.js",
        "moonlight_credit/static/src/credit.xml",
    ]},
    "installable": True,
}
