import pytest

from rbxcopycheck.net import resolve, roblox, steam, websearch

DDG_HTML = """
<div class="result"><a rel="nofollow" class="result__a"
 href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fwww.roblox.com%2Fgames%2F123%2FTower&amp;rut=abc">Tower <b>Tycoon</b></a>
<a class="result__snippet" href="#">Build your <b>tower</b> &amp; earn</a></div>
<div class="result"><a class="result__a" href="https://duckduckgo.com/y.js?ad=1">광고</a></div>
"""


def test_parse_ddg_unwraps_redirect_and_skips_ads():
    res = websearch.parse_ddg(DDG_HTML)
    assert len(res) == 1
    assert res[0]["url"] == "https://www.roblox.com/games/123/Tower"
    assert res[0]["name"] == "Tower Tycoon"
    assert res[0]["description"] == "Build your tower & earn"


def test_google_search_needs_key():
    with pytest.raises(PermissionError):
        websearch.google_search({}, "tower")


@pytest.mark.parametrize("url,ok", [
    ("https://www.roblox.com/games/920587237/Adopt-Me", True),
    ("https://www.roblox.com/ko/games/920587237/x", True),
    ("https://www.roblox.com/users/1/profile", False),
    ("", False), (None, False)])
def test_is_roblox_game_url(url, ok):
    assert roblox.is_roblox_game_url(url) is ok


def test_roblox_search_uses_details_and_falls_back(monkeypatch):
    def fake(url, timeout=15):
        if "omni-search" in url:
            return {"searchResults": [{"contents": [
                {"universeId": 1, "name": "Tower Tycoon", "rootPlaceId": 11, "creatorName": "Ann"},
                {"universeId": 2, "name": "Other", "rootPlaceId": 22},
                {"universeId": 3, "name": "NotAGame", "contentType": "User"}]}]}
        return {"data": [{"id": 1, "name": "Tower Tycoon", "description": "d" * 3000, "rootPlaceId": 11,
                          "creator": {"name": "Ann"}, "genre": "Tycoon"}]}
    monkeypatch.setattr(roblox, "get_json", fake)
    res = roblox.roblox_search("tower")
    assert [r["name"] for r in res] == ["Tower Tycoon", "Other"]
    assert res[0]["genre"] == "Tycoon" and len(res[0]["description"]) == 1500
    assert res[0]["url"] == "https://www.roblox.com/games/11"
    assert res[1]["creator"] == ""


def test_steam_details_strips_html(monkeypatch):
    monkeypatch.setattr(steam, "get_json", lambda url, timeout=15: {"10": {"success": True, "data": {
        "name": "Lethal Game", "short_description": "Scrap <b>run</b>", "about_the_game": "<p>Co-op</p>",
        "developers": ["Zee"], "genres": [{"description": "Horror"}], "header_image": "https://x/y.jpg"}}})
    rec = steam.steam_details(10)
    assert rec["description"] == "Scrap run Co-op"
    assert rec["creator"] == "Zee" and rec["genre"] == "Horror" and rec["source"] == "steam"


def test_steam_details_missing(monkeypatch):
    monkeypatch.setattr(steam, "get_json", lambda url, timeout=15: {"10": {"success": False}})
    with pytest.raises(ValueError):
        steam.steam_details(10)


def test_web_record_from_steam_url(monkeypatch):
    monkeypatch.setattr(resolve, "steam_details", lambda appid: {"appId": appid})
    assert resolve.web_record_from_url(" https://store.steampowered.com/app/1966720/x ") == {"appId": 1966720}
