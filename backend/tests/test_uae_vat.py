from copy import deepcopy
import pytest
from lubriflow.domain import RuleError
from lubriflow.uae_vat import calculate, reconciliation
from lubriflow.domain import empty, today

DATA = dict(taxDate='2026-11-01', side='purchase', trn='100000000000001',
            lines=[dict(netAED='100.00', treatment='standard', recoveryPercent='50'),
                   dict(netAED='200', treatment='zero', recoveryPercent='0'),
                   dict(netAED='300', treatment='exempt', recoveryPercent='0')])


def test_preview_is_read_only_and_preserves_distinct_zero_and_exempt_treatments():
    before = deepcopy(DATA)
    result = calculate(DATA)
    assert DATA == before
    assert result['totals'] == dict(net='600.00', vat='5.00', gross='605.00', recoverableInputVat='2.50', nonrecoverableInputVat='2.50')
    assert [line['treatment'] for line in result['lines']] == ['standard', 'zero', 'exempt']
    assert not result['trnVerified']


@pytest.mark.parametrize('changes', [dict(taxDate='2017-12-31'), dict(trn='abc'),
                                   dict(lines=[dict(netAED='100', treatment='standard')]),
                                   dict(lines=[dict(netAED='100', treatment='standard', recoveryPercent=101)]),
                                   dict(lines=[dict(netAED='1.001', treatment='standard', recoveryPercent=100)]),
                                   dict(lines=[dict(netAED='100', treatment='reverse-charge', recoveryPercent=100)])])
def test_unsupported_or_unreviewed_values_are_rejected(changes):
    with pytest.raises(RuleError): calculate({**DATA, **changes})


def test_sales_preview_and_half_fils_rounding():
    result = calculate({**DATA, 'side': 'sale', 'lines': [dict(netAED='.10', treatment='standard')]})
    assert result['totals']['vat'] == '0.01'
    assert result['totals']['recoverableInputVat'] == '0.00'


def uae_state():
    state = empty('UAE Trading')
    state['settings'].update(country='AE', currency='AED', taxRegistrationStatus='registered',
                             taxId='100000000000001', taxRegime='UAE VAT')
    return state


def test_reconciliation_separates_tax_treatments_and_flags_ambiguous_zero_rates():
    state = uae_state()
    state['salesInvoices'].append(dict(id='SI-1', date=today(), status='Posted', tax=5, lines=[
        dict(item='A', qty=2, price=100, discount=0, taxRate=5, taxTreatment='standard'),
        dict(item='B', qty=1, price=50, discount=0, taxRate=0, taxTreatment='zero'),
        dict(item='C', qty=1, price=25, discount=0, taxRate=0),
    ]))
    state['invoices'].append(dict(id='BILL-1', date=today(), status='Posted', tax=5, lines=[
        dict(item='A', qty=1, price=80, discount=0, taxRate=5, taxTreatment='standard', inputTaxRecoveryPercent=50),
        dict(item='B', qty=1, price=10, discount=0, taxRate=0, taxTreatment='exempt'),
    ]))
    output = reconciliation(state, today(), today())
    assert output['sales'] == dict(standardNet=200.0, standardVat=10.0, zeroNet=50.0, exemptNet=0.0, outOfScopeNet=0.0)
    assert output['purchases'] == dict(standardNet=80.0, standardVat=4.0, zeroNet=0.0, exemptNet=10.0, outOfScopeNet=0.0,
                                       recoverableInputVat=2.0, nonrecoverableInputVat=2.0)
    assert output['reconciliation']['netVatBeforeEligibility'] == 6.0
    assert output['reconciliation']['netVatAfterRecordedRecovery'] == 8.0
    assert output['reviewIssues'][0]['id'] == 'SI-1'


def test_reconciliation_requires_registered_uae_company_and_never_claims_a_filing():
    with pytest.raises(RuleError):
        reconciliation(empty(), today(), today())
    state = uae_state()
    output = reconciliation(state, today(), today())
    assert output['status'] == 'Draft — review required'
    assert any('Not an FTA filing' in item for item in output['limitations'])


def test_reconciliation_requires_explicit_recovery_review_for_standard_purchase_tax():
    state = uae_state()
    state['invoices'].append(dict(id='BILL-RECOVERY', date=today(), status='Posted', tax=5,
                                  lines=[dict(item='A', qty=1, price=100, discount=0, taxRate=5, taxTreatment='standard')]))
    output = reconciliation(state, today(), today())
    assert output['purchases']['recoverableInputVat'] == 0.0
    assert any('recovery percentage' in issue['issue'] for issue in output['reviewIssues'])


def test_register_uses_header_tax_exchange_rate_and_signed_ledger_movements():
    state = uae_state()
    state['salesInvoices'].append(dict(id='SI-FX', date=today(), status='Posted', tax=5,
        currency='USD', rate='3.67', lines=[dict(qty=2, price=100, discount=10)]))
    state['journal'].append(dict(date=today(), entries=[
        dict(account='Output tax', credit=34.03), dict(account='Output tax', debit=1),
        dict(account='Input tax', debit=2)]))
    result = reconciliation(state, today(), today())
    assert result['sales']['standardNet'] == 660.6
    assert result['ledgerControls'][1] == dict(account='Output tax', ledger=33.03, register=33.03, difference=0)
    assert result['ledgerControls'][0]['difference'] == 2
    assert any(issue['id'] == 'Input tax' for issue in result['reviewIssues'])
    del state['salesInvoices'][0]['rate']
    result = reconciliation(state, today(), today())
    assert result['sales']['standardNet'] == 0
    assert any('Missing conversion' in issue['issue'] for issue in result['reviewIssues'])
