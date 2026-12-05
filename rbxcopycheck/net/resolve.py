"""링크 하나를 원작 레코드로 바꾼다 (Roblox, Steam, 일반 웹 페이지)."""
from .http import fetch_page_text
from .roblox import is_roblox_game_url, roblox_from_url
from .steam import STEAM_URL_RE, steam_details


def web_record_from_url(url):
    url = url.strip()
    if is_roblox_game_url(url):
        return roblox_from_url(url)
    sm = STEAM_URL_RE.search(url)
    if sm:
        return steam_details(int(sm.group(1)))
    title, text = fetch_page_text(url)
    return {"kind": "web", "source": "web", "name": title or url, "description": text[:2000], "url": url}
