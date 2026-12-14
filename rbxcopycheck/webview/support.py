"""웹뷰 자식 프로세스를 띄우는 공용 유틸."""
import importlib.util
import os
import sys
from pathlib import Path

POPEN_FLAGS = 0x08000000 if sys.platform.startswith("win") else 0  # Windows 콘솔창 숨김


def webview_available():
    return importlib.util.find_spec("webview") is not None


def child_command():
    """자기 자신을 자식 프로세스로 다시 실행하는 명령.
    (tkinter와 웹뷰는 둘 다 메인 스레드가 필요해서 한 프로세스에서 같이 돌릴 수 없음)"""
    if getattr(sys, "frozen", False):
        return [sys.executable]
    return [sys.executable, "-m", "rbxcopycheck"]


def child_env():
    """자식 프로세스가 어느 폴더에서 실행돼도 패키지를 찾을 수 있게 한다"""
    root = str(Path(__file__).resolve().parents[2])
    env = dict(os.environ)
    env["PYTHONPATH"] = root + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    return env
