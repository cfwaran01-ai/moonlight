"""Run only via Odoo shell in Moonlight staging. All business records roll back."""
import json
from odoo.exceptions import UserError


def test_board(env):
    if env.cr.dbname != 'moonlight_dev':
        raise RuntimeError('Staging only')
    cfg = env.ref('__import__.ml_pos_config_1')
    if cfg.current_session_id:
        raise RuntimeError('Use an idle test POS')
    kitchen = env.ref('__import__.ml_demo_kitchen')
    board = env['moonlight.kitchen.progress'].with_user(kitchen)
    session = env['pos.session'].create({'config_id':cfg.id})
    table = cfg.floor_ids[0].table_ids[0]
    order = env['pos.order'].create(dict(session_id=session.id, table_id=table.id,
               amount_total=0, amount_paid=0, amount_tax=0, amount_return=0))
    def ticket():
        return next((t for t in board.tickets() if t['id']==order.id),None)
    def send(qty):
        order.last_order_preparation_change=json.dumps({'lines':{'a':{
            'name':'Test tea','quantity':qty,'note':'No sugar'}}})
    def advance(t):
        board.advance(t['id'],t['revision'],t['stage'])
    def stale(t):
        try:
            advance(t)
        except UserError:
            return
        raise AssertionError('Stale change accepted')
    assert ticket() is None
    send(1)
    first=ticket()
    assert first['stage']=='new' and first['table']==table.table_number
    assert first['items'][0]['note']=='No sugar'
    advance(first)
    stale(first)
    second=ticket()
    assert second['stage']=='working'
    send(2)
    stale(second)
    assert ticket()['changed'] and ticket()['items'][0]['qty']==2
    advance(ticket())
    advance(ticket())
    assert ticket()['stage']=='ready'
    advance(ticket())
    assert ticket() is None
    send(3)
    assert ticket()['changed']
    order.state='cancel'
    assert ticket() is None
    print('KITCHEN FLOW PASSED')


try:
    test_board(env)
finally:
    env.cr.rollback()
