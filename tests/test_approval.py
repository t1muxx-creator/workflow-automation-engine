import uuid


async def _pending_item(client, auth, make_workflow, content) -> uuid.UUID:
    await make_workflow(require_approval=True)
    r = await client.post("/ingest/leads-test", json={"content": content}, headers=auth)
    assert r.json()["item"]["status"] == "pending_approval"
    return uuid.UUID(r.json()["item"]["id"])


async def test_approve_and_double_click(client, auth, app, make_workflow):
    item_id = await _pending_item(client, auth, make_workflow, "Нужна консультация")
    approval = app.state.approval

    assert await approval.decide(item_id, True) == "approved"
    assert await approval.decide(item_id, True) == "already_processed"
    assert await approval.decide(item_id, False) == "already_processed"

    detail = (await client.get(f"/items/{item_id}", headers=auth)).json()
    assert detail["item"]["status"] == "approved"


async def test_reject_and_unknown_item(client, auth, app, make_workflow):
    item_id = await _pending_item(client, auth, make_workflow, "Купите базу email")
    approval = app.state.approval

    assert await approval.decide(item_id, False) == "rejected"
    assert await approval.decide(uuid.uuid4(), True) == "not_found"

    detail = (await client.get(f"/items/{item_id}", headers=auth)).json()
    assert detail["item"]["status"] == "rejected"