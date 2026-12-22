from uuid import uuid4
from test_api import mutation
from lubriflow.domain import today

pytest_plugins = ['test_api']


def test_scheduled_order_edits_require_new_preview_even_within_limit(client):
    from langgraph.checkpoint.memory import InMemorySaver
    from lubriflow.automation import build_graph
    from lubriflow.db import Session
    from lubriflow.models import User
    from test_api import setup_order

    setup_order(client)
    assert mutation(client, "settings", dict(mode="automatic", autoApprove=True,
                                            limit=100, financeThreshold=200)).is_success
    with Session() as db:
        tenant = db.get(User, client.get("/api/auth/me").json()["id"]).tenant_id
    graph = build_graph(InMemorySaver())
    run = str(uuid4())
    config = {"configurable": {"thread_id": run}}
    result = graph.invoke(dict(tenant_id=tenant, run_id=run), config, interrupt_before=["apply_commands"])
    assert len(result["effect_hashes"]) == 2
    order = client.get("/api/workspace").json()["state"]["orders"][0]
    order["lines"][0]["qty"] = 9
    order["reason"] = "Updated quantity"
    assert mutation(client, "editOrder", order).is_success
    result = graph.invoke(None, config)
    assert result["completed"] == 0
    assert "results changed" in result["skipped"][0]
    assert client.get("/api/workspace").json()["state"]["orders"][0]["status"] == "Draft"


def test_scheduled_reorder_rechecks_shortage_after_assistant_confirmation(client):
    from langgraph.checkpoint.memory import InMemorySaver
    from lubriflow import automation
    from lubriflow.db import Session
    from lubriflow.models import User

    vendor = mutation(client, "supplier", {"name": "Trading supplier"}).json()["result"]["id"]
    assert mutation(client, "approveSupplier", dict(id=vendor, approved=True)).is_success
    assert mutation(client, "item", dict(name="Carton", unit="pcs", supplier=vendor,
                                         price=5, reorder=5, target=10)).is_success
    assert mutation(client, "settings", dict(mode="automatic", autoReorder=True)).is_success
    with Session() as db:
        tenant = db.get(User, client.get("/api/auth/me").json()["id"]).tenant_id
    # Pause after planning so a user can confirm the same shortage before execution.
    graph = automation.build_graph(InMemorySaver())
    run = str(uuid4())
    config = {"configurable": {"thread_id": run}}
    result = graph.invoke(dict(tenant_id=tenant, run_id=run), config, interrupt_before=["apply_commands"])
    assert len(result["commands"]) == 1
    plan = client.post("/api/assist/plans", json={"task": "replenish"}).json()
    assert client.post(f"/api/assist/plans/{plan['id']}/confirm", json={}).is_success
    result = graph.invoke(None, config)
    assert result["completed"] == 0 and "no longer eligible" in result["skipped"][0]
    state = client.get("/api/workspace").json()["state"]
    assert len(state["requisitions"]) == 1
    assert state["automationExceptions"]


def test_forecast_api_and_langgraph_use_same_approval_path(client):
    from langgraph.checkpoint.memory import InMemorySaver
    from lubriflow.automation import build_graph
    supplier = mutation(client, 'supplier', dict(name='Planning supplier')).json()['result']['id']
    assert mutation(client, 'approveSupplier', dict(id=supplier, approved=True)).status_code == 200
    item = mutation(client, 'item', dict(name='Planning item', supplier=supplier, unit='pcs', stock=100,
        price=1, target=100, reorder=5, packSize=12)).json()['result']['id']
    assert mutation(client, 'stockIssue', dict(item=item, qty=99, reason='Consumption', date=today())).status_code == 200
    assert mutation(client, 'settings', dict(mode='automatic', autoReorder=True, reorderMethod='forecast')).status_code == 200
    insights = client.get('/api/procurement-insights')
    assert insights.status_code == 200, insights.text
    assert insights.json()['forecastPurchaseRecommendations'][0]['suggestedQty'] == 108
    from lubriflow.db import Session
    from lubriflow.models import User
    with Session() as db:
        tenant = db.get(User, client.get('/api/auth/me').json()['id']).tenant_id
    graph = build_graph(InMemorySaver())
    run = str(uuid4())
    result = graph.invoke(dict(tenant_id=tenant, run_id=run), {'configurable': {'thread_id':run}})
    assert result['completed'] == 1 and not result['skipped']
    state = client.get('/api/workspace').json()['state']
    assert len(state['requisitions']) == 1 and state['requisitions'][0]['status'] == 'Pending'
    assert state['requisitions'][0]['planningEvidence']['suggestedQty'] == 108
    assert mutation(client, 'forecastRequisition', dict(item=item)).status_code == 400
    assert not state['orders']
