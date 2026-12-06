"""내장 로컬 AI: Ollama 엔진 시작, 모델 내려받기, 대화 호출."""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path


OLLAMA = "http://127.0.0.1:11434"
DEFAULT_LOCAL_MODEL = "qwen2.5-coder:3b"
LOCAL_MODELS = ["qwen2.5-coder:3b", "qwen2.5-coder:7b", "llama3.2:3b"]


def _http(url, data=None, timeout=10):
    req = urllib.request.Request(
        url, data=None if data is None else json.dumps(data).encode(),
        headers={"content-type": "application/json"},
        method="GET" if data is None else "POST")
    return urllib.request.urlopen(req, timeout=timeout)


def ollama_models():
    """엔진이 켜져 있으면 설치된 모델 이름 목록, 꺼져 있으면 None"""
    try:
        with _http(OLLAMA + "/api/tags", timeout=3) as r:
            return [m["name"] for m in json.loads(r.read()).get("models", [])]
    except Exception:
        return None


def has_model(installed, model):
    return any(n == model or (":" not in model and n.startswith(model + ":")) for n in installed)


def start_ollama():
    """설치된 Ollama 엔진을 실행해 본다. 켜지면 True"""
    try:
        exe = shutil.which("ollama")
        if not exe and sys.platform.startswith("win"):
            cand = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe"
            exe = str(cand) if cand.exists() else None
        if exe:
            flags = 0x08000000 if sys.platform.startswith("win") else 0  # 콘솔창 숨김
            subprocess.Popen([exe, "serve"], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, creationflags=flags)
        elif sys.platform == "darwin" and Path("/Applications/Ollama.app").exists():
            subprocess.Popen(["open", "-a", "Ollama"])
        else:
            return False
    except Exception:
        return False
    for _ in range(25):
        time.sleep(1)
        if ollama_models() is not None:
            return True
    return False


def ollama_pull(model, on_progress):
    with _http(OLLAMA + "/api/pull", {"model": model, "name": model, "stream": True}, timeout=600) as r:
        for line in r:
            line = line.strip()
            if not line:
                continue
            d = json.loads(line)
            if d.get("error"):
                raise RuntimeError(d["error"])
            on_progress(d.get("status", ""), d.get("completed"), d.get("total"))


def ollama_chat(model, prompt, max_tokens):
    body = {"model": model, "stream": False,
            "messages": [{"role": "user", "content": prompt}],
            "options": {"temperature": 0.2, "num_ctx": 8192, "num_predict": max_tokens}}
    with _http(OLLAMA + "/api/chat", body, timeout=900) as r:
        return json.loads(r.read())["message"]["content"]
