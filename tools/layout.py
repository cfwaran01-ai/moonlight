"""Convert private restaurant records into Odoo import files."""
import argparse
import csv
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.catalog import read

GEOMETRY = ['position_h', 'position_v', 'width', 'height']
TABLE = ['key', 'name', 'floor', 'seats', 'shape', *GEOMETRY]


def convert(source, target, *, provisional=False):
    floors = read(source / 'floors.csv', ['key', 'name'])
    tables = read(source / 'tables.csv', TABLE)
    if target.exists():
        raise FileExistsError(target)
    seen = set()
    with TemporaryDirectory(dir=target.parent) as tmp:
        folder = Path(tmp)
        with (folder / 'restaurant.floor.csv').open('w', newline='', encoding='utf8') as stream:
            writer = csv.writer(stream)
            writer.writerow(['id', 'name'])
            for key, row in floors.items():
                writer.writerow(['__import__.moonlight_floor_' + key, row['name']])
        with (folder / 'restaurant.table.csv').open('w', newline='', encoding='utf8') as stream:
            writer = csv.writer(stream)
            writer.writerow(['id', 'floor_id/id', 'table_number', 'seats', 'shape', *GEOMETRY])
            for key, row in tables.items():
                parent = row['floor']
                if parent not in floors or row['shape'] not in ('square', 'round'):
                    raise ValueError('Unknown floor or shape')
                if not all(re.fullmatch('[1-9][0-9]*', row[f]) for f in ('name', 'seats')):
                    raise ValueError('Expected positive table number and seats')
                identity = parent, row['name']
                if identity in seen:
                    raise ValueError('Repeated number on floor')
                coords = [row[f] for f in GEOMETRY]
                if provisional and not any(coords):
                    index = sum(p == parent for p, _ in seen)
                    coords = [str(24 + index % 6 * 110), str(24 + index // 6 * 110), '80', '80']
                if not all(re.fullmatch('-?[0-9]+', x) for x in coords) or min(map(int, coords[2:])) <= 0:
                    raise ValueError('Missing or invalid geometry')
                seen.add(identity)
                writer.writerow(['__import__.moonlight_table_' + key,
                                 '__import__.moonlight_floor_' + parent, row['name'],
                                 row['seats'], row['shape'], *coords])
        folder.rename(target)
    return len(floors), len(tables)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=Path)
    parser.add_argument('target', type=Path)
    parser.add_argument('--provisional', action='store_true')
    print('Floors: %s, tables: %s' % convert(**vars(parser.parse_args())))
