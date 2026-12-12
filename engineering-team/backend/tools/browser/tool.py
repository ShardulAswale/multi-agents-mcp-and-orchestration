"""Headless contract for explicitly opening an allowlisted browser URL."""
from __future__ import annotations

import webbrowser
import ipaddress
import socket
from collections.abc import Callable
from urllib.parse import urlsplit

from backend.tools import ToolResult

BrowserOpener = Callable[[str], bool]
HostResolver = Callable[[str, int], list[str]]


def _resolve_host(host: str, port: int) -> list[str]:
    return list({item[4][0] for item in socket.getaddrinfo(host, port)})


def browser_open(
    url: str,
    allowed_hosts: frozenset[str],
    *,
    opener: BrowserOpener = webbrowser.open_new_tab,
    resolver: HostResolver = _resolve_host,
) -> ToolResult:
    """Open a public allowlisted URL in the backend host's default browser."""
    parsed = urlsplit(url)
    host = (parsed.hostname or "").lower().rstrip(".")
    if parsed.scheme not in {"http", "https"} or not host or parsed.username or parsed.password:
        return ToolResult.fail("invalid_url", "a public HTTP(S) URL without credentials is required")
    if host not in allowed_hosts:
        return ToolResult.fail("permission_denied", f"host is not allowlisted: {host}")
    try:
        addresses = resolver(host, parsed.port or (443 if parsed.scheme == "https" else 80))
        if not addresses or any(not ipaddress.ip_address(address).is_global for address in addresses):
            return ToolResult.fail("permission_denied", "URL resolves to a non-public address")
    except (OSError, ValueError):
        return ToolResult.fail("dns_error", "host could not be resolved safely")
    try:
        opened = opener(url)
    except Exception as exc:
        return ToolResult.fail("browser_error", type(exc).__name__)
    if not opened:
        return ToolResult.fail("browser_unavailable", "the default browser did not accept the URL")
    return ToolResult.ok({"url": url, "host": host, "opened": True})
