import pytest

from lubriflow.domain import RuleError, act, balance, get, today
from test_domain import ADMIN, FINANCE, bill, issue, order, post, receipt


pytest_plugins = ['test_domain']


def posted_bill(state):
    po = order(state)
    issue(state, po)
    receipt(state, po)
    invoice = bill(state, po)
    post(state, invoice)
    return invoice


def test_payment_proposal_requires_independent_approval_and_records_external_release(s):
    invoice = posted_bill(s)
    proposal = act(s, 'paymentProposal', dict(invoices=[dict(invoice=invoice, amount=52.5)], scheduledFor=today(), bankLedger='LED-BANK'), FINANCE)
    assert proposal['lines'][0]['invoice'] == invoice
    assert proposal['lines'][0]['amount'] == 52.5
    with pytest.raises(RuleError, match='different'):
        act(s, 'approvePaymentProposal', dict(id=proposal['id'], reason='self'), FINANCE)
    act(s, 'approvePaymentProposal', dict(id=proposal['id'], reason='reviewed'), ADMIN)
    with pytest.raises(RuleError, match='proposer'):
        act(s, 'recordPaymentProposal', dict(id=proposal['id'], date=today(), reference='BANK-BATCH-1'), FINANCE)
    result = act(s, 'recordPaymentProposal', dict(id=proposal['id'], date=today(), reference='BANK-BATCH-1'), ADMIN)
    assert result['status'] == 'Recorded externally'
    assert get(s, 'paymentProposals', proposal['id'])['payments']
    assert balance(s, get(s, 'invoices', invoice)) == 0
    assert get(s, 'invoices', invoice)['status'] == 'Paid'


def test_payment_proposal_rejects_duplicate_active_invoice_and_stale_amount(s):
    invoice = posted_bill(s)
    first = act(s, 'paymentProposal', dict(invoices=[dict(invoice=invoice, amount=52.5)]), FINANCE)
    with pytest.raises(RuleError, match='active payment proposal'):
        act(s, 'paymentProposal', dict(invoices=[dict(invoice=invoice, amount=52.5)]), ADMIN)
    act(s, 'approvePaymentProposal', dict(id=first['id'], reason='reviewed'), ADMIN)
    act(s, 'pay', dict(id=invoice, amount=1, reference='EARLY-PAY'), ADMIN)
    with pytest.raises(RuleError, match='invoice changed'):
        act(s, 'recordPaymentProposal', dict(id=first['id'], date=today(), reference='STALE-BATCH'), ADMIN)


def test_payment_proposal_can_settle_a_service_supplier_invoice(s):
    service = act(s, 'accountingInvoice', dict(side='supplier', party=s['suppliers'][0]['id'], amount=25,
                                                taxAmount=0, account='LED-PUR', reference='SERVICE-PAY',
                                                reason='Freight service'), FINANCE)
    proposal = act(s, 'paymentProposal', dict(invoices=[dict(collection='accountingDocuments', invoice=service['id'], amount=25)]), FINANCE)
    assert proposal['lines'][0]['collection'] == 'accountingDocuments'
    act(s, 'approvePaymentProposal', dict(id=proposal['id'], reason='reviewed'), ADMIN)
    result = act(s, 'recordPaymentProposal', dict(id=proposal['id'], date=today(), reference='SERVICE-BATCH'), ADMIN)
    assert result['status'] == 'Recorded externally'
    assert get(s, 'fundAllocations', s['fundAllocations'][0]['id'])['invoice'] == service['id']
