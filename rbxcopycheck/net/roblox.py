"""Roblox 공개 API: 게임 검색, 상세 정보, 아이콘 주소."""
import re
import urllib.error
import urllib.parse
import uuid

from .http import get_json


ROBLOX_URL_RE = re.compile(r"roblox\.com/(?:[A-Za-z]{2}(?:-[A-Za-z]{2})?/)?games/(\d+)")


def _norm_game(d):
    cr = d.get("creator")
    creator = cr.get("name") if isinstance(cr, dict) else (d.get("creatorName") or "")
    place = d.get("rootPlaceId")
    return {"kind": "web", "source": "roblox", "name": d.get("name") or "",
            "description": (d.get("description") or "")[:1500],
            "universeId": d.get("id") or d.get("universeId"),
            "url": f"https://www.roblox.com/games/{place}" if place else "",
            "creator": creator or "", "genre": d.get("genre") or "",
            "visits": d.get("visits"), "playing": d.get("playing") or d.get("playerCount")}


def roblox_details(ids):
    data = get_json("https://games.roblox.com/v1/games?universeIds=" + ",".join(map(str, ids)))
    return {d["id"]: _norm_game(d) for d in data.get("data", []) if "id" in d}


def roblox_search(q, limit=10):
    """Roblox 공개 검색으로 게임을 찾는다 (이름, 설명, 제작자 등 공개 정보)"""
    url = ("https://apis.roblox.com/search-api/omni-search?searchQuery=" + urllib.parse.quote(q)
           + "&pageToken=&sessionId=" + str(uuid.uuid4()) + "&pageType=all")
    data = get_json(url)
    fallback = {}
    for grp in data.get("searchResults", []):
        for c in grp.get("contents", []):
            uid = c.get("universeId")
            if uid and c.get("contentType", "Game") == "Game":
                fallback.setdefault(uid, _norm_game(c))
    ids = list(fallback)[:limit]
    if not ids:
        return []
    try:
        by = roblox_details(ids)
    except urllib.error.HTTPError as e:
        if e.code == 429:   # 요청 제한은 숨기지 않는다. 숨기면 부르는 쪽이 계속 요청한다
            raise
        by = {}
    except Exception:
        by = {}
    return [by.get(i) or fallback[i] for i in ids]


def is_roblox_game_url(url):
    return bool(ROBLOX_URL_RE.search(url or ""))


def roblox_from_url(url):
    pid = ROBLOX_URL_RE.search(url).group(1)
    uid = get_json(f"https://apis.roblox.com/universes/v1/places/{pid}/universe").get("universeId")
    if not uid:
        raise ValueError("게임 정보를 찾지 못했습니다")
    games = roblox_details([uid])
    if uid not in games:
        raise ValueError("게임 정보를 찾지 못했습니다 (비공개 게임일 수 있어요)")
    return games[uid]


def roblox_icon_url(uid):
    d = get_json("https://thumbnails.roblox.com/v1/games/icons?" + urllib.parse.urlencode(
        {"universeIds": uid, "returnPolicy": "PlaceHolder", "size": "256x256", "format": "Png", "isCircular": "false"}))
    for it in d.get("data", []):
        if it.get("state") == "Completed" and it.get("imageUrl"):
            return it["imageUrl"]
    return None
