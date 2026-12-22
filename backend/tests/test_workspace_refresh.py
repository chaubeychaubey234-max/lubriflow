from sqlalchemy import event
from lubriflow.db import engine
from test_api import client, mutation  # noqa: F401


def test_warm_reads_refresh_without_rewriting_stock(client):  # noqa: F811
    supplier = mutation(client, "supplier", dict(name="Fresh vendor")).json()["result"]["id"]
    item = mutation(client, "item", dict(name="Case", unit="EA", supplier=supplier,
                                         price=1, reorder=0, target=5)).json()["result"]
    assert item["positionsInitialized"]
    initial = client.get("/api/workspace").json()
    assert client.get("/api/workspace").json() == initial
    writes = []

    def capture(conn, cursor, statement, params, context, many):
        if statement.lower().startswith(("update business_items", "delete from document_lines")):
            writes.append(statement)

    event.listen(engine, "before_cursor_execute", capture)
    try:
        result = mutation(client, "supplier", dict(name="Another vendor"))
        assert result.is_success
        current = client.get("/api/workspace").json()
        assert current["revision"] == initial["revision"] + 1
        assert current["state"]["suppliers"] == result.json()["state"]["suppliers"]
        assert current["state"]["items"] == initial["state"]["items"]
        assert not writes
    finally:
        event.remove(engine, "before_cursor_execute", capture)
    client.cookies.clear()
    assert client.get("/api/workspace").status_code == 401
