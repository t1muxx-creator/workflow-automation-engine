import pytest

from app.core.url_guard import UnsafeURLError, check_url_syntax
from app.integrations.webhook import WebhookClient


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/hook",
        "http://localhost:9000/x",
        "http://10.0.0.5/x",
        "http://192.168.1.10/x",
        "http://169.254.169.254/latest/meta-data",
        "http://[::1]/x",
        "http://[::ffff:127.0.0.1]/x",
        "ftp://example.com/x",
        "file:///etc/passwd",
        "http://user:pass@example.com/x",
    ],
)
def test_blocked_urls(url):
    with pytest.raises(UnsafeURLError):
        check_url_syntax(url, allow_private=False)


def test_allowed_urls():
    check_url_syntax("https://crm.example.com/hook", allow_private=False)
    check_url_syntax("http://127.0.0.1:9000/hook", allow_private=True)


async def test_workflow_rejects_private_webhook(client, auth):
    payload = {
        "slug": "ssrf-test",
        "name": "t",
        "system_prompt": "p",
        "extraction_schema": {"a": "string"},
        "webhook_url": "http://127.0.0.1/hook",
    }
    r = await client.post("/workflows", json=payload, headers=auth)
    assert r.status_code == 422


async def test_webhook_client_blocks_private_target():
    client = WebhookClient(timeout=1, max_attempts=2, backoff_base=0.01, allow_private=False)
    attempts = await client.deliver("http://127.0.0.1:9/hook", {"a": 1})
    assert len(attempts) == 1
    assert attempts[0].success is False
    assert attempts[0].error.startswith("blocked")
    await client.aclose()