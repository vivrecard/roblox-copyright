import time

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
