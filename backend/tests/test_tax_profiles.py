import pytest

from lubriflow.domain import RuleError, act, empty, lines


ADMIN = {'id': 'admin', 'role': 'admin'}


def seeded_state():
    state = empty('Tax profile test')
    supplier = act(state, 'supplier', {'name': 'Supplier'}, ADMIN)
    item = act(state, 'item', {'name': 'Item', 'unit': 'pcs', 'supplier': supplier['id'], 'target': 2, 'reorder': 0}, ADMIN)
    return state, item


def test_tax_profile_applies_controlled_rate_and_treatment_to_document_line():
    state, item = seeded_state()
    profile = act(state, 'master', dict(collection='taxProfiles', name='UAE standard', rate=5,
                                        treatment='standard', effectiveFrom='2026-01-01', jurisdiction='AE'), ADMIN)
    line = lines(state, [dict(item=item['id'], qty=1, price=100, taxProfile=profile['id'], taxRate=0, taxTreatment='exempt')])[0]
    assert (line['taxProfile'], line['taxRate'], line['taxTreatment']) == (profile['id'], 5.0, 'standard')


def test_future_tax_profile_cannot_be_selected_before_its_effective_date():
    state, item = seeded_state()
    profile = act(state, 'master', dict(collection='taxProfiles', name='Future rate', rate=5,
                                        treatment='standard', effectiveFrom='2099-01-01'), ADMIN)
    with pytest.raises(RuleError, match='not effective'):
        lines(state, [dict(item=item['id'], qty=1, price=100, taxProfile=profile['id'])])


def test_tax_profile_is_checked_against_the_document_date_not_todays_date():
    state, item = seeded_state()
    profile = act(state, 'master', dict(collection='taxProfiles', name='Current rate', rate=5,
                                        treatment='standard', effectiveFrom='2026-01-01'), ADMIN)
    with pytest.raises(RuleError, match='document date'):
        lines(state, [dict(item=item['id'], qty=1, price=100, taxProfile=profile['id'])], '2025-12-31')


@pytest.mark.parametrize('data', [
    dict(rate=0, treatment='standard'), dict(rate=5, treatment='zero'),
    dict(rate=5, treatment='exempt'), dict(rate=0, treatment='unknown'),
    dict(rate=0, treatment='zero', effectiveFrom='2026-02-01', effectiveTo='2026-01-01'),
])
def test_tax_profile_rejects_inconsistent_treatment_or_dates(data):
    state, _ = seeded_state()
    with pytest.raises(RuleError):
        act(state, 'master', dict(collection='taxProfiles', name='Invalid', **data), ADMIN)
