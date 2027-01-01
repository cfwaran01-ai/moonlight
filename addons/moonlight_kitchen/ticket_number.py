"""The preparation-ticket reference deliberately differs from Odoo's POS ID."""
from datetime import timezone
from zoneinfo import ZoneInfo

BUSINESS_TIMEZONE = ZoneInfo("Africa/Mogadishu")


def business_month(order_date):
    """Odoo datetimes are UTC; use the restaurant's local calendar month."""
    if order_date.tzinfo is None:
        order_date = order_date.replace(tzinfo=timezone.utc)
    return order_date.astimezone(BUSINESS_TIMEZONE).strftime("%Y-%m")


def short_reference(period, number):
    return f"{period[2:4]}.{period[5:7]}.{number:03d}"
