import pytest

from lubriflow.domain import RuleError, act, get
from test_domain import ADMIN


pytest_plugins = ['test_domain']


def test_three_decimal_supplier_balance_and_partial_credit(s):
    from lubriflow.domain import balance
    from test_domain import issue, receipt, post

    line = dict(item=s["items"][0]["id"], price="1.235", qty=2)
    po = act(s, "order", dict(supplier=s["suppliers"][0]["id"], currency="KWD",
             rate="3", tax=0, lines=[line]), ADMIN)["id"]
    issue(s, po)
    receipt(s, po, 2)
    invoice = act(s, "invoice", dict(po=po, number="KWD-BILL", amount="2.470",
                  lines=[line]), ADMIN)["id"]
    post(s, invoice)
    credit = act(s, "credit", dict(invoice=invoice, lines=[dict(line, qty=1)],
                 number="KW-CR", reason="Return"), ADMIN)
    assert credit["amount"] == credit["appliedAmount"] == 1.235
    assert balance(s, get(s, "invoices", invoice)) == 1.235
    fund = act(s, "partyFunds", dict(side="supplier", party=s["suppliers"][0]["id"],
               amount="1.235", currency="KWD", rate="3", reference="KWD-SETTLE"), ADMIN)
    act(s, "allocateFunds", dict(fund=fund["id"], allocations=[dict(invoice=invoice, amount="1.235")]), ADMIN)
    assert get(s, "invoices", invoice)["status"] == "Paid"


def test_service_invoice_and_advance_preserve_three_decimal_transaction_amounts(s):
    supplier = s['suppliers'][0]['id']
    invoice = act(s, 'accountingInvoice', dict(side='supplier', party=supplier, amount='1.234', taxAmount='0.001',
                                                currency='KWD', rate='3.0', account='LED-PUR', reference='KWD-SERVICE',
                                                reason='Kuwaiti service'), ADMIN)
    assert (invoice['net'], invoice['taxAmount'], invoice['amount'], invoice['currency']) == (1.234, 0.001, 1.235, 'KWD')
    advance = act(s, 'partyFunds', dict(side='supplier', party=supplier, amount='2.345', currency='KWD', rate='3.0',
                                         reference='KWD-ADV'), ADMIN)
    assert get(s, 'partyFunds', advance['id'])['amount'] == 2.345


@pytest.mark.parametrize(('currency', 'amount'), [('JPY', '1.5'), ('KWD', '1.2345')])
def test_transaction_currency_rejects_minor_units_that_would_be_lost(s, currency, amount):
    with pytest.raises(RuleError, match='decimal places'):
        act(s, 'partyFunds', dict(side='supplier', party=s['suppliers'][0]['id'], amount=amount, currency=currency,
                                   rate='1.0', reference='BAD-' + currency), ADMIN)
