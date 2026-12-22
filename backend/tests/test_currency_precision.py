import pytest

from lubriflow.currency_precision import currency_exponent, decimal_amount, serialize_amount


@pytest.mark.parametrize(('currency', 'exponent'), [('AED', 2), ('JPY', 0), ('KWD', 3), ('usd', 2)])
def test_currency_exponent_supports_zero_two_and_three_decimal_transaction_currencies(currency, exponent):
    assert currency_exponent(currency) == exponent


@pytest.mark.parametrize(('currency', 'value'), [('JPY', '1.1'), ('AED', '1.234'), ('KWD', '1.2345')])
def test_currency_amount_rejects_precision_that_would_be_lost(currency, value):
    with pytest.raises(ValueError, match='decimal places'):
        decimal_amount(value, currency)


def test_currency_amount_preserves_configured_transaction_scale():
    assert serialize_amount('12', 'JPY') == '12'
    assert serialize_amount('12.340', 'KWD') == '12.340'
    assert str(decimal_amount('12.34', 'AED', positive=True)) == '12.34'
