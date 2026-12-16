"""Offline, review-only matching of normalized single-currency Excel files."""
import argparse
import csv
from collections import defaultdict
from datetime import datetime
from decimal import Decimal
from openpyxl import load_workbook


def rows(path, bank=False):
    book = load_workbook(path, read_only=True)
    try:
        data = book.active.iter_rows(values_only=True)
        header = ('id', 'time', 'amount') + (('direction',) if bank else ())
        if next(data, None) != header:
            raise ValueError(f'Expected {header}')
        result = {}
        for i, row in enumerate(data, 2):
            if all(v is None for v in row):
                continue
            key, stamp, value = row[:3]
            if bank and row[3] == 'DEBIT':
                continue
            if bank and row[3] != 'CREDIT':
                raise ValueError(f'Unknown direction on row {i}')
            if not isinstance(key, str) or not key.isascii() or not key.isalnum() or key in result:
                raise ValueError(f'Invalid or repeated text ID on row {i}')
            amount = Decimal(str(value))
            if (not isinstance(stamp, datetime) or not amount.is_finite()
                    or amount <= 0 or amount != amount.quantize(Decimal('0.01'))):
                raise ValueError(f'Invalid time or amount on row {i}')
            result[key] = stamp, amount
        return result
    finally:
        book.close()


def match(pos, bank, seconds=300):
    by_amount = defaultdict(list)
    for key, (stamp, amount) in bank.items():
        by_amount[amount].append((key, stamp))
    left, right = defaultdict(list), defaultdict(list)
    for key, (stamp, amount) in pos.items():
        for ref, paid in by_amount[amount]:
            if abs((stamp - paid).total_seconds()) <= seconds:
                left[key].append(ref)
                right[ref].append(key)
    used = set()
    for key in pos:
        options = left[key]
        if len(options) == 1 and len(right[options[0]]) == 1:
            used.add(options[0])
            yield 'candidate', key, options[0]
        else:
            yield 'review' if options else 'pos_only', key, ''
    for ref in bank:
        if ref not in used:
            yield 'review' if right[ref] else 'bank_only', '', ref


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pos')
    parser.add_argument('sahal')
    parser.add_argument('output')
    args = parser.parse_args()
    pairs = list(match(rows(args.pos), rows(args.sahal, True)))
    with open(args.output, 'x', newline='', encoding='utf-8') as output:
        writer = csv.writer(output)
        writer.writerow(['status', 'pos_id', 'sahal_id'])
        writer.writerows(pairs)
