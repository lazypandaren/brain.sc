"""CSRF guard on the localhost UI API: cross-site pages must not be able to write."""

from __future__ import annotations

import http.client
import json
import threading
from http.server import ThreadingHTTPServer

import pytest

from brain.ui_server import BrainHandler
from brain.vault import init_vault


@pytest.fixture
def server(tmp_path, monkeypatch):
    root = init_vault(tmp_path / "vault")
    # BrainHandler.root is only annotated until run_ui() sets it.
    monkeypatch.setattr(BrainHandler, "root", root, raising=False)
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), BrainHandler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield root, httpd.server_address[1]
    finally:
        httpd.shutdown()
        httpd.server_close()


def _post(port: int, path: str, body: dict, headers: dict[str, str]) -> int:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        conn.request("POST", path, body=json.dumps(body).encode("utf-8"), headers=headers)
        resp = conn.getresponse()
        resp.read()
        return resp.status
    finally:
        conn.close()


def _memory_text(root) -> str:
    p = root / "core" / "memory.md"
    return p.read_text(encoding="utf-8") if p.is_file() else ""


def test_cross_site_simple_post_is_rejected_and_writes_nothing(server):
    """The browser CSRF shape: text/plain body (no preflight) from a foreign Origin."""
    root, port = server
    before = _memory_text(root)
    status = _post(
        port,
        "/api/remember",
        {"note": "planted by a web page"},
        {"Content-Type": "text/plain;charset=UTF-8", "Origin": "https://evil.example"},
    )
    assert status == 403
    assert _memory_text(root) == before


def test_non_json_content_type_is_rejected_without_origin(server):
    root, port = server
    before = _memory_text(root)
    status = _post(port, "/api/remember", {"note": "x"}, {"Content-Type": "text/plain"})
    assert status == 415
    assert _memory_text(root) == before


@pytest.mark.parametrize(
    "origin",
    [
        "https://evil.example",
        "null",
        "https://127.0.0.1",
        "http://127.0.0.1.evil.example",
    ],
)
def test_foreign_origin_with_json_is_rejected(server, origin):
    root, port = server
    before = _memory_text(root)
    status = _post(
        port,
        "/api/remember",
        {"note": "x"},
        {"Content-Type": "application/json", "Origin": origin},
    )
    assert status == 403
    assert _memory_text(root) == before


def test_other_local_port_origin_is_rejected(server):
    root, port = server
    other = port + 1 if port < 65535 else port - 1
    status = _post(
        port,
        "/api/remember",
        {"note": "x"},
        {"Content-Type": "application/json", "Origin": f"http://127.0.0.1:{other}"},
    )
    assert status == 403


@pytest.mark.parametrize("host", ["127.0.0.1", "localhost"])
def test_own_ui_origin_can_write(server, host):
    root, port = server
    status = _post(
        port,
        "/api/remember",
        {"note": "saved from the UI"},
        {"Content-Type": "application/json; charset=utf-8", "Origin": f"http://{host}:{port}"},
    )
    assert status == 200
    assert "saved from the UI" in _memory_text(root)


def test_non_browser_json_client_without_origin_can_write(server):
    """CLI / desktop show handoff send JSON and no Origin."""
    root, port = server
    status = _post(port, "/api/remember", {"note": "from the cli"}, {"Content-Type": "application/json"})
    assert status == 200
    assert "from the cli" in _memory_text(root)
