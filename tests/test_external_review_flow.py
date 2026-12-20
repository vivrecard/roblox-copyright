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
    raise urllib.error.HTTPError("https://example.invalid", 429, "Too Many Requests", None, None)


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
