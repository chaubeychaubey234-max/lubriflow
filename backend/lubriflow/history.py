"""Historical AED transactions. Simulation and commit both call the normal domain commands."""

from typing import Literal
from pydantic import BaseModel, ConfigDict, Field
from .domain import act, dec, require, valid_date, today
from .accounting import invoice_open


class SourceRow(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    reference: str = Field(min_length=1, max_length=80)
    date: str
    amount: str = Field(pattern=r"^[0-9]{1,12}(\.[0-9]{1,2})?$")


class Settlement(SourceRow):
    side: Literal["supplier", "customer"]
    party: str = Field(min_length=1)
    invoice: str = Field(min_length=1)
    bankLedger: str = Field(min_length=1)
    total: str = Field(pattern=r"^[0-9]{1,12}(\.[0-9]{1,2})?$")


class Movement(SourceRow):
    item: str = Field(min_length=1)
    qty: str = Field(pattern=r"^[0-9]{1,10}(\.[0-9]{1,6})?$")
    fromWarehouse: str = Field(min_length=1)
    toWarehouse: str
    bin: str
    toBin: str
    lot: str
    serial: str
    reason: str = Field(min_length=1, max_length=240)


class Settlements(BaseModel):
    model_config = ConfigDict(extra="forbid")
    revision: int
    rows: list[Settlement] = Field(min_length=1, max_length=100)


class Movements(BaseModel):
    model_config = ConfigDict(extra="forbid")
    revision: int
    rows: list[Movement] = Field(min_length=1, max_length=100)


def groups(rows):
    batches = {}
    for row in rows:
        batches.setdefault(row.reference.casefold(), []).append(row.model_dump())
    return [dict(rows=batch) for batch in batches.values()]


def settle(state, data, identity):
    rows = data["rows"]
    first = rows[0]
    ref = first["reference"]
    side = first["side"]
    require(
        all(
            all(r[k] == first[k] for k in ("date", "reference", "side", "party", "bankLedger", "total"))
            for r in rows
        ),
        "Payment rows must share reference, party, date, bank and total.",
    )
    require(
        sum((dec(r["amount"]) for r in rows), dec(0)) == dec(first["total"]),
        "Payment allocations must equal the independent payment total.",
    )
    require(
        not any(
            str(p.get("reference", "")).casefold() == ref.casefold()
            for key in ("payments", "customerPayments", "fundRefunds", "partyFunds")
            for p in state[key]
        ),
        "Payment reference already recorded.",
    )
    require(
        any(
            b["id"] == first["bankLedger"]
            and b["type"] in {"bank", "cash"}
            and (b.get("currency") or "AED") == "AED"
            for b in state["ledgers"]
        ),
        "Select an AED bank or cash ledger.",
    )
    allocations = []
    for row in rows:
        inv, outstanding = invoice_open(state, side, row["invoice"])
        require(
            inv[side] == first["party"] and inv.get("currency", "AED") == "AED",
            "Invoice must match the AED payment and party.",
        )
        require(0 < dec(row["amount"]) <= outstanding, "Payment exceeds the open invoice or is zero.")
        require(
            not any(
                line["invoice"] == inv["id"]
                for proposal in state["paymentProposals"]
                if proposal["status"] in {"Approved", "Pending review"}
                for line in proposal["lines"]
            ),
            "Resolve the outstanding payment proposal before migration.",
        )
        allocations.append(dict(invoice=inv["id"], amount=row["amount"]))
    fund = act(
        state,
        "partyFunds",
        dict(
            side=side,
            party=first["party"],
            date=first["date"],
            amount=first["total"],
            reference=ref,
            currency="AED",
            bankLedger=first["bankLedger"],
        ),
        identity,
    )
    act(state, "allocateFunds", dict(fund=fund["id"], date=first["date"], allocations=allocations), identity)
    return dict(fund, allocations=allocations)


def move_stock(state, row, identity):
    ref = row["reference"]
    require(
        not any(
            ref.casefold() in (m["reference"].casefold(), m.get("sourceReference", "").casefold())
            for m in state["stockMoves"]
        ),
        "Stock reference already recorded.",
    )
    require(row["toWarehouse"] or not row["toBin"], "A destination bin requires a warehouse.")
    action = "relocateStock" if row["toWarehouse"] else "stockIssue"
    values = {k: v for k, v in row.items() if k not in ("reference", "amount")}
    values["reason"] = ref + " — " + row["reason"]
    result = act(state, action, values, identity)
    moves = [m for m in state["stockMoves"] if m["reference"] == result["id"]]
    outgoing = [m for m in moves if m["qty"] < 0]
    require(
        len(outgoing) == 1 and dec(outgoing[0]["value"]) == dec(row["amount"]),
        "Source value does not agree with stock costing.",
    )
    if action == "relocateStock":
        require(
            sum((dec(m["qty"]) for m in moves), dec(0)) == 0
            and sum((dec(m["value"]) for m in moves if m["qty"] > 0), dec(0)) == dec(row["amount"]),
            "Transfer quantity or cost did not reconcile.",
        )
    for m in moves:
        m["sourceReference"] = ref
    return dict(row, id=result["id"], movements=[{k: v for k, v in m.items() if k != "at"} for m in moves])


def replay(state, action, data, identity):
    require(
        identity["role"] == "admin" and state["settings"]["currency"] == "AED",
        "Historical posting requires an AED company administrator.",
    )
    day = data["rows"][0]["date"] if action == "historicalSettlement" else data["date"]
    require(valid_date(day) <= today(), "Future movements cannot be imported.")
    count = len(state["journal"])
    result = (
        settle(state, data, identity)
        if action == "historicalSettlement"
        else move_stock(state, data, identity)
    )
    journals = state["journal"][: len(state["journal"]) - count]
    return [dict(result, journals=journals, entries=[e for j in journals for e in j["entries"]])]
