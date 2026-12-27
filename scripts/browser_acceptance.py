import json
import os
import secrets
import subprocess
from pathlib import Path
from sqlalchemy.engine import make_url
from lubriflow.config import settings
from lubriflow.db import Session
from lubriflow.auth import hash_password
from lubriflow.models import Tenant, User
from lubriflow.domain import act, today, get
from lubriflow.company_defaults import new_uae_company
from lubriflow.repository import save
from test_domain import ADMIN, order, issue, receipt, bill, post


def fixture(inspection):
    state = new_uae_company("Dubai Test Trading")
    state["settings"]["separation"] = False
    vendor = act(state, "supplier", dict(name="Dubai Supplies"), ADMIN)["id"]
    act(state, "approveSupplier", dict(id=vendor, approved=True), ADMIN)
    item = act(
        state, "item", dict(name="Cartons", unit="pcs", supplier=vendor, price=5, reorder=5, target=10), ADMIN
    )["id"]
    po = order(state)
    issue(state, po)
    receipt(state, po, 4)
    invoice = bill(state, po, 4)
    post(state, invoice)
    get(state, "invoices", invoice)["due"] = today()
    receipt(state, po, 6)
    bill(state, po, 6, "INV-2")
    act(state, "quote", dict(supplier=vendor, valid=today(), lines=[dict(item=item, qty=10, price=5)]), ADMIN)
    if inspection:
        qa = act(
            state,
            "item",
            dict(name="Inspected cartons", unit="pcs", supplier=vendor, price=5, quality=True),
            ADMIN,
        )["id"]
        qa_po = act(
            state, "order", dict(supplier=vendor, lines=[dict(item=qa, qty=10, price=5)], tax=5), ADMIN
        )["id"]
        issue(state, qa_po)
        receipt(state, qa_po, 10)
        bill(state, qa_po, 10, "HOLD-BILL")
    password = secrets.token_urlsafe(22)
    email = secrets.token_hex(8) + "@example.test"
    reviewer = secrets.token_hex(8) + "@example.test"
    staff = {role: secrets.token_hex(8) + "@example.test" for role in ("buyer", "approver", "stores")}
    state["settings"]["separation"] = True
    with Session.begin() as db:
        tenant = Tenant(name="Dubai Test Trading", settings={}, series={})
        db.add(tenant)
        db.flush()
        save(db, tenant, state)
        for role, address in staff.items():
            db.add(
                User(
                    tenant_id=tenant.id,
                    email=address,
                    name=role,
                    role=role,
                    password_hash=hash_password(password),
                )
            )
        db.add(
            User(
                tenant_id=tenant.id,
                email=email,
                name="Test",
                role="admin",
                password_hash=hash_password(password),
            )
        )
        db.add(
            User(
                tenant_id=tenant.id,
                email=reviewer,
                name="Reviewer",
                role="finance",
                password_hash=hash_password(password),
            )
        )
    return dict(email=email, password=password, reviewer=reviewer, **staff)


if __name__ == "__main__":
    cfg = settings()
    url = make_url(os.environ["DATABASE_URL"])
    if cfg.environment != "test" or url.database != "lubriflow_test" or cfg.messaging_live:
        raise SystemExit("Requires ENVIRONMENT=test, lubriflow_test database and disabled live messaging.")
    if cfg.app_origin not in {"http://127.0.0.1:3317", "http://127.0.0.1:3321", "http://127.0.0.1:3324", "http://127.0.0.1:3331","http://127.0.0.1:3327", "http://localhost:3000"}:
        raise SystemExit("Use a local test frontend on 127.0.0.1:3317 or localhost:3000.")
    script = Path(__file__).resolve().parents[1] / "frontend" / "tests" / "purchase.cjs"
    data = dict(base=cfg.app_origin, payment=fixture(False), inspection=fixture(True))
    subprocess.run(["node", str(script)], input=json.dumps(data), text=True, check=True)
