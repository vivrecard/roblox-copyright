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
