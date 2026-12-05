"""앱 상수와 사용자 설정 저장."""
import json
import os
from pathlib import Path

from . import __version__

APP_VERSION = __version__
APP_NAME = "Roblox 복제율 검사기"
DATA_DIR = Path.home() / ".rbx_copycheck"
DB_DIR = DATA_DIR / "originals"
CFG_FILE = DATA_DIR / "config.json"


def load_cfg():
    try:
        return json.loads(CFG_FILE.read_text())
    except Exception:
        return {}


def save_cfg(cfg):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    CFG_FILE.write_text(json.dumps(cfg))
    try:
        os.chmod(CFG_FILE, 0o600)
    except Exception:
        pass
