"""문서 규칙 검사: 저장소의 어떤 텍스트에도 em dash와 가운데점을 쓰지 않는다 (CONTRIBUTING.md 참고)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BANNED = {chr(0x2014): "em dash", chr(0x00B7): "가운데점"}
TEXT_SUFFIXES = {".py", ".md", ".txt", ".toml", ".yml", ".yaml", ".bat", ".sh", ".json", ".html"}
SKIP_DIRS = {".git", ".venv", "venv", "build", "dist", "__pycache__", ".pytest_cache"}


def text_files():
    for p in ROOT.rglob("*"):
        if p.is_file() and p.suffix.lower() in TEXT_SUFFIXES and not SKIP_DIRS & set(p.relative_to(ROOT).parts):
            yield p


def test_no_banned_characters():
    bad = []
    for p in text_files():
        for no, line in enumerate(p.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            for ch, name in BANNED.items():
                if ch in line:
                    bad.append(f"{p.relative_to(ROOT)}:{no} {name}")
    assert not bad, "금지 문자 발견:\n" + "\n".join(bad)
