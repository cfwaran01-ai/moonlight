"""Build staging-only Odoo import CSVs from normalized private data."""
import argparse
import base64
import csv
import io
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

CATEGORIES = ['key', 'name', 'parent']
PRODUCTS = ['key', 'name', 'price', 'categories', 'description', 'photo']


def read(path, header):
    records = {}
    with path.open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != header:
            raise ValueError(f'Expected {header}')
        for i, row in enumerate(reader, 2):
            key = row['key']
            if (None in row or None in row.values() or not row['name'].strip()
                    or not re.fullmatch('[A-Za-z0-9_]+', key) or key in records):
                raise ValueError(f'Invalid or repeated record in {path.name} row {i}')
            records[key] = row
    if not records:
        raise ValueError(f'Empty {path.name}')
    return records


def photo(root, filename):
    if not filename:
        return ''
    path = root / filename
    if (not re.fullmatch(r'[A-Za-z0-9_-]+\.(png|jpe?g)', filename, re.I)
            or path.is_symlink() or path.stat().st_size > 8_000_000):
        raise ValueError('Invalid photo path or size')
    data = path.read_bytes()
    with Image.open(io.BytesIO(data), formats=['JPEG', 'PNG']) as image:
        if image.width * image.height > 16_000_000:
            raise ValueError('Oversized image')
        image.load()
    return base64.b64encode(data).decode('ascii')


def category_id(key):
    return '__import__.moonlight_cat_' + key


def build(source, destination):
    categories = read(source / 'categories.csv', CATEGORIES)
    products = read(source / 'products.csv', PRODUCTS)
    if destination.exists():
        raise FileExistsError(destination)
    with TemporaryDirectory(dir=destination.parent) as tmp:
        folder = Path(tmp)
        with (folder / 'pos.category.csv').open('w', newline='', encoding='utf8') as stream:
            writer = csv.writer(stream)
            writer.writerow(['id', 'name', 'parent_id/id'])
            pending = categories.copy()
            while pending:
                ready = [k for k, c in pending.items() if not c['parent'] or
                         (c['parent'] in categories and c['parent'] not in pending)]
                if not ready:
                    raise ValueError('Missing parent or category cycle')
                for key in ready:
                    row = pending.pop(key)
                    parent = row['parent']
                    writer.writerow([category_id(key), row['name'], category_id(parent) if parent else ''])
        with (folder / 'product.template.csv').open('w', newline='', encoding='utf8') as stream:
            writer = csv.writer(stream)
            writer.writerow(['id', 'name', 'list_price', 'available_in_pos',
                             'pos_categ_ids/id', 'description_sale', 'image_1920'])
            for key, row in products.items():
                refs = row['categories'].split('|') if row['categories'] else []
                if (not re.fullmatch(r'[0-9]+(?:\.[0-9]{1,2})?', row['price'])
                        or len(set(refs)) != len(refs) or set(refs) - categories.keys()):
                    raise ValueError('Invalid price or category reference')
                writer.writerow(['__import__.moonlight_item_' + key, row['name'], row['price'],
                                 'True', ','.join(map(category_id, refs)), row['description'],
                                 photo(source, row['photo'])])
        folder.rename(destination)
    return len(categories), len(products)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('destination', type=Path)
    counts = build(**vars(parser.parse_args()))
    print('Categories: %d, products: %d' % counts)
