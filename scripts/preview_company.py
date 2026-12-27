"""Provision an isolated fictional UAE workspace for a local product review."""

import os
from datetime import date, timedelta
import secrets
from pathlib import Path
from sqlalchemy.engine import make_url
from lubriflow.config import settings
from lubriflow.auth import hash_password
from lubriflow.company_defaults import new_uae_company
from lubriflow.db import Session
from lubriflow.models import User, Tenant
from lubriflow.domain import today, add_days, act, totals
from lubriflow.repository import save


def provision():
    cfg = settings()
    url = make_url(os.environ["DATABASE_URL"])
    if (
        cfg.environment != "test"
        or cfg.messaging_live
        or url.database != "lubriflow_test"
        or cfg.app_origin not in {"http://127.0.0.1:3317", "http://127.0.0.1:3321", "http://127.0.0.1:3324", "http://127.0.0.1:3331","http://127.0.0.1:3327"}
    ):
        raise SystemExit("Use the isolated local preview with disabled messaging.")
    s = new_uae_company("Harbour Trading · Demo")

    def make(action, role="admin", **values):
        return act(s, action, values, dict(role=role, id="seed-" + role, name="Demo " + role))

    sources = []
    for vendor, name, price in [
        ("Dune Packaging", "Cartons", 5),
        ("Harbour Supply", "Cable ties", 8),
        ("Atlas Tools", "Tool kits", 145),
        ("Marina Paper", "Printer paper", 22),
        ("Cedar Trading", "Storage bins", 45),
    ]:
        sup = make("supplier", name=vendor, terms="Net 30", creditDays=30, leadDays=4)["id"]
        make("approveSupplier", id=sup, approved=True)
        make(
            "supplierMessaging",
            supplier=sup,
            channel="email",
            consent=True,
            evidence="Local simulation only",
            address=sup.lower() + "@example.invalid",
        )
        item = make("item", supplier=sup, name=name, price=price, unit="pcs", stock=0, reorder=10, target=50)[
            "id"
        ]
        sources.append((sup, item, price))
    for i, age in enumerate([6, 6, 5, 4, 4, 4, 3, 3, 2, 2, 2, 2, 1, 1, 0, 0, 0]):
        supplier, item, price = sources[i % 3]
        lines = [dict(item=item, qty=10 + i * 2, price=price)]
        day = (date.fromisoformat(today()) - timedelta(days=age)).isoformat()
        po = make("order", "buyer", date=day, due=add_days(day, 2), supplier=supplier, lines=lines, tax=5)[
            "id"
        ]
        if i == 16:
            continue
        make("submit", "buyer", id=po)
        if i in (12, 14, 15):
            continue
        make("approve", "approver", id=po)
        make("dispatch", "buyer", id=po)
        if i in (0, 3, 11):
            continue
        make("receipt", "stores", po=po, date=day, lines=lines)
        bill_lines = [dict(lines[0], price=price + (6 if i == 8 else 0))]
        amount = totals(dict(lines=bill_lines, tax=5))["total"]
        bill = make(
            "invoice",
            "finance",
            po=po,
            number=f"INV-{870 + i}",
            lines=bill_lines,
            tax=5,
            amount=amount,
            date=day,
            due=today(),
        )["id"]
        if i in (6, 13):
            continue
        make("match", "finance", id=bill)
        if i != 8:
            make("post", "finance", id=bill)
    for sup, item, price in sources[:2]:
        request = make("requisition", "requester", lines=[dict(item=item, qty=35, price=price)])["id"]
        make("approvePR", "approver", id=request)
    for supplier, _, price in sources[:2]:
        make(
            "quote",
            "buyer",
            supplier=supplier,
            valid=add_days(today(), 6),
            lines=[dict(item=sources[0][1], qty=100, price=price)],
        )
    make("master", collection="customers", name="Creek Retail")
    make("bankStatement", "finance", reference="PREVIEW-124", direction="credit", amount=75)
    code = secrets.token_hex(4)
    output = Path("var") / f"review-{code}.txt"
    with Session.begin() as db, output.open("x") as stream:
        os.chmod(output, 0o600)
        tenant = Tenant(name=s["settings"]["company"], settings={}, series={})
        db.add(tenant)
        db.flush()
        save(db, tenant, s)
        print(cfg.app_origin, "\nLocal preview with fictional records only.\n", file=stream)
        for role in ("admin", "buyer", "approver", "finance", "stores", "sales", "quality", "requester"):
            password = secrets.token_urlsafe(18)
            email = f"{role}.{code}@example.invalid"
            db.add(
                User(
                    tenant_id=tenant.id,
                    role=role,
                    email=email,
                    name="Demo " + role,
                    password_hash=hash_password(password),
                )
            )
            print(role, email, password, sep="   ", file=stream)
    print(output)


if __name__ == "__main__":
    provision()
