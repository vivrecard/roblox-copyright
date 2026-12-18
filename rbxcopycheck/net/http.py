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


class _SafeRedirect(urllib.request.HTTPRedirectHandler):
    """리다이렉트로 넘어가는 주소도 매번 검사한다 (외부 주소가 내부망으로 넘기는 경우 차단)"""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        safe_url(newurl)
        throttle()  # 리다이렉트도 상대 서버에 보내는 새 요청이다
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_OPENER = urllib.request.build_opener(_SafeRedirect)


def open_safe(url, accept, timeout=15):
    """사용자가 준 임의의 주소는 반드시 이 함수로 연다"""
    safe_url(url)
    throttle()
    req = urllib.request.Request(url, headers={**WEB_UA, "accept": accept})
    return _OPENER.open(req, timeout=timeout)


def fetch_page_text(url):
    with open_safe(url, "text/html,*/*") as r:
        raw = r.read(400_000).decode("utf-8", errors="ignore")
    return html_to_text(raw)
