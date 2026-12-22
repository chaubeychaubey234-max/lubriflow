"""Read-only UAE domestic VAT calculation preview; not a return or eligibility decision."""
import re
from decimal import Decimal, ROUND_HALF_UP
from .domain import require, dec, valid_date, money, today, totals

STANDARD_RATE_SOURCE = 'https://tax.gov.ae/en/faq.aspx?keyword=Does+VAT+apply+to+all+goods+and+services'
RULE = dict(id='AE-DOMESTIC-VAT-2018', effectiveFrom='2018-01-01', standardRate='5',
            source=STANDARD_RATE_SOURCE, reviewedOn='2026-11-11')


def calculate(data):
    day = valid_date(data.get('taxDate'))
    require(day >= RULE['effectiveFrom'], 'No supported UAE VAT rules for this date.')
    require(data.get('side') in {'purchase', 'sale'}, 'Choose purchase or sale.')
    trn = data.get('trn')
    require(isinstance(trn, str) and re.fullmatch(r'[0-9]{15}', trn), 'TRN must contain exactly 15 digits.')
    lines = data.get('lines')
    require(isinstance(lines, list) and 1 <= len(lines) <= 100, 'Provide 1–100 lines.')
    output = []
    totals = {key: Decimal(0) for key in ('net', 'vat', 'gross', 'recoverableInputVat', 'nonrecoverableInputVat')}
    for line in lines:
        require(isinstance(line, dict), 'Each line must be an object.')
        treatment = line.get('treatment')
        require(treatment in {'standard', 'zero', 'exempt'}, 'Unsupported treatment; review imports/reverse charge separately.')
        net = dec(line.get('netAED'))
        require(0 <= net <= Decimal('10000000000') and net == net.quantize(Decimal('.01')),
                'Net AED must be nonnegative with at most two decimal places.')
        rate = Decimal(RULE['standardRate']) if treatment == 'standard' else Decimal(0)
        vat = (net * rate / 100).quantize(Decimal('.01'), rounding=ROUND_HALF_UP)
        recoverable = Decimal(0)
        if data['side'] == 'purchase':
            require('recoveryPercent' in line, 'Specify reviewed input-tax recovery percentage.')
            percentage = dec(line['recoveryPercent'])
            require(0 <= percentage <= 100, 'Recovery percentage must be 0–100.')
            recoverable = (vat * percentage / 100).quantize(Decimal('.01'), rounding=ROUND_HALF_UP)
        values = dict(net=net, vat=vat, gross=net+vat, recoverableInputVat=recoverable,
                      nonrecoverableInputVat=vat-recoverable if data['side'] == 'purchase' else Decimal(0))
        for key, value in values.items(): totals[key] += value
        output.append(dict(treatment=treatment, rate=str(rate), **{key: format(value, '.2f') for key, value in values.items()}))
    return dict(rule=RULE.copy(), taxDate=day, side=data['side'], currency='AED', lines=output,
                totals={key: format(value, '.2f') for key, value in totals.items()},
                trnFormatValid=True, trnVerified=False, status='Preview',
                limitations=['Domestic tax-exclusive AED amounts only', 'Treatment and recovery eligibility require review',
                             'TRN format check is not FTA verification', 'No posting, return preparation or filing'])


def _line_amounts(line, record, rate):
    values = totals(dict(lines=[line], tax=record.get('tax', 0), currency=record.get('currency', 'AED')))
    return dec(money(dec(values['subtotal']) * rate)), dec(money(dec(values['tax']) * rate))


def reconciliation(state, start, end):
    """Produce an internal UAE VAT reconciliation draft, never a filing payload.

    Zero-rated and exempt supplies cannot be inferred from a zero tax rate, so
    unlabelled zero-rated lines are deliberately surfaced for review.
    """
    start, end = valid_date(start), valid_date(end)
    require(start <= end <= today(), 'Choose a completed VAT reconciliation period.')
    settings = state['settings']
    require(settings.get('country') == 'AE' and settings.get('currency') == 'AED',
            'UAE VAT reconciliation is available only for an AED UAE company.')
    require(settings.get('taxRegistrationStatus') == 'registered',
            'Set UAE tax registration status to registered after independent review.')
    require(isinstance(settings.get('taxId'), str) and re.fullmatch(r'[0-9]{15}', settings['taxId']),
            'Enter a 15-digit UAE TRN before preparing a reconciliation.')

    buckets = {side: {name: Decimal(0) for name in ('standardNet', 'standardVat', 'zeroNet', 'exemptNet', 'outOfScopeNet')}
               for side in ('sales', 'purchases')}
    buckets['purchases'].update(recoverableInputVat=Decimal(0), nonrecoverableInputVat=Decimal(0))
    documents, issues = [], []

    def include(side, collection, record, sign=1):
        if not start <= record['date'] <= end:
            return
        rate = Decimal(1)
        if record.get('currency', 'AED') != 'AED':
            if not record.get('rate') or dec(record['rate']) <= 0:
                issues.append(dict(id=record['id'], collection=collection, line=0,
                                   issue='Missing conversion rate. Document excluded from AED totals.'))
                return
            rate = dec(record['rate'])
        for position, line in enumerate(record.get('lines', []), start=1):
            net, vat = _line_amounts(line, record, rate)
            treatment = line.get('taxTreatment')
            if treatment is None and dec(line.get('taxRate', record.get('tax', 0))) != 0:
                treatment = 'standard'
            if treatment not in {'standard', 'zero', 'exempt', 'out-of-scope'}:
                issues.append(dict(id=record['id'], collection=collection, line=position,
                                   issue='Classify this zero-rate line as zero-rated, exempt, or out-of-scope.'))
                treatment = 'unclassified'
            row = dict(id=record['id'], collection=collection, date=record['date'], side=side,
                       line=position, treatment=treatment, net=money(net * sign), vat=money(vat * sign))
            documents.append(row)
            if treatment == 'standard':
                buckets[side]['standardNet'] += net * sign
                buckets[side]['standardVat'] += vat * sign
                if side == 'purchases':
                    recovery = line.get('inputTaxRecoveryPercent')
                    if recovery in (None, ''):
                        issues.append(dict(id=record['id'], collection=collection, line=position,
                                           issue='Review input VAT recovery percentage before filing.'))
                        recovery = 0
                    recovery = dec(recovery)
                    require(0 <= recovery <= 100, 'Input VAT recovery percentage must be 0–100%.')
                    recovered = (vat * recovery / 100).quantize(Decimal('.01'), rounding=ROUND_HALF_UP)
                    buckets['purchases']['recoverableInputVat'] += recovered * sign
                    buckets['purchases']['nonrecoverableInputVat'] += (vat - recovered) * sign
            elif treatment == 'zero':
                buckets[side]['zeroNet'] += net * sign
            elif treatment == 'exempt':
                buckets[side]['exemptNet'] += net * sign
            elif treatment == 'out-of-scope':
                buckets[side]['outOfScopeNet'] += net * sign

    for record in state['salesInvoices']:
        if record['status'] in {'Posted', 'Part paid', 'Paid'}:
            include('sales', 'salesInvoices', record)
    for record in state['customerCredits']:
        if record.get('status') == 'Posted':
            include('sales', 'customerCredits', record, -1)
    for record in state['invoices']:
        if record['status'] in {'Posted', 'Part paid', 'Paid'}:
            include('purchases', 'invoices', record)
    for record in state['credits']:
        include('purchases', 'credits', record, -1)

    # General service/non-stock documents currently hold one aggregate tax
    # amount, so they remain visible as a review exception instead of being
    # silently assigned to a statutory box.
    for record in state['accountingDocuments']:
        if start <= record['date'] <= end:
            issues.append(dict(id=record['id'], collection='accountingDocuments', line=0,
                               issue='Classify this aggregate service/non-stock tax document before filing.'))
    input_vat = buckets['purchases']['standardVat']
    recoverable_input_vat = buckets['purchases']['recoverableInputVat']
    output_vat = buckets['sales']['standardVat']
    ledger = {'Input tax': Decimal(0), 'Output tax': Decimal(0)}
    for journal in state['journal']:
        if start <= journal['date'] <= end:
            for entry in journal['entries']:
                account = entry['account']
                if account in ledger:
                    movement = dec(entry.get('debit', 0)) - dec(entry.get('credit', 0))
                    ledger[account] += movement if account == 'Input tax' else -movement
    controls = []
    for account, register in [('Input tax', input_vat), ('Output tax', output_vat)]:
        difference = money(ledger[account] - register)
        controls.append(dict(account=account, ledger=money(ledger[account]), register=money(register),
                             difference=difference))
        if difference:
            issues.append(dict(id=account, collection='journal', line=0,
                               issue=f'Ledger less VAT register is AED {difference:.2f}. Review postings.'))
    return dict(
        status='Draft — review required', rule=RULE.copy(), start=start, end=end, currency='AED', trn=settings['taxId'],
        sales={key: money(value) for key, value in buckets['sales'].items()},
        purchases={key: money(value) for key, value in buckets['purchases'].items()},
        reconciliation=dict(outputVat=money(output_vat), inputVatRecorded=money(input_vat),
                            recoverableInputVat=money(recoverable_input_vat),
                            netVatBeforeEligibility=money(output_vat - input_vat),
                            netVatAfterRecordedRecovery=money(output_vat - recoverable_input_vat)),
        documents=documents, reviewIssues=issues, ledgerControls=controls,
        limitations=['Not an FTA filing payload or submitted return', 'Input VAT recoverability requires qualified review',
                     'Zero-rated, exempt, out-of-scope, imports, reverse-charge and service documents require explicit classification',
                     'TRN format is not FTA verification'],
    )
