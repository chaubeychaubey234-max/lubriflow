"""Currency precision primitives for transaction-currency validation.

Base-ledger postings remain rounded to the company's base-currency policy.
This module is deliberately separate so transaction values can retain their
own permitted scale before foreign-exchange translation.
"""

import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


# ISO 4217 currencies with non-default minor-unit exponents used by the
# product.  All other three-letter currency codes use the standard 2-decimal
# transaction precision until a versioned ISO table replaces this bootstrap
# registry.  The registry is intentionally data, not a country assumption.
ZERO_DECIMAL = frozenset({
    'BIF', 'CLP', 'DJF', 'GNF', 'JPY', 'KMF', 'KRW', 'PYG', 'RWF', 'UGX',
    'VND', 'VUV', 'XAF', 'XOF', 'XPF',
})
THREE_DECIMAL = frozenset({'BHD', 'IQD', 'JOD', 'KWD', 'LYD', 'OMR', 'TND'})


def currency_exponent(currency):
    if not isinstance(currency, str) or not re.fullmatch(r'[A-Z]{3}', currency.upper()):
        raise ValueError('Currency must be a three-letter ISO 4217 code.')
    code = currency.upper()
    if code in ZERO_DECIMAL:
        return 0
    if code in THREE_DECIMAL:
        return 3
    return 2


def decimal_amount(value, currency, *, positive=False):
    """Validate a transaction amount without silently losing minor units."""
    try:
        result = Decimal(str(value))
    except (InvalidOperation, TypeError) as error:
        raise ValueError('Enter a valid monetary amount.') from error
    if not result.is_finite():
        raise ValueError('Enter a finite monetary amount.')
    exponent = currency_exponent(currency)
    quantum = Decimal(1).scaleb(-exponent)
    if result != result.quantize(quantum, rounding=ROUND_HALF_UP):
        raise ValueError(f'{currency.upper()} supports at most {exponent} decimal places.')
    if abs(result) > Decimal('10000000000') or (positive and result <= 0) or (not positive and result < 0):
        raise ValueError('Amount is outside the supported range.')
    return result


def serialize_amount(value, currency, *, positive=False):
    """Return a stable JSON-safe string preserving the currency's scale."""
    amount = decimal_amount(value, currency, positive=positive)
    return format(amount, f'.{currency_exponent(currency)}f')
