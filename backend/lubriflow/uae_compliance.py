"""UAE accounting-data readiness tools; never statutory submissions or advice."""

from .domain import require, valid_date, today, dec, money
from .finance import reports


def _uae_company(state):
    require(state['settings'].get('country') == 'AE' and state['settings'].get('currency') == 'AED',
            'This UAE readiness tool is available only for an AED UAE company.')


def corporate_tax_foundation(state, start, end):
    _uae_company(state)
    start, end = valid_date(start), valid_date(end)
    require(start <= end <= today(), 'Choose a completed reporting period.')
    financials = reports(state, start, end)
    accounting_profit = dec(financials['profitAndLoss']['netProfit'])
    adjustments = state['settings'].get('corporateTaxAdjustments', [])
    require(isinstance(adjustments, list), 'Corporate-tax adjustments must be configured as a list.')
    reviewed_adjustments, total_adjustments = [], dec(0)
    for entry in adjustments:
        if not isinstance(entry, dict) or entry.get('date', '') > end:
            continue
        value = dec(entry.get('amount', 0))
        total_adjustments += value
        reviewed_adjustments.append(dict(name=str(entry.get('name', 'Unlabelled adjustment'))[:200], amount=money(value),
                                         date=entry.get('date', ''), evidence=str(entry.get('evidence', ''))[:500]))
    return dict(
        status='Accounting basis only — tax review required', start=start, end=end, currency='AED',
        accountingProfitBeforeTax=money(accounting_profit), manualAdjustments=reviewed_adjustments,
        unreviewedTaxableIncomeBasis=money(accounting_profit + total_adjustments),
        limitations=['No UAE Corporate Tax calculation, election, relief, exemption, loss, related-party or filing determination is made',
                     'A qualified UAE tax professional must validate every adjustment and statutory period before use',
                     'This report is an accounting-data foundation, not a tax return or legal opinion'],
    )


def einvoice_readiness(state):
    _uae_company(state)
    settings = state['settings']
    issues = []
    if not settings.get('company'):
        issues.append(dict(scope='company', issue='Legal company name is missing.'))
    if not settings.get('address'):
        issues.append(dict(scope='company', issue='Company address is missing.'))
    if settings.get('taxRegistrationStatus') == 'registered' and not settings.get('taxId'):
        issues.append(dict(scope='company', issue='Registered company has no recorded TRN.'))
    customers = {customer['id']: customer for customer in state['customers']}
    checked = 0
    for invoice in state['salesInvoices']:
        if invoice.get('status') != 'Posted':
            continue
        checked += 1
        if not invoice.get('number'):
            issues.append(dict(scope=invoice['id'], issue='Invoice number is missing.'))
        customer = customers.get(invoice.get('customer'))
        if not customer or not customer.get('name'):
            issues.append(dict(scope=invoice['id'], issue='Customer identity is missing.'))
        if not invoice.get('lines'):
            issues.append(dict(scope=invoice['id'], issue='Invoice has no item lines.'))
        for position, line in enumerate(invoice.get('lines', []), start=1):
            if not line.get('taxTreatment'):
                issues.append(dict(scope=invoice['id'], line=position,
                                   issue='Tax treatment must be explicitly reviewed for e-invoice data readiness.'))
    return dict(
        status='Data readiness review required' if issues else 'Data fields complete — regulatory review still required',
        invoicesChecked=checked, issues=issues,
        limitations=['Not an e-invoice transmission, clearance, validation, registration or compliance certificate',
                     'UAE e-invoicing requirements and implementation dates must be validated against current official guidance and provider specifications'],
    )
