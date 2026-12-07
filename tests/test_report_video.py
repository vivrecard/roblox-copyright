import pytest

from rbxcopycheck.report.drafts import ROBLOX_COPYRIGHT_MAIL, build_report
from rbxcopycheck.video import youtube


@pytest.fixture
def item():
    return {"target": {"name": "Tower Tycoon FREE", "url": "https://www.roblox.com/games/11", "creator": "Copycat"},
            "orig": {"name": "Tower Tycoon", "url": "https://www.roblox.com/games/1", "creator": "Studio X"},
            "rows": [{"orig": "Tower Tycoon", "score": 0.8, "res": {"name": 0.9, "desc": 0.7}}],
            "ai_est": 80,
            "facts": {"phrases": ["collect coins and build the tallest tower"], "image": None},
            "play_evidence": {"marks": [{"orig_url": "https://youtu.be/a", "target_url": "https://youtu.be/b", "note": "로비"}],
                              "checked_idx": [0, 1], "note": "메모"}}


def test_owner_report_is_a_notice_to_roblox(item):
    text = build_report("owner", item)
    assert text.startswith("To: " + ROBLOX_COPYRIGHT_MAIL)
    assert '"Tower Tycoon FREE" by Copycat' in text and "Owner: Studio X" in text
    assert "under penalty of perjury" in text and "[Full legal name]" in text


def test_third_party_report_makes_no_legal_claim(item):
    text = build_report("third", item)
    assert "I am NOT the rights holder" in text
    assert ROBLOX_COPYRIGHT_MAIL not in text and "perjury" not in text


def test_report_includes_evidence(item):
    text = build_report("third", item)
    assert "name similarity 90%, description similarity 70%" in text
    assert "AI-assisted estimate 80% (unverified)" in text
    assert "Identical phrase" in text and "https://youtu.be/a" in text
    assert "map/level layout; UI layout and text" in text


def test_report_placeholders_when_info_missing(item):
    item["orig"], item["facts"], item["play_evidence"] = {}, None, None
    text = build_report("owner", item)
    assert "[OWNER NAME]" in text and "Observed facts" not in text


@pytest.mark.parametrize("url", [
    "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "https://www.youtube.com/watch?list=x&v=dQw4w9WgXcQ&t=3",
    "https://youtu.be/dQw4w9WgXcQ?si=abc", "https://www.youtube.com/shorts/dQw4w9WgXcQ",
    "https://www.youtube.com/embed/dQw4w9WgXcQ"])
def test_youtube_id(url):
    assert youtube.youtube_id(url) == "dQw4w9WgXcQ"


def test_youtube_helpers():
    assert youtube.youtube_id("https://example.com/watch?v=1") is None
    assert youtube.yt_time_url("https://youtu.be/dQw4w9WgXcQ", 75.9) == "https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=75s"
    assert youtube.yt_time_url("https://example.com", 5) == "https://example.com"
    assert "search_query=tower+gameplay" in youtube.youtube_search_url("tower gameplay")
