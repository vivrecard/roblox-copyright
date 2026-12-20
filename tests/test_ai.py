import urllib.error

import pytest

from rbxcopycheck.ai import client, ollama, prompts


def test_has_model():
    assert ollama.has_model(["qwen2.5-coder:3b"], "qwen2.5-coder:3b")
    assert ollama.has_model(["llama3.2:latest"], "llama3.2")
    assert not ollama.has_model(["llama3.2:3b"], "qwen2.5-coder:3b")


def test_ai_ready_claude_needs_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert client.ai_ready({"backend": "claude"})[0] is False
    assert client.ai_ready({"backend": "claude", "api_key": "k"}) == (True, "")


def test_ai_ready_local_states(monkeypatch):
    monkeypatch.setattr(client, "ollama_models", lambda: None)
    ok, why = client.ai_ready({})
    assert not ok and "꺼져" in why
    monkeypatch.setattr(client, "ollama_models", lambda: ["other:1b"])
    ok, why = client.ai_ready({})
    assert not ok and "모델" in why
    monkeypatch.setattr(client, "ollama_models", lambda: [ollama.DEFAULT_LOCAL_MODEL])
    assert client.ai_ready({}) == (True, "")


def test_local_failure_is_reported_as_text(monkeypatch):
    def boom(*a):
        raise OSError("연결 거부")
    monkeypatch.setattr(client, "ollama_chat", boom)
    assert "로컬 AI 호출 실패" in client.ai_call({}, "hi")


def test_cross_check_prompt_has_safety_and_format(monkeypatch, prints):
    from rbxcopycheck.engine.compare import compare
    seen = {}
    monkeypatch.setattr(prompts, "ai_call", lambda cfg, prompt, max_tokens=900: seen.setdefault("p", prompt))
    res = compare(prints["copy"], prints["original"])
    prompts.ai_cross_check({}, prints["copy"], [(res, "타워")], {"웹원작": {"name": "W", "description": "D"}})
    p = seen["p"]
    assert prompts.SAFETY in p and "AI_ESTIMATE" in p
    assert "원작(파일) '타워'" in p and "코드 비교 불가" in p and "검사 대상 요약" in p


def test_identify_prompt_local_cannot_add_outside_candidates(monkeypatch, prints):
    seen = []
    monkeypatch.setattr(prompts, "ai_call", lambda cfg, prompt, max_tokens=900: seen.append(prompt))
    cands = [{"name": "Tower Tycoon", "description": "x"}]
    prompts.ai_identify({"backend": "local"}, prints["copy"], cands)
    prompts.ai_identify({"backend": "claude"}, prints["copy"], cands)
    assert "'[AI 지식 기반]' 표시" not in seen[0] and "'[AI 지식 기반]' 표시" in seen[1]
    assert all("[후보 1]" in p for p in seen)


@pytest.mark.parametrize("code,hint,key_blamed", [
    (401, "API 키", True), (429, "요청 한도", False), (529, "혼잡", False), (400, "처리하지 못했습니다", False)])
def test_claude_error_message_matches_cause(monkeypatch, code, hint, key_blamed):
    """어떤 HTTP 오류든 'API 키를 확인하세요'라고 안내하던 버그"""
    def failing(req, timeout=0):
        raise urllib.error.HTTPError("https://example.invalid", code, "error", None, None)
    monkeypatch.setattr(client.urllib.request, "urlopen", failing)
    msg = client.ai_call({"backend": "claude", "api_key": "k"}, "hi")
    assert f"HTTP {code}" in msg and hint in msg
    assert ("API 키" in msg) is key_blamed


def test_claude_api_call_is_throttled(monkeypatch):
    """N7: Claude API 호출이 요청 간격 제한을 거치지 않던 문제"""
    import urllib.request
    from rbxcopycheck.ai import client
    from rbxcopycheck.net import http
    calls = []
    monkeypatch.setattr(http, "throttle", lambda: calls.append(1))
    def offline(*a, **k):
        raise OSError("오프라인")
    monkeypatch.setattr(urllib.request, "urlopen", offline)
    out = client.ai_call({"backend": "claude", "api_key": "test"}, "안녕")
    assert "Claude 호출 실패" in out
    assert calls == [1]


@pytest.mark.parametrize("text, est, rest", [
    ("AI_ESTIMATE: 85\n판단: 비슷함", 85, "판단: 비슷함"),
    ("**AI_ESTIMATE:** 85\n판단: 비슷함", 85, "판단: 비슷함"),
    ("**AI_ESTIMATE: 85**\n판단: 비슷함", 85, "판단: 비슷함"),
    ("결과입니다.\n- `AI_ESTIMATE`: 40%\n판단: 다름", 40, "결과입니다.\n판단: 다름"),
    ("AI_ESTIMATE: 1000\n판단", 100, "판단"),
    ("AI_ESTIMATE: <85>\n판단", 85, "판단"),
    ("AI_ESTIMATE: 약 85%\n판단", 85, "판단"),
    ("AI_ESTIMATE: <0~100 정수>\n판단", None, "AI_ESTIMATE: <0~100 정수>\n판단"),
    ("판단: 모르겠음", None, "판단: 모르겠음"),
    (None, None, ""),
])
def test_split_estimate_reads_decorated_line(text, est, rest):
    """N4: 모델이 굵은 글씨로 답하면 추정치를 못 읽고 그 줄이 본문에 남던 문제"""
    from rbxcopycheck.ai.estimate import split_estimate
    assert split_estimate(text) == (est, rest)
