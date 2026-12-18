"""AI 백엔드 선택: 로컬 Ollama 또는 Claude API."""
import json
import os
import urllib.error
import urllib.request

from ..net import http as net_http
from .ollama import DEFAULT_LOCAL_MODEL, has_model, ollama_chat, ollama_models

AI_MODEL = "claude-sonnet-5-5"


def _claude_key(cfg):
    return cfg.get("api_key") or os.environ.get("ANTHROPIC_API_KEY", "")


def _claude_hint(code):
    if code in (401, 403):
        return "API 키를 확인하세요"
    if code == 429:
        return "요청 한도를 넘었습니다. 잠시 후 다시 시도하세요"
    if code >= 500:
        return "Claude 서버가 혼잡합니다. 잠시 후 다시 시도하세요"
    return "요청을 처리하지 못했습니다"


def ai_ready(cfg):
    """(사용 가능 여부, 안내 메시지)"""
    if cfg.get("backend", "local") == "claude":
        return (True, "") if _claude_key(cfg) else (False, "Claude API 키가 없습니다. 'Claude API 키' 버튼에서 입력하세요.")
    inst = ollama_models()
    model = cfg.get("local_model", DEFAULT_LOCAL_MODEL)
    if inst is None:
        return False, "로컬 AI 엔진이 꺼져 있습니다. 'AI 준비 / 설치' 버튼을 눌러 주세요."
    if not has_model(inst, model):
        return False, f"로컬 AI 모델({model})이 아직 없습니다. 'AI 준비 / 설치' 버튼을 눌러 주세요."
    return True, ""


def ai_call(cfg, prompt, max_tokens=900):
    if cfg.get("backend", "local") == "claude":
        body = json.dumps({"model": AI_MODEL, "max_tokens": max_tokens,
                           "messages": [{"role": "user", "content": prompt}]}).encode()
        req = urllib.request.Request(
            "https://api.anthropic.com/v1/messages", data=body, method="POST",
            headers={"x-api-key": _claude_key(cfg), "anthropic-version": "2023-06-01",
                     "content-type": "application/json"})
        try:
            net_http.throttle()  # 외부 서버로 가는 요청은 모두 간격 제한을 거친다 (로컬 Ollama는 제외)
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.loads(r.read())["content"][0]["text"]
        except urllib.error.HTTPError as e:
            return f"(Claude 호출 실패: HTTP {e.code} - {_claude_hint(e.code)})"
        except Exception as e:
            return f"(Claude 호출 실패: {e})"
    try:
        return ollama_chat(cfg.get("local_model", DEFAULT_LOCAL_MODEL), prompt, max_tokens)
    except Exception as e:
        return f"(로컬 AI 호출 실패: {e})"
