import pytest

from lubriflow.domain import RuleError, act
from test_domain import ADMIN


pytest_plugins = ['test_domain']


def test_alternate_uom_is_converted_to_base_quantity(s):
    item = s['items'][0]
    act(s, 'editItem', {**item, 'uomConversions': [{'unit': 'case', 'factor': 12}]}, ADMIN)
    req = act(s, 'requisition', dict(lines=[{'item': item['id'], 'qty': 2, 'unit': 'case'}]), ADMIN)
    line = req['lines'][0]
    assert (line['qty'], line['entryQty'], line['entryUnit'], line['conversionFactor']) == (24.0, 2.0, 'case', 12.0)
    with pytest.raises(RuleError, match='not configured'):
        act(s, 'requisition', dict(lines=[{'item': item['id'], 'qty': 1, 'unit': 'pallet'}]), ADMIN)
