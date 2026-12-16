"""Run via odoo shell on a disposable database only."""
import csv
from pathlib import Path


def check_catalog():
    assert env.cr.dbname == 'moonlight_dev'
    csv.field_size_limit(12_000_000)
    for _ in range(2):
        for model in ('pos.category', 'product.template'):
            with (Path('/tmp/catalog') / (model + '.csv')).open() as file:
                data = csv.reader(file)
                result = env[model].load(next(data), list(data))
                assert result['ids'], result['messages']
        product = env.ref('__import__.moonlight_item_01')
        sibling = env.ref('__import__.moonlight_item_02')
        assert product != sibling and product.name == sibling.name == 'Demo Tea'
        assert product.list_price == 1.25 and product.available_in_pos
        assert product.image_1920
        child = env.ref('__import__.moonlight_cat_b')
        assert child.parent_id == env.ref('__import__.moonlight_cat_a')
        assert product.pos_categ_ids == child
        assert env['product.template'].search_count([('name', '=', 'Demo Tea')]) == 2


try:
    check_catalog()
finally:
    env.cr.rollback()
