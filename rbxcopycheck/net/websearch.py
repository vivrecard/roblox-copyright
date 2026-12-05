"""웹 검색: Google Programmable Search(키 필요) 또는 DuckDuckGo(키 불필요)."""
import html
import re
import urllib.error
import urllib.parse
import urllib.request

from .http import WEB_UA, get_json, throttle


def google_search(cfg, q, limit=10):
    """Google Programmable Search API (무료 하루 100회). 키/검색엔진 ID는 'Google 검색 설정'에서 입력"""
    key, cx = cfg.get("google_key"), cfg.get("google_cx")
    if not (key and cx):
        raise PermissionError("Google 검색 설정이 없습니다")
    try:
        data = get_json("https://www.googleapis.com/customsearch/v1?" + urllib.parse.urlencode(
            {"key": key, "cx": cx, "q": q, "num": min(limit, 10)}))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Google 검색 실패: HTTP {e.code} (키/검색엔진 ID, 하루 100회 한도를 확인하세요)")
    return [{"kind": "web", "source": "google", "name": it.get("title", ""),
             "description": it.get("snippet", ""), "url": it.get("link", "")}
            for it in data.get("items", [])]


def parse_ddg(raw):
    out = []
    anchors = list(re.finditer(r'<a\b[^>]*class="[^"]*result__a[^"]*"[^>]*>(.*?)</a>', raw, re.S))
    for i, m in enumerate(anchors):
        tag = m.group(0)
        hm = re.search(r'href="([^"]+)"', tag)
        if not hm:
            continue
        href = html.unescape(hm.group(1))
        if href.startswith("//"):
            href = "https:" + href
        real = urllib.parse.parse_qs(urllib.parse.urlparse(href).query).get("uddg")
        if real:
            href = real[0]
        if not href.startswith("http") or "duckduckgo.com/y.js" in href:
            continue
        end = anchors[i + 1].start() if i + 1 < len(anchors) else len(raw)
        sn = re.search(r'class="result__snippet"[^>]*>(.*?)</a>', raw[m.end():end], re.S)
        clean = lambda t: html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t))).strip()
        out.append({"kind": "web", "source": "search", "name": clean(m.group(1)),
                    "description": clean(sn.group(1)) if sn else "", "url": href})
    return out


def web_search(q, limit=10):
    """키 없이 쓰는 앱 내 웹 검색 (DuckDuckGo). Google 키를 설정하면 Google이 우선 사용됩니다"""
    throttle()
    data = urllib.parse.urlencode({"q": q}).encode()
    req = urllib.request.Request("https://html.duckduckgo.com/html/", data=data, method="POST",
                                 headers={**WEB_UA, "accept": "text/html",
                                          "content-type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req, timeout=15) as r:
        raw = r.read(600_000).decode("utf-8", errors="ignore")
    res = parse_ddg(raw)
    if not res and re.search(r"anomaly|captcha|too many", raw, re.I):
        raise RuntimeError("검색 서비스가 잠시 요청을 막았습니다. 잠시 후 다시 시도하거나 '링크로 추가'를 쓰세요")
    return res[:limit]
