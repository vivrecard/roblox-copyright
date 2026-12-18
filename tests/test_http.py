import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from rbxcopycheck.net import http


@pytest.mark.parametrize("url", ["http://127.0.0.1/admin", "http://localhost:8080/", "ftp://example.com/a", "file:///etc/passwd"])
def test_safe_url_rejects_internal_and_non_http(url):
    with pytest.raises(ValueError):
        http.safe_url(url)


def test_html_to_text_extracts_title_description_body():
    raw = ('<html><head><title> Tower   Tycoon </title><meta property="og:description" content="Build &amp; earn">'
           "<style>p{color:red}</style></head><body><script>var x=1</script><p>Hello <b>world</b></p></body></html>")
    title, text = http.html_to_text(raw)
    assert title == "Tower Tycoon"
    assert text.startswith("Build & earn\n")
    assert "Hello world" in text and "var x" not in text and "color:red" not in text


def test_throttle_keeps_gap_between_requests(monkeypatch):
    monkeypatch.setattr(http, "MIN_GAP", 0.05)
    http.throttle()
    t0 = time.time()
    http.throttle()
    assert time.time() - t0 >= 0.04


def test_redirect_to_internal_address_is_blocked(monkeypatch):
    """처음 주소만 검사해서, 외부 주소가 내부망으로 리다이렉트하면 그대로 따라가던 버그"""
    hits = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            hits.append(self.path)
            if self.path == "/start":
                self.send_response(302)
                self.send_header("Location", "/internal")
                self.end_headers()
            else:
                self.send_response(200)
                self.send_header("Content-Length", "2")
                self.end_headers()
                self.wfile.write(b"ok")

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    def only_start_is_external(url):
        if "/internal" in url:
            raise ValueError("내부 주소는 열 수 없습니다")

    monkeypatch.setattr(http, "safe_url", only_start_is_external)
    monkeypatch.setattr(http, "MIN_GAP", 0)
    try:
        with pytest.raises(ValueError):
            http.fetch_page_text(f"http://127.0.0.1:{srv.server_address[1]}/start")
    finally:
        srv.shutdown()
    assert hits == ["/start"]


def test_redirect_hop_is_throttled(monkeypatch):
    """N7: 리다이렉트로 넘어가는 두 번째 요청은 요청 간격 제한을 거치지 않던 문제"""
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/start":
                self.send_response(302)
                self.send_header("Location", "/next")
                self.end_headers()
            else:
                self.send_response(200)
                self.send_header("Content-Length", "2")
                self.end_headers()
                self.wfile.write(b"ok")

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    calls = []
    monkeypatch.setattr(http, "safe_url", lambda url: None)
    monkeypatch.setattr(http, "throttle", lambda: calls.append(1))
    try:
        http.fetch_page_text(f"http://127.0.0.1:{srv.server_address[1]}/start")
    finally:
        srv.shutdown()
    assert len(calls) == 2, "처음 요청과 리다이렉트 요청 모두 throttle()을 거쳐야 한다"
