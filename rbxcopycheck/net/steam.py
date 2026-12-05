"""Steam 상점 공개 정보: 검색과 상세 정보."""
import html
import re
import urllib.parse

from .http import get_json


STEAM_URL_RE = re.compile(r"store\.steampowered\.com/app/(\d+)")


def _strip_tags(s):
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s or ""))).strip()


def steam_search(q, limit=10):
    data = get_json("https://store.steampowered.com/api/storesearch/?" +
                     urllib.parse.urlencode({"term": q, "l": "koreana", "cc": "kr"}))
    out = []
    for it in data.get("items", [])[:limit]:
        if it.get("id") and it.get("name"):
            out.append({"kind": "web", "source": "steam", "name": it["name"], "description": "",
                        "url": f"https://store.steampowered.com/app/{it['id']}", "appId": it["id"],
                        "creator": "", "genre": ""})
    return out


def steam_details(appid):
    data = get_json("https://store.steampowered.com/api/appdetails?" +
                     urllib.parse.urlencode({"appids": appid, "l": "koreana", "cc": "kr"}))
    ent = data.get(str(appid)) or {}
    if not ent.get("success") or "data" not in ent:
        raise ValueError("Steam 게임 정보를 찾지 못했습니다")
    d = ent["data"]
    desc = _strip_tags((d.get("short_description") or "") + " " + (d.get("about_the_game") or ""))
    return {"kind": "web", "source": "steam", "name": d.get("name") or "", "description": desc[:1500],
            "url": f"https://store.steampowered.com/app/{appid}", "appId": appid,
            "creator": ", ".join(d.get("developers") or []),
            "publishers": d.get("publishers") or [],
            "genre": ", ".join(g.get("description", "") for g in (d.get("genres") or [])),
            "image": d.get("header_image") or ""}
