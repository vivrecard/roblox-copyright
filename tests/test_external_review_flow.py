"""다른 세션의 검토에서 나온 흐름 문제: Claude 응답, 원작 덮어쓰기, 일괄 검사 순위, 429, 영상 근거"""
import io
import json
import queue
import urllib.error

import pytest

from rbxcopycheck import storage
from rbxcopycheck.ai import client
from rbxcopycheck.evidence import check
from rbxcopycheck.evidence.strength import strength


def _claude(monkeypatch, payload):
    sent = []

    def fake(req, timeout=0):
        sent.append(json.loads(req.data))
        return io.BytesIO(json.dumps(payload).encode())
    monkeypatch.setattr(client.urllib.request, "urlopen", fake)
    monkeypatch.setattr(client.net_http, "throttle", lambda: None)
    return client.ai_call({"backend": "claude", "api_key": "test"}, "질문", 700), sent[0]


def _code_fp(file, score_lines, total=20):
    raw = list(range(score_lines)) + [10_000 + i for i in range(total - score_lines)]
    return {"file": file, "scripts": [{"path": "/S", "raw": raw, "skel": raw, "source": "launchBigRocket(a)\nlaunchTinyRocket(b)"}],
            "structure": [], "assets": [], "texts": []}


def _too_many(*a, **k):
    raise urllib.error.HTTPError("https://thumbnails.roblox.com/v1/x", 429, "Too Many Requests", None, None)


def _web(i, name="Same Tower Game"):
    return {"kind": "web", "source": "roblox", "name": name, "universeId": i, "url": f"u{i}", "creator": f"c{i}"}


def test_claude_answer_after_thinking_block_is_read(monkeypatch):
    out, sent = _claude(monkeypatch, {"stop_reason": "end_turn", "content": [
        {"type": "thinking", "thinking": "", "signature": "x"},
        {"type": "text", "text": "AI_ESTIMATE: 40\n"}, {"type": "text", "text": "판단"}]})
    assert out == "AI_ESTIMATE: 40\n판단"
    assert sent["max_tokens"] >= 4000, "사고에 쓴 토큰도 한도에 들어가므로 답변 길이만큼만 주면 답이 잘린다"


def test_claude_answer_without_text_explains(monkeypatch):
    out, _ = _claude(monkeypatch, {"stop_reason": "max_tokens", "content": [{"type": "thinking", "thinking": ""}]})
    assert "Claude 호출 실패" in out and "max_tokens" in out


def test_original_key_ignores_case():
    db = {"Tower Tycoon": {"url": "u1"}}
    key = storage.original_key({"name": "TOWER TYCOON", "url": "u2", "universeId": 7}, db)
    assert key.casefold() not in {k.casefold() for k in db}
    assert storage.original_key({"name": "TOWER TYCOON", "url": "u1"}, db) == "Tower Tycoon"


def test_broken_original_file_is_skipped(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB_DIR", tmp_path)
    (tmp_path / "bad.json").write_text("[]")
    (tmp_path / "ok.json").write_text('{"kind": "web", "name": "ok"}')
    assert list(storage.load_db()) == ["ok"]


def test_name_match_does_not_hide_code_evidence():
    db = {"원작 파일": _code_fp("org.rbxlx", 20), "My Tower Game": {"kind": "web", "name": "My Tower Game", "url": "u"}}
    out = check.check_target(_code_fp("My Tower Game.rbxlx", 11), db)
    assert out["rows"][0]["orig"] == "원작 파일"
    assert out["facts"]["scripts"]
    assert strength({"type": "file", **out})[0] == "high"


def test_name_match_still_leads_when_code_is_unrelated():
    db = {"원작 파일": _code_fp("org.rbxlx", 20), "My Tower Game": {"kind": "web", "name": "My Tower Game", "url": "u"}}
    assert check.check_target(_code_fp("My Tower Game.rbxlx", 1), db)["rows"][0]["orig"] == "My Tower Game"


def test_batch_stops_on_rate_limit_from_icons(monkeypatch):
    """check_target을 가짜로 바꾸지 않고, 아이콘 요청이 429를 받는 실제 경로를 지난다"""
    pytest.importorskip("PIL")
    from rbxcopycheck.similarity import image
    from test_batch import FakeDialog
    from rbxcopycheck.ui import batch_dialog
    calls = []
    monkeypatch.setattr(image, "roblox_icon_url", lambda uid: (calls.append(uid), _too_many()))
    dlg = FakeDialog()
    items = [{"type": "web", "rec": _web(i), "label": str(i)} for i in range(1, 11)]
    batch_dialog.BatchDialog._run(dlg, items, {"원작": _web(99)}, None, False)
    assert len(calls) == 1
    assert "중단" in dlg.done[1]


def test_search_stops_on_rate_limit(monkeypatch):
    from rbxcopycheck.evidence import candidates
    from rbxcopycheck.net import roblox
    monkeypatch.setattr(roblox, "get_json", lambda url: {"searchResults": [{"contents": [{"universeId": 1, "name": "A"}]}]})
    monkeypatch.setattr(roblox, "roblox_details", _too_many)
    with pytest.raises(urllib.error.HTTPError):
        roblox.roblox_search("a")
    calls = []
    monkeypatch.setattr(candidates, "roblox_search", lambda q, n: (calls.append(q), _too_many()))
    sub = {"file": "Tower.rbxlx", "texts": ["Welcome to tower", "Buy speed boots"]}
    assert candidates.find_candidates(sub) == ([], "error")
    assert len(calls) == 1


def test_video_mark_keeps_the_video_it_was_made_on():
    from rbxcopycheck.ui.video_dialog import VideoCompareDialog
    dlg = VideoCompareDialog.__new__(VideoCompareDialog)
    dlg.item, dlg.on_apply = {}, None
    a, b, c = "A" * 11, "B" * 11, "C" * 11
    dlg._finish({"videos": {"orig": {"id": b}, "target": {"id": c}}, "marks": [
        {"orig_id": a, "target_id": c, "orig_t": 100, "target_t": 5}, {"orig_id": "<bad>", "target_id": c, "orig_t": 1, "target_t": 2}]})
    marks = dlg.item["play_evidence"]["marks"]
    assert len(marks) == 1
    assert a in marks[0]["orig_url"] and c in marks[0]["target_url"]


def test_video_page_records_video_ids_with_mark():
    from rbxcopycheck.webview.video_html import VIDEO_HTML
    assert "orig_id:o.id,target_id:t.id" in VIDEO_HTML


def test_browser_ignores_late_navigation_reply(monkeypatch):
    from rbxcopycheck.webview.browser import GoogleWindow
    w = GoogleWindow()
    w.f = object()
    monkeypatch.setattr(w, "alive", lambda: True)
    monkeypatch.setattr(w, "_send", lambda s: (w.q.put({"ok": True}), w.q.put({"url": "u", "title": "t", "text": ""})))
    assert w.current(timeout=1)["url"] == "u"
