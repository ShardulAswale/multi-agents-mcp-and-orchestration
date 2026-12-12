from backend.tools.browser import browser_open


def test_browser_open_invokes_injected_opener():
    opened = []
    result = browser_open(
        "https://shop.example/product",
        frozenset({"shop.example"}),
        opener=lambda url: bool(opened.append(url)),
        resolver=lambda _host, _port: ["93.184.216.34"],
    )
    assert opened == ["https://shop.example/product"]
    assert result.success is False
    assert result.error_code == "browser_unavailable"


def test_browser_open_returns_success():
    result = browser_open(
        "https://shop.example/product",
        frozenset({"shop.example"}),
        opener=lambda _url: True,
        resolver=lambda _host, _port: ["93.184.216.34"],
    )
    assert result.success is True
    assert result.data["opened"] is True


def test_browser_open_rejects_unlisted_or_credentialed_urls():
    called = False

    def opener(_url: str) -> bool:
        nonlocal called
        called = True
        return True

    for url in ("https://private.example", "file:///etc/passwd", "https://user:pass@shop.example"):
        result = browser_open(
            url, frozenset({"shop.example"}), opener=opener,
            resolver=lambda _host, _port: ["93.184.216.34"],
        )
        assert result.success is False
    assert called is False


def test_browser_open_rejects_private_resolution():
    result = browser_open(
        "https://shop.example/product", frozenset({"shop.example"}),
        opener=lambda _url: True,
        resolver=lambda _host, _port: ["127.0.0.1"],
    )
    assert result.success is False
    assert result.error_code == "permission_denied"
