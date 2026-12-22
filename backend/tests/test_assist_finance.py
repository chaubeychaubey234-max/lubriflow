from copy import deepcopy
from datetime import timedelta

import pytest
from fastapi import HTTPException
from lubriflow.assist import perform_step, proposals
from lubriflow.domain import act, get, today
from lubriflow.messaging import queue
from lubriflow.models import now
from test_bank_group_reconciliation import receipts
from test_domain import ADMIN, BUYER, FINANCE, issue, order
from test_messaging import consent
from test_payment_proposals import posted_bill

pytest_plugins = ["test_domain"]


def test_selected_quote_previews_one_draft_with_quoted_terms(s):
    quote = act(s, "quote", dict(supplier=s["suppliers"][0]["id"], valid=today(), currency="EUR",
        rate=2, freight=7, tax=0, paymentDays=45, leadDays=3,
        lines=[dict(item=s["items"][0]["id"], qty=10, price=4)]), BUYER)
    [(action, data)] = proposals(s, "award", BUYER, quote["id"])
    preview = perform_step(deepcopy(s), action, data, BUYER)
    assert quote["status"] == "Received" and not s["orders"]
    assert perform_step(s, action, data, BUYER) == preview
    assert preview[0]["total"] == 47 and preview[0]["currency"] == "EUR"
    assert preview[0]["paymentDays"] == 45 and preview[0]["status"] == "Draft"
    assert get(s, "quotes", quote["id"])["status"] == "Awarded"


def test_payment_preview_then_review_without_disbursement(s):
    invoice = posted_bill(s)
    get(s, "invoices", invoice)["due"] = today()
    with pytest.raises(HTTPException) as denied:
        proposals(s, "payments", BUYER)
    assert denied.value.status_code == 403
    [(action, data)] = proposals(s, "payments", FINANCE)
    effects = perform_step(deepcopy(s), action, data, FINANCE)
    assert not s["paymentProposals"]
    assert perform_step(s, action, data, FINANCE) == effects
    assert effects[0]["lines"][0]["invoice"] == invoice
    assert effects[0]["status"] == "Pending review"
    assert not s["payments"] and not proposals(s, "payments", FINANCE)


def test_bank_preview_requires_same_currency_and_unique_match(s):
    [receipt] = receipts(s, [30])
    act(s, "bankStatement", dict(reference=receipt["reference"], amount=30, direction="debit"), ADMIN)
    voucher = get(s, "customerPayments", receipt["id"])
    voucher["currency"] = "USD" if s["settings"]["currency"] != "USD" else "EUR"
    assert not proposals(s, "bank", FINANCE)
    voucher["currency"] = s["settings"]["currency"]
    s["customerPayments"].append(dict(voucher, id="DUPLICATE"))
    assert not proposals(s, "bank", FINANCE)
    s["customerPayments"].pop()
    [(action, data)] = proposals(s, "bank", FINANCE)
    effects = perform_step(deepcopy(s), action, data, FINANCE)
    assert effects[0]["transaction"] == receipt["id"]
    assert perform_step(s, action, data, FINANCE) == effects
    assert not proposals(s, "bank", FINANCE)


def test_followup_previews_recipient_content_and_respects_pending_message(s):
    consent(s)
    po = order(s)
    issue(s, po)
    get(s, "orders", po)["due"] = (now() - timedelta(days=1)).date().isoformat()
    initial = queue(s, "po", po, "email", BUYER)
    assert not proposals(s, "followups", BUYER)
    initial.update(status="Accepted", acceptedAt=(now() - timedelta(days=4)).isoformat())
    [(action, data)] = proposals(s, "followups", BUYER)
    [preview] = perform_step(deepcopy(s), action, data, BUYER)
    assert preview["recipient"] == "vendor@example.test" and preview["body"]
    assert len(s["communications"]) == 1
    assert perform_step(s, action, data, BUYER) == [preview]
    assert not proposals(s, "followups", BUYER)
