PAYLOAD = {
    "slug": "leads-test",
    "name": "Тестовые заявки",
    "system_prompt": "Извлеки данные из заявки.",
    "extraction_schema": {"name": "string", "contact": "string"},
}


async def test_requires_api_key(client):
    r = await client.get("/workflows")
    assert r.status_code == 401


async def test_create_and_duplicate(client, auth):
    r = await client.post("/workflows", json=PAYLOAD, headers=auth)
    assert r.status_code == 201
    body = r.json()
    assert body["slug"] == "leads-test"
    assert "webhook_secret" not in body

    dup = await client.post("/workflows", json=PAYLOAD, headers=auth)
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "conflict"


async def test_get_not_found(client, auth):
    r = await client.get("/workflows/nope", headers=auth)
    assert r.status_code == 404