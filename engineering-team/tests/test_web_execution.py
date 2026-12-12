import asyncio

import pytest
from fastapi.testclient import TestClient

import backend.main as server
from backend.store import EventStore
from backend.web_execution import (
    ProductResult,
    WebPermissionError,
    WebTimeoutError,
    WebToolError,
    check_product,
    create_product_check,
)
from backend.web_server import _extract_product


ALLOWED = frozenset({"shop.example"})


@pytest.fixture
def store(tmp_path):
    return EventStore(str(tmp_path / "events.sqlite3"))


def result(found: bool = True) -> ProductResult:
    return ProductResult(
        final_url="https://shop.example/item",
        title="Example product",
        product_name="Example product",
        price="12.50",
        currency="GBP",
        availability="InStock",
        expected_product="Example product",
        product_found=found,
    )


def test_extracts_structured_product_data():
    html = """<html><head><title>Fallback title</title>
    <script type="application/ld+json">{"@type":"Product","name":"Desk Lamp",
    "offers":{"price":"19.99","priceCurrency":"GBP","availability":"https://schema.org/InStock"}}</script>
    </head><body>Desk Lamp</body></html>"""
    value = _extract_product(html, "Desk Lamp")
    assert value["product_name"] == "Desk Lamp"
    assert value["price"] == "19.99"
    assert value["availability"] == "InStock"
    assert value["product_found"] is True


def test_extracts_visible_product_fallbacks():
    html = """<html><head><title>Shop</title></head><body><h1>Desk Lamp</h1>
    <p class="price_color">£19.99</p><p class="instock availability">In stock</p></body></html>"""
    value = _extract_product(html, "Desk Lamp")
    assert value["product_name"] == "Desk Lamp"
    assert value["price"] == "19.99"
    assert value["currency"] == "GBP"
    assert value["availability"] == "In stock"


@pytest.mark.parametrize("url", [
    "http://127.0.0.1/item",
    "file:///etc/passwd",
    "https://user:password@shop.example/item",
    "https://unlisted.example/item",
])
def test_rejects_unsafe_or_unlisted_urls(url):
    async def must_not_run(*_args):
        raise AssertionError("unsafe URL reached MCP transport")

    with pytest.raises(WebPermissionError):
        asyncio.run(check_product(url, "Example", ALLOWED, invoker=must_not_run))


def test_timeout_is_classified():
    async def stalled(*_args):
        await asyncio.sleep(0.1)
        return result()

    with pytest.raises(WebTimeoutError):
        asyncio.run(check_product(
            "https://shop.example/item", "Example", ALLOWED,
            timeout_s=0.01, invoker=stalled,
        ))


def test_successful_check_persists_redacted_events(store):
    async def success(*_args):
        return result()

    run = asyncio.run(create_product_check(
        store, "https://shop.example/item?session=secret", "Example product", ALLOWED,
        invoker=success,
    ))
    events = store.events(run.id)
    assert run.status.value == "completed"
    assert [event.type for event in events] == ["tool.called", "tool.completed"]
    assert all(event.origin == "actual" for event in events)
    assert "session=secret" not in events[0].input_summary
    assert "price=12.50 GBP" in events[1].output_summary


def test_failed_check_is_persisted(store):
    async def failed(*_args):
        raise WebToolError("remote page unavailable")

    run = asyncio.run(create_product_check(
        store, "https://shop.example/item", "Example", ALLOWED, invoker=failed,
    ))
    events = store.events(run.id)
    assert run.status.value == "failed"
    assert events[-1].status == "failed"
    assert "remote page unavailable" in events[-1].output_summary


def test_product_api_and_replay_do_not_repeat_execution(monkeypatch, store):
    calls = 0

    async def success(*_args):
        nonlocal calls
        calls += 1
        return result()

    async def create(target_store, url, product, allowed_hosts):
        return await create_product_check(
            target_store, url, product, allowed_hosts, invoker=success,
        )

    monkeypatch.setattr(server, "store", store)
    monkeypatch.setattr(server, "WEB_ALLOWED_HOSTS", ALLOWED)
    monkeypatch.setattr(server, "create_product_check", create)
    client = TestClient(server.app)
    response = client.post("/api/v1/runs/product-check", json={
        "url": "https://shop.example/item", "product": "Example product",
    })
    assert response.status_code == 201
    run_id = response.json()["id"]
    assert client.get(f"/api/v1/runs/{run_id}/events").status_code == 200
    assert client.get(f"/api/v1/runs/{run_id}/events").status_code == 200
    assert calls == 1
