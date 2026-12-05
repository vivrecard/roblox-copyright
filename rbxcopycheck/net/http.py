"""공용 HTTP 유틸: 요청 속도 제한, JSON 조회, 안전한 주소 검사, 본문 추출."""
import html
import ipaddress
import json
import re
import socket
import threading
import time
import urllib.parse
import urllib.request

from ..config import APP_VERSION


WEB_UA = {"User-Agent": "Mozilla/5.0 (RbxCopyCheck/" + APP_VERSION + ")", "accept": "application/json"}


# ---- 요청 속도 제한 (서버 보호)
MIN_GAP = 0.6
_NET_LOCK = threading.Lock()
_LAST_NET = [0.0]


def throttle():
    with _NET_LOCK:
        wait = MIN_GAP - (time.time() - _LAST_NET[0])
        if wait > 0:
            time.sleep(wait)
        _LAST_NET[0] = time.time()


def get_json(url, timeout=15):
    throttle()
    req = urllib.request.Request(url, headers=WEB_UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def safe_url(url):
    """http(s)만 허용, 내부망(localhost, 사설 IP) 주소는 거부"""
    u = urllib.parse.urlparse(url)
    if u.scheme not in ("http", "https") or not u.hostname:
        raise ValueError("http(s) 링크만 지원합니다")
    for info in socket.getaddrinfo(u.hostname, None):
        ip = ipaddress.ip_address(info[4][0].split("%")[0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            raise ValueError("내부 주소는 열 수 없습니다")


def html_to_text(raw):
    title = re.search(r"<title[^>]*>(.*?)</title>", raw, re.S | re.I)
    title = html.unescape(re.sub(r"\s+", " ", title.group(1))).strip() if title else ""
    meta = re.search(r'<meta[^>]+(?:name|property)=["\'](?:og:)?description["\'][^>]*content=["\']([^"\']*)', raw, re.I)
    body = re.sub(r"<(script|style|noscript)[^>]*>.*?</\1>", " ", raw, flags=re.S | re.I)
    body = re.sub(r"<[^>]+>", " ", body)
    body = html.unescape(re.sub(r"\s+", " ", body)).strip()
    text = ((html.unescape(meta.group(1)) + "\n") if meta else "") + body
    return title, text[:3000]


def fetch_page_text(url):
    safe_url(url)
    throttle()
    req = urllib.request.Request(url, headers={**WEB_UA, "accept": "text/html,*/*"})
    with urllib.request.urlopen(req, timeout=15) as r:
        raw = r.read(400_000).decode("utf-8", errors="ignore")
    return html_to_text(raw)
