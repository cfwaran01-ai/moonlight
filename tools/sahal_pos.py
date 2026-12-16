"""Review normalized Sahal credits against a read-only staging POS query."""
import csv
from datetime import datetime, time, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from tools.reconcile import match, rows

LOCAL = ZoneInfo('Africa/Mogadishu')


def utc_start(day):
    return datetime.combine(day, time.min, LOCAL).astimezone(timezone.utc).replace(tzinfo=None)


def review(env, method_id, day, statement, output):
    if env.cr.dbname != 'moonlight_dev':
        raise ValueError('Staging database required')
    method = env['pos.payment.method'].browse(method_id).exists()
    if not method or method.name.casefold() != 'sahal' or method.company_id != env.company:
        raise ValueError('Verify Sahal method and active company')
    payments = env['pos.payment'].search([
        ('payment_method_id', '=', method.id),
        ('pos_order_id.company_id', '=', env.company.id),
        ('pos_order_id.state', 'in', ['paid', 'done', 'invoiced']),
        ('payment_date', '>=', utc_start(day)),
        ('payment_date', '<', utc_start(day + timedelta(days=1))),
        ('amount', '>', 0),
    ])
    pos = {}
    for payment in payments:
        order = payment.pos_order_id
        if order.currency_id.name != 'USD':
            raise ValueError('Expected USD POS sales')
        stamp = payment.payment_date.replace(tzinfo=timezone.utc).astimezone(LOCAL)
        pos[str(payment.id)] = stamp.replace(tzinfo=None), Decimal(str(payment.amount))
    bank = rows(statement, True)
    if any(stamp.date() != day for stamp, _ in bank.values()):
        raise ValueError('Use one local day of Sahal credits')
    with open(output, 'x', newline='', encoding='utf8') as stream:
        writer = csv.writer(stream)
        writer.writerow(['status', 'pos_id', 'sahal_id'])
        writer.writerows(match(pos, bank))
