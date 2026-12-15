import json

from app.integrations.webhook import sign


async def _ingest(client, auth, content):
    return await client.post("/ingest/leads-test", json={"content": content}, headers=auth)


async def test_delivery_success_signed(client, auth, make_workflow, webhook_requests):
    await make_workflow(webhook_url="https://crm.test/hook", webhook_secret="s3cret")
    r = await _ingest(client, auth, "Заявка от Ивана")
    assert r.status_code == 201
    item_id = r.json()["item"]["id"]

    assert len(webhook_requests) == 1
    req = webhook_requests[0]
    assert req.headers["Idempotency-Key"] == item_id
    ts = req.headers["X-Webhook-Timestamp"]
    assert req.headers["X-Webhook-Signature"] == sign("s3cret", ts, req.content)
    body = json.loads(req.content)
    assert body["workflow"] == "leads-test"
    assert set(body["data"]) == {"name", "contact"}

    detail = (await client.get(f"/items/{item_id}", headers=auth)).json()
    assert detail["item"]["status"] == "delivered"
    assert len(detail["deliveries"]) == 1
    assert detail["deliveries"][0]["status"] == "success"


async def test_delivery_failure_then_manual_retry(client, auth, make_workflow, webhook_status):
    webhook_status["code"] = 503
    await make_workflow(webhook_url="https://crm.test/hook")
    r = await _ingest(client, auth, "Заявка от Анны")
    item_id = r.json()["item"]["id"]

    detail = (await client.get(f"/items/{item_id}", headers=auth)).json()
    assert detail["item"]["status"] == "failed"
    assert len(detail["deliveries"]) == 2  # в тестах WEBHOOK max_attempts=2

    webhook_status["code"] = 200
    retry = await client.post(f"/items/{item_id}/retry", headers=auth)
    assert retry.status_code == 202

    detail = (await client.get(f"/items/{item_id}", headers=auth)).json()
    assert detail["item"]["status"] == "delivered"
    assert len(detail["deliveries"]) == 3  # история попыток не затирается