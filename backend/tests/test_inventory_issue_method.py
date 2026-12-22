from lubriflow.domain import act
from lubriflow.inventory import move
from test_domain import ADMIN


pytest_plugins = ['test_domain']


def test_fifo_issues_the_oldest_recorded_position_first(s):
    act(s, 'settings', {'inventoryIssueMethod': 'fifo'}, ADMIN)
    item = s['items'][0]
    item.update(stock=0, stockByWarehouse={'WH-MAIN': 0})
    first = move(s, ADMIN, item['id'], 2, 'OPEN-1', 'Opening stock', lot='A', unit_cost=3, entry_date='2026-01-01')
    second = move(s, ADMIN, item['id'], 2, 'OPEN-2', 'Opening stock', lot='B', unit_cost=7, entry_date='2026-01-02')
    issued = move(s, ADMIN, item['id'], -2, 'ISSUE-1', 'Stock issue', entry_date='2026-01-02')
    assert issued['allocations'][0]['position'] == first['allocations'][0]['position']
    assert issued['value'] == 6
    assert second['allocations'][0]['position'] != issued['allocations'][0]['position']


def test_fefo_is_an_explicit_setting(s):
    act(s, 'settings', {'inventoryIssueMethod': 'fefo'}, ADMIN)
    assert s['settings']['inventoryIssueMethod'] == 'fefo'
