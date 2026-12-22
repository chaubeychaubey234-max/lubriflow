import pytest

from lubriflow.domain import RuleError, act, get, totals
from test_domain import ADMIN, FINANCE


pytest_plugins = ['test_domain']


def test_purchase_document_preserves_three_decimal_currency_lines(s):
    item = s['items'][0]['id']
    order = act(s, 'order', dict(supplier=s['suppliers'][0]['id'], currency='KWD', rate='12.25',
                                 lines=[dict(item=item, qty=2, price='1.234')]), ADMIN)
    assert order['currency'] == 'KWD'
    assert order['lines'][0]['price'] == 1.234
    assert totals(order)['total'] == 2.468

    act(s, 'submit', dict(id=order['id']), ADMIN)
    act(s, 'approve', dict(id=order['id']), ADMIN)
    act(s, 'dispatch', dict(id=order['id']), ADMIN)
    invoice = act(s, 'invoice', dict(po=order['id'], number='KWD-001',
                                     lines=[dict(item=item, qty=2, price='1.234')],
                                     amount='2.468'), ADMIN)
    assert get(s, 'invoices', invoice['id'])['amount'] == 2.468


def test_purchase_document_rejects_lost_three_decimal_currency_precision(s):
    with pytest.raises(RuleError, match='decimal places'):
        act(s, 'order', dict(supplier=s['suppliers'][0]['id'], currency='KWD', rate='12.25',
                             lines=[dict(item=s['items'][0]['id'], qty=1, price='1.2345')]), ADMIN)


def test_foreign_goods_payment_proposal_posts_base_ledger_translation(s):
    item = s['items'][0]['id']
    order = act(s, 'order', dict(supplier=s['suppliers'][0]['id'], currency='KWD', rate='12.25',
                                 lines=[dict(item=item, qty=2, price='1.234')]), ADMIN)
    act(s, 'submit', dict(id=order['id']), ADMIN)
    act(s, 'approve', dict(id=order['id']), ADMIN)
    act(s, 'dispatch', dict(id=order['id']), ADMIN)
    act(s, 'receipt', dict(po=order['id'], lines=[dict(item=item, qty=2, price='1.234')]), ADMIN)
    invoice = act(s, 'invoice', dict(po=order['id'], number='KWD-PAY-001',
                                     lines=[dict(item=item, qty=2, price='1.234')], amount='2.468'), ADMIN)
    act(s, 'match', dict(id=invoice['id']), ADMIN)
    act(s, 'post', dict(id=invoice['id']), ADMIN)
    proposal = act(s, 'paymentProposal', dict(invoices=[dict(invoice=invoice['id'], amount='2.468')]), FINANCE)
    act(s, 'approvePaymentProposal', dict(id=proposal['id'], reason='reviewed'), ADMIN)
    act(s, 'recordPaymentProposal', dict(id=proposal['id'], reference='KWD-BATCH'), ADMIN)
    payment = s['payments'][0]
    entry = next(j for j in s['journal'] if j['reference'] == payment['id'])
    assert payment['currency'] == entry['currency'] == 'KWD'
    assert entry['rate'] == '12.25'
    assert sum(line['debit'] - line['credit'] for line in entry['entries']) == 0
    assert get(s, 'invoices', invoice['id'])['status'] == 'Paid'
