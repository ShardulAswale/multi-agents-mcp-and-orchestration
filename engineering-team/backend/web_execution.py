"""Validated product-page MCP execution and persisted event recording."""
from __future__ import annotations

import asyncio
import json
import sys
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from time import perf_counter
from urllib.parse import urlsplit
from uuid import uuid4

from mcp import Client, StdioServerParameters
from mcp.types import TextContent

from backend.models import Event, Run, RunStatus
from backend.store import EventStore

WEB_TOOL = "check_product_page"
DEFAULT_TIMEOUT_SECONDS = 15.0


class WebExecutionError(RuntimeError):
    pass


class WebPermissionError(WebExecutionError):
    pass


class WebToolError(WebExecutionError):
    pass


class WebTimeoutError(WebExecutionError):
    pass


@dataclass(frozen=True)
class ProductResult:
    final_url: str
    title: str
    product_name: str
    price: str | None
    currency: str | None
    availability: str | None
    expected_product: str
    product_found: bool


Invoker = Callable[[str, str, frozenset[str], float], Awaitable[ProductResult]]


def _validate_request(url: str, expected_product: str, allowed_hosts: frozenset[str]) -> None:
    parsed = urlsplit(url)
    host = (parsed.hostname or "").lower().rstrip(".")
    if parsed.scheme not in {"http", "https"} or not host or parsed.username or parsed.password:
        raise WebPermissionError("a public HTTP(S) URL without credentials is required")
    if host not in allowed_hosts:
        raise WebPermissionError(f"host is not allowlisted: {host}")
    if len(url) > 2000 or len(expected_product) > 200:
        raise WebPermissionError("product request exceeds its size limit")


def _parse_result(result) -> ProductResult:
    if result.is_error:
        detail = " ".join(item.text for item in result.content if isinstance(item, TextContent))
        raise WebToolError(detail or "web MCP tool failed")
    if len(result.content) != 1 or not isinstance(result.content[0], TextContent):
        raise WebToolError("web MCP returned an invalid response")
    try:
        value = json.loads(result.content[0].text)
        return ProductResult(
            final_url=str(value["final_url"]),
            title=str(value["title"]),
            product_name=str(value["product_name"]),
            price=str(value["price"]) if value["price"] is not None else None,
            currency=str(value["currency"]) if value["currency"] is not None else None,
            availability=str(value["availability"]) if value["availability"] is not None else None,
            expected_product=str(value["expected_product"]),
            product_found=value["product_found"] is True,
        )
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise WebToolError("web MCP returned malformed product data") from exc


async def _invoke_stdio(url: str, expected_product: str, allowed_hosts: frozenset[str], timeout_s: float) -> ProductResult:
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "backend.web_server", *[item for host in sorted(allowed_hosts) for item in ("--allowed-host", host)]],
    )
    async with Client(params, raise_exceptions=False, read_timeout_seconds=timeout_s) as client:
        response = await client.list_tools(cache_mode="reload")
        tool = next((item for item in response.tools if item.name == WEB_TOOL), None)
        if tool is None:
            raise WebToolError("server did not advertise the product-check tool")
        if tool.annotations is None or tool.annotations.read_only_hint is not True:
            raise WebPermissionError("server tool is not marked read-only")
        result = await client.call_tool(
            WEB_TOOL,
            arguments={"url": url, "expected_product": expected_product},
            read_timeout_seconds=timeout_s,
        )
    return _parse_result(result)


async def check_product(
    url: str,
    expected_product: str,
    allowed_hosts: frozenset[str],
    *,
    timeout_s: float = DEFAULT_TIMEOUT_SECONDS,
    invoker: Invoker | None = None,
) -> ProductResult:
    _validate_request(url, expected_product, allowed_hosts)
    try:
        async with asyncio.timeout(timeout_s):
            return await (invoker or _invoke_stdio)(url, expected_product, allowed_hosts, timeout_s)
    except TimeoutError as exc:
        raise WebTimeoutError("web MCP operation timed out") from exc
    except WebExecutionError:
        raise
    except Exception as exc:
        raise WebToolError(f"web MCP operation failed: {type(exc).__name__}") from exc


def _result_summary(result: ProductResult) -> str:
    parts = [
        f"found={str(result.product_found).lower()}",
        f"product={result.product_name[:120] or 'unknown'}",
        f"price={(result.price or 'unknown')} {(result.currency or '').strip()}".strip(),
        f"availability={result.availability or 'unknown'}",
    ]
    return "; ".join(parts)[:500]


async def create_product_check(
    store: EventStore,
    url: str,
    expected_product: str,
    allowed_hosts: frozenset[str],
    *,
    invoker: Invoker | None = None,
) -> Run:
    host = (urlsplit(url).hostname or "unknown").lower()
    task = f"Check product on {host}"
    run = store.create_run(Run(task=task, origin="actual"))
    store.set_status(run.id, RunStatus.RUNNING)
    span_id = str(uuid4())
    started_at = datetime.now(timezone.utc)
    started_clock = perf_counter()
    common = dict(
        run_id=run.id,
        span_id=span_id,
        parent_span_id=f"run:{run.id}",
        source="Product Agent",
        target="Web MCP",
        operation=WEB_TOOL,
        purpose=f"Check whether {expected_product or 'a product'} appears on the allowlisted page",
        input_summary=f"host={host}; product={expected_product[:120] or 'unspecified'}",
        origin="actual",
    )
    store.append(Event(sequence=1, type="tool.called", timestamp=started_at, started_at=started_at, status="started", **common))
    try:
        result = await check_product(url, expected_product, allowed_hosts, invoker=invoker)
    except Exception as exc:
        ended_at = datetime.now(timezone.utc)
        store.append(Event(
            sequence=2, type="tool.failed", timestamp=ended_at, started_at=started_at, ended_at=ended_at,
            status="failed", duration_ms=max(0, round((perf_counter() - started_clock) * 1000)),
            output_summary=f"{type(exc).__name__}: {str(exc)[:220]}", **common,
        ))
        store.set_status(run.id, RunStatus.FAILED)
    else:
        ended_at = datetime.now(timezone.utc)
        store.append(Event(
            sequence=2, type="tool.completed", timestamp=ended_at, started_at=started_at, ended_at=ended_at,
            status="success", duration_ms=max(0, round((perf_counter() - started_clock) * 1000)),
            output_summary=_result_summary(result), **common,
        ))
        store.set_status(run.id, RunStatus.COMPLETED)
    return store.get_run(run.id)
