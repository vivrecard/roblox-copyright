"""공용 HTTP 유틸: 요청 속도 제한, JSON 조회, 안전한 주소 검사, 본문 추출."""
import html
import http.client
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


def _check_ip(text):
    """인터넷에 공개된 주소가 아니면 거부한다 (localhost, 사설 IP, 통신사 공유 대역, 멀티캐스트 등)"""
    ip = ipaddress.ip_address(text.split("%")[0])
    ip = getattr(ip, "ipv4_mapped", None) or ip  # ::ffff:127.0.0.1 처럼 IPv6로 감싼 주소
    if not ip.is_global or ip.is_multicast:
        raise ValueError("내부 주소는 열 수 없습니다")


def safe_url(url):
    """http(s)만 허용, 내부망(localhost, 사설 IP) 주소는 거부"""
    u = urllib.parse.urlparse(url)
    if u.scheme not in ("http", "https") or not u.hostname:
        raise ValueError("http(s) 링크만 지원합니다")
    for info in socket.getaddrinfo(u.hostname, None):
        _check_ip(info[4][0])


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


def _connect_checked(address, timeout=None, source_address=None):
    """이름을 한 번만 조회해 검사한 IP로 바로 접속한다.
    검사와 접속이 이름을 따로 조회하면 그 사이에 답을 내부 IP로 바꿔(DNS 재바인딩) 차단을 피할 수 있다"""
    ips = [info[4][0] for info in socket.getaddrinfo(*address, type=socket.SOCK_STREAM)]
    for ip in ips:
        _check_ip(ip)
    error = OSError("주소를 찾을 수 없습니다")
    for ip in dict.fromkeys(ips):
        try:
            return socket.create_connection((ip, address[1]), timeout, source_address)
        except OSError as e:
            error = e
    raise error


class _CheckedHTTP(http.client.HTTPConnection):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._create_connection = _connect_checked


class _CheckedHTTPS(http.client.HTTPSConnection):
    """접속만 IP로 하고, 인증서는 원래 이름(self.host)으로 확인한다"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._create_connection = _connect_checked


def _uses_proxy(req):
    """프록시를 쓰면 접속 상대가 프록시(대개 내부 주소)이고 이름 조회도 프록시가 하므로 IP를 고정하지 않는다"""
    return bool(req.has_proxy() or req._tunnel_host)


class _CheckedHTTPHandler(urllib.request.HTTPHandler):
    def http_open(self, req):
        return super().http_open(req) if _uses_proxy(req) else self.do_open(_CheckedHTTP, req)


class _CheckedHTTPSHandler(urllib.request.HTTPSHandler):
    def https_open(self, req):
        return super().https_open(req) if _uses_proxy(req) else self.do_open(_CheckedHTTPS, req)


_OPENER = urllib.request.build_opener(_SafeRedirect, _CheckedHTTPHandler, _CheckedHTTPSHandler)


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
