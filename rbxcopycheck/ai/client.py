"""AI 백엔드 선택: 로컬 Ollama 또는 Claude API."""
import json
import os
import urllib.error
import urllib.request

from ..net import http as net_http
from .ollama import DEFAULT_LOCAL_MODEL, has_model, ollama_chat, ollama_models

AI_MODEL = "claude-sonnet-5-5"
# 이 모델은 답하기 전에 생각하는 것이 기본이고, 그때 쓴 토큰도 max_tokens에 들어간다.
# 답변 길이만큼만 주면 생각하다가 끝나므로 여유를 더하고, 짧은 판정문이라 생각은 적게 시킨다
THINKING_ROOM = 4000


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


def _claude_text(data):
    """응답에서 답변 글만 모은다. 앞에 생각(thinking) 블록이 올 수 있어 첫 블록을 답변으로 여기지 않는다"""
    text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text").strip()
    if not text:
        raise ValueError(f"답변이 비어 있습니다 (중단 사유: {data.get('stop_reason')})")
    return text


def ai_call(cfg, prompt, max_tokens=900):
    if cfg.get("backend", "local") == "claude":
        body = json.dumps({"model": AI_MODEL, "max_tokens": max_tokens + THINKING_ROOM,
                           "output_config": {"effort": "low"},
                           "messages": [{"role": "user", "content": prompt}]}).encode()
        req = urllib.request.Request(
            "https://api.anthropic.com/v1/messages", data=body, method="POST",
            headers={"x-api-key": _claude_key(cfg), "anthropic-version": "2023-06-01",
                     "content-type": "application/json"})
        try:
            net_http.throttle()  # 외부 서버로 가는 요청은 모두 간격 제한을 거친다 (로컬 Ollama는 제외)
            with urllib.request.urlopen(req, timeout=90) as r:
                return _claude_text(json.loads(r.read()))
        except urllib.error.HTTPError as e:
            return f"(Claude 호출 실패: HTTP {e.code} - {_claude_hint(e.code)})"
        except Exception as e:
            return f"(Claude 호출 실패: {e})"
    try:
        return ollama_chat(cfg.get("local_model", DEFAULT_LOCAL_MODEL), prompt, max_tokens)
    except Exception as e:
        return f"(로컬 AI 호출 실패: {e})"
