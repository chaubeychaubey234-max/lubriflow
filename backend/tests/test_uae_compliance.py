import pytest

from lubriflow.domain import RuleError, empty, today
from lubriflow.uae_compliance import corporate_tax_foundation, einvoice_readiness


def state():
    value = empty('UAE Trading')
    value['settings'].update(country='AE', currency='AED', taxRegistrationStatus='registered', taxId='100000000000001',
                             address='Dubai, UAE')
    return value


def test_corporate_tax_foundation_reports_accounting_basis_without_a_tax_claim():
    value = state()
    value['settings']['corporateTaxAdjustments'] = [dict(name='Reviewed adjustment', amount='12.50', date=today(), evidence='Working paper')]
    report = corporate_tax_foundation(value, today(), today())
    assert report['accountingProfitBeforeTax'] == 0.0
    assert report['unreviewedTaxableIncomeBasis'] == 12.5
    assert 'tax review required' in report['status']
    assert any('not a tax return' in text for text in report['limitations'])


def test_einvoice_readiness_flags_missing_tax_classification_without_certifying_compliance():
    value = state()
    value['customers'].append(dict(id='CUS-1', name='Customer'))
    value['salesInvoices'].append(dict(id='SI-1', status='Posted', number='INV-1', customer='CUS-1', date=today(),
                                       lines=[dict(item='ITEM-1', qty=1, price=10, taxRate=0)]))
    result = einvoice_readiness(value)
    assert result['invoicesChecked'] == 1
    assert result['issues'][0]['scope'] == 'SI-1'
    assert any('Not an e-invoice transmission' in text for text in result['limitations'])


def test_uae_compliance_tools_reject_non_uae_company():
    with pytest.raises(RuleError):
        corporate_tax_foundation(empty('Global'), today(), today())
