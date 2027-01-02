from . import board
from . import printing


def post_init_hook(env):
    env['pos.order']._ml_backfill_order_numbers()
