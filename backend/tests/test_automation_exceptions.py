import pytest

from lubriflow.domain import RuleError, act, record_automation_exception
from test_domain import ADMIN


pytest_plugins = ['test_domain']


def test_automation_exception_has_owner_assignment_and_resolution(s):
    exception = record_automation_exception(s, 'match', 'Supplier bill no longer matches', 'RUN-1', 'finance-owner')
    assert exception['status'] == 'Open' and exception['assignedTo'] == 'finance-owner'
    assigned = act(s, 'assignAutomationException', dict(id=exception['id'], assignedTo='controller'), ADMIN)
    assert assigned['assignedTo'] == 'controller'
    resolved = act(s, 'resolveAutomationException', dict(id=exception['id'], resolution='Corrected supplier bill'), ADMIN)
    assert resolved['status'] == 'Resolved'
    with pytest.raises(RuleError, match='already resolved'):
        act(s, 'resolveAutomationException', dict(id=exception['id'], resolution='Again'), ADMIN)
