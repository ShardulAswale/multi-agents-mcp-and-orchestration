"""Restricted read-only product-page MCP server."""
import argparse
import ipaddress
import json
import socket
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

import httpx
from mcp.server import MCPServer
from mcp.types import ToolAnnotations

MAX_RESPONSE_BYTES = 1024 * 1024
MAX_REDIRECTS = 3


def _validate_url(url: str, allowed_hosts: frozenset[str]) -> str:
    parsed = urlsplit(url)
    host = (parsed.hostname or "").lower().rstrip(".")
    if parsed.scheme not in {"http", "https"} or not host or parsed.username or parsed.password:
        raise ValueError("a public HTTP(S) URL without credentials is required")
    if host not in allowed_hosts:
        raise ValueError(f"host is not allowlisted: {host}")
    for info in socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80)):
        address = ipaddress.ip_address(info[4][0])
        if not address.is_global:
            raise ValueError("URL resolves to a non-public address")
    return url


class ProductParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.title = ""
        self.meta: dict[str, str] = {}
        self.json_ld: list[str] = []
        self.text: list[str] = []
        self.heading = ""
        self.visible_price = ""
        self.visible_availability = ""
        self._capture_title = False
        self._capture_json = False
        self._capture_field: str | None = None

    def handle_starttag(self, tag: str, attrs) -> None:
        values = dict(attrs)
        if tag == "title":
            self._capture_title = True
        elif tag == "h1":
            self._capture_field = "heading"
        elif tag == "meta":
            key = (values.get("property") or values.get("name") or "").lower()
            if key and values.get("content"):
                self.meta[key] = values["content"].strip()
        elif tag == "script" and "ld+json" in values.get("type", "").lower():
            self._capture_json = True
        else:
            classes = set(values.get("class", "").lower().split())
            if "price_color" in classes:
                self._capture_field = "visible_price"
            elif "availability" in classes:
                self._capture_field = "visible_availability"

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._capture_title = False
        elif tag == "script":
            self._capture_json = False
        if tag in {"h1", "p", "div", "span"}:
            self._capture_field = None

    def handle_data(self, data: str) -> None:
        value = " ".join(data.split())
        if not value:
            return
        if self._capture_title:
            self.title += value
        if self._capture_json:
            self.json_ld.append(data)
        if self._capture_field:
            current = getattr(self, self._capture_field)
            setattr(self, self._capture_field, f"{current} {value}".strip())
        self.text.append(value)


def _product_objects(value):
    if isinstance(value, dict):
        if str(value.get("@type", "")).lower() == "product":
            yield value
        for child in value.values():
            yield from _product_objects(child)
    elif isinstance(value, list):
        for child in value:
            yield from _product_objects(child)


def _extract_product(html: str, expected_product: str) -> dict[str, object]:
    parser = ProductParser()
    parser.feed(html)
    product: dict = {}
    for block in parser.json_ld:
        try:
            product = next(_product_objects(json.loads(block)), {})
        except (json.JSONDecodeError, StopIteration):
            continue
        if product:
            break
    offers = product.get("offers", {}) if isinstance(product.get("offers", {}), dict) else {}
    name = str(product.get("name") or parser.meta.get("og:title") or parser.heading or parser.title).strip()
    price = offers.get("price") or parser.meta.get("product:price:amount")
    currency = offers.get("priceCurrency") or parser.meta.get("product:price:currency")
    availability = offers.get("availability") or parser.meta.get("product:availability")
    if price is None and parser.visible_price:
        price_text = parser.visible_price.strip()
        symbols = {"£": "GBP", "$": "USD", "€": "EUR"}
        currency = symbols.get(price_text[:1], currency)
        price = price_text[1:].strip() if price_text[:1] in symbols else price_text
    if availability is None and parser.visible_availability:
        availability = parser.visible_availability.strip()
    page_text = " ".join(parser.text).casefold()
    return {
        "title": parser.title[:300],
        "product_name": name[:300],
        "price": str(price)[:80] if price is not None else None,
        "currency": str(currency)[:20] if currency is not None else None,
        "availability": str(availability).rsplit("/", 1)[-1][:80] if availability else None,
        "expected_product": expected_product[:200],
        "product_found": expected_product.casefold() in page_text if expected_product else bool(name),
    }


def build_server(allowed_hosts: frozenset[str]) -> MCPServer:
    server = MCPServer("agentforge-web", version="1.0.0")

    @server.tool(
        name="check_product_page",
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
        structured_output=False,
    )
    def check_product_page(url: str, expected_product: str = "") -> str:
        """Retrieve an allowlisted public product page and extract basic facts."""
        current = _validate_url(url, allowed_hosts)
        with httpx.Client(timeout=10, follow_redirects=False, headers={"User-Agent": "AgentForge/0.1"}) as client:
            for _ in range(MAX_REDIRECTS + 1):
                response = client.get(current)
                if response.is_redirect:
                    location = response.headers.get("location")
                    if not location:
                        raise ValueError("redirect did not include a location")
                    current = _validate_url(urljoin(current, location), allowed_hosts)
                    continue
                response.raise_for_status()
                content_type = response.headers.get("content-type", "").lower()
                if "text/html" not in content_type:
                    raise ValueError("URL did not return an HTML page")
                if len(response.content) > MAX_RESPONSE_BYTES:
                    raise ValueError("page exceeds the response limit")
                result = _extract_product(response.text, expected_product)
                result["final_url"] = current
                return json.dumps(result, ensure_ascii=True)
        raise ValueError("too many redirects")

    return server


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--allowed-host", action="append", required=True)
    args = parser.parse_args()
    hosts = frozenset(host.lower().rstrip(".") for host in args.allowed_host)
    build_server(hosts).run(transport="stdio")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
