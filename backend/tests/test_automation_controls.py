import pytest

from lubriflow.domain import RuleError, act, automation_plan, automation_preview
from test_domain import ADMIN


pytest_plugins = ['test_domain']


def test_kill_switch_stops_execution_but_preserves_dry_run(s):
    s['settings'].update(mode='automatic', autoMatch=True, automationPaused=True)
    with pytest.raises(RuleError, match='kill switch'):
        automation_plan(s)
    preview = automation_preview(s)
    assert preview == {'executionAllowed': False, 'reason': 'Automation is paused by the emergency kill switch.', 'commands': []}


def test_dry_run_is_available_before_automatic_mode(s):
    s['settings']['autoReorder'] = True
    s['items'][0].update(stock=0, reorder=10, target=20)
    preview = automation_preview(s)
    assert preview['executionAllowed'] is False
    assert preview['reason'].startswith('Simulation only')
    assert preview['commands'][0]['action'] == 'requisition'


def test_automation_rule_is_versioned_and_validated(s):
    rule = act(s, 'master', dict(collection='automationRules', name='Low stock', trigger='reorder',
                                 execution='execute', requiresHuman=False, maxAmount=1000), ADMIN)
    assert rule['version'] == 1 and rule['execution'] == 'execute'
    updated = act(s, 'master', dict(id=rule['id'], collection='automationRules', name='Low stock', trigger='reorder',
                                    execution='suggest', requiresHuman=True, maxAmount=1000), ADMIN)
    assert updated['version'] == 2 and updated['execution'] == 'suggest'
    with pytest.raises(RuleError, match='supported automation trigger'):
        act(s, 'master', dict(collection='automationRules', name='Invalid', trigger='payment', execution='suggest'), ADMIN)


def test_company_language_is_limited_to_supported_locales(s):
    act(s, 'settings', {'language': 'ar'}, ADMIN)
    assert s['settings']['language'] == 'ar'
    with pytest.raises(RuleError, match='English or Arabic'):
        act(s, 'settings', {'language': 'fr'}, ADMIN)
