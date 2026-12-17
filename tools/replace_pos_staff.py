"""Replace the training POS roster with reviewed private employee data.

Run in the staging Odoo shell. Dry-run by default. Preserve the existing
administrator login and PIN, keep prior employee records archived, and
limit new employees to basic POS permissions without backend users.
"""
import hashlib
import json
import os
import secrets
from pathlib import Path

from odoo import Command


def require(ok, message):
    if not ok:
        raise ValueError(message)


def replace(env):
    require(env.cr.dbname == "moonlight_dev", "Training database only")
    raw = Path("/tmp/pos-staff.json").read_bytes()
    require(hashlib.sha256(raw).hexdigest() == os.environ["STAFF_SHA"],
            "Staff manifest digest mismatch")
    rows = json.loads(raw)
    require(rows and len({r["name"] for r in rows}) == len(rows),
            "Duplicate/missing employees")
    admin_rows = [r for r in rows if r["role"] == "admin"]
    basic_rows = [r for r in rows if r["role"] == "basic"]
    require(len(admin_rows) == 1 and basic_rows and len(rows) == 1 + len(basic_rows),
            "Need one existing administrator and basic employees")
    cfg = env.ref("__import__.ml_pos_config_1")
    employees = env["hr.employee"].sudo().with_company(cfg.company_id)
    admin = env.ref("base.user_admin")
    original = employees.search([("user_id", "=", admin.id), ("company_id", "=", cfg.company_id.id)])
    require(len(original) == 1 and original.pin, "Existing administrator employee/PIN not found")
    admin_pin = original.pin
    retired = employees.browse()
    for role in ("administrator", "manager", "cashier", "waiter"):
        old = env.ref("__import__.ml_demo_staff_" + role, raise_if_not_found=False)
        if old and old.active:
            retired |= old
    permitted = cfg.minimal_employee_ids | cfg.basic_employee_ids | cfg.advanced_employee_ids
    require(not (permitted - original - retired).filtered(lambda e: e.active),
            "Unexpected active POS employees")
    # Permit the empty, unstarted training register; do not post or close it.
    current = cfg.current_session_id
    require(not current or (current.state == "opening_control" and not current.order_ids),
            "Register contains active work")
    original_login = admin.login
    admin_groups = admin.group_ids.ids
    require(not original & retired, "Refusing to archive owner")
    all_pins = set(employees.with_context(active_test=False).search([]).mapped("pin"))
    def new_pin():
        while True:
            candidate = str(100000 + secrets.randbelow(900000))
            if candidate not in all_pins:
                all_pins.add(candidate)
                return candidate
    def values(row):
        out = {"name": row["name"]}
        for key in ("work_email", "work_phone", "image_1920", "job_title"):
            if row.get(key):
                out[key] = row[key]
        return out
    original.with_context(tracking_disable=True).write(values(admin_rows[0]))
    new = employees.browse()
    for row in basic_rows:
        require(not employees.with_context(active_test=False).search_count([
            ("name", "=", row["name"]), ("company_id", "=", cfg.company_id.id)
        ]), "Employee already exists")
        new |= employees.with_context(tracking_disable=True, mail_create_nosubscribe=True).create(
            dict(values(row), company_id=cfg.company_id.id, pin=new_pin()))
    retired.with_context(tracking_disable=True).write({"active": False})
    cfg.write({
        "minimal_employee_ids": [Command.clear()],
        "basic_employee_ids": [Command.set(new.ids)],
        "advanced_employee_ids": [Command.set(original.ids)],
    })
    env.flush_all()
    cfg.invalidate_recordset()
    effective = employees.search(cfg._employee_domain(admin.id))
    require(set(effective.ids) == set((original | new).ids), "Unexpected visible employee roster")
    require(set(cfg.basic_employee_ids.ids) == set(new.ids), "Wrong basic POS roster")
    require(set(cfg.advanced_employee_ids.filtered(lambda e: e.active).ids) == set(original.ids),
            "Wrong advanced POS roster")
    require(not new.mapped("user_id") and all(new.mapped("pin")), "Unexpected user or missing PIN")
    require(original.pin == admin_pin and admin.login == original_login
            and admin.group_ids.ids == admin_groups, "Administrator access changed")
    require(not retired.filtered(lambda e: e.active), "Test employees still active")
    if os.environ.get("STAFF_APPLY") == "yes":
        env.cr.commit()
        print("STAFF COMMITTED", len(effective), "retired", len(retired))
    else:
        env.cr.rollback()
        print("STAFF DRY RUN PASSED", len(rows))


if "env" in globals():
    try:
        replace(env)
    except Exception:
        env.cr.rollback()
        raise
