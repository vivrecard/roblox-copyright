import hashlib
import json

from rbxcopycheck import config, storage


def test_cfg_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "CFG_FILE", tmp_path / "config.json")
    assert config.load_cfg() == {}
    config.save_cfg({"backend": "local", "use_ai": False})
    assert config.load_cfg() == {"backend": "local", "use_ai": False}


def test_load_db_skips_broken_files(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB_DIR", tmp_path)
    (tmp_path / "좋은원작.json").write_text(json.dumps({"kind": "web", "name": "A"}), encoding="utf-8")
    (tmp_path / "broken.json").write_text("{", encoding="utf-8")
    assert storage.load_db() == {"좋은원작": {"kind": "web", "name": "A"}}


def test_split_db():
    db = {"file": {"scripts": []}, "web": {"kind": "web"}}
    files, webs = storage.split_db(db)
    assert list(files) == ["file"] and list(webs) == ["web"]


def test_original_key_is_stable_between_runs():
    """이름이 겹칠 때 붙는 꼬리표가 실행할 때마다 달라져 같은 원작이 중복 저장되던 버그"""
    db = {"Tower": {"url": "https://a.example/1"}}
    url = "https://b.example/wiki/Tower"
    tail = hashlib.md5(url.encode()).hexdigest()[:8]
    assert storage.original_key({"name": "Tower", "url": url}, db) == f"Tower_{tail}"
    assert storage.original_key({"name": "Tower", "url": "x", "universeId": 77}, db) == "Tower_77"


def test_original_key_reuses_name_for_same_url_and_cleans_it():
    db = {"Tower": {"url": "https://a.example/1"}}
    assert storage.original_key({"name": "Tower", "url": "https://a.example/1"}, db) == "Tower"
    assert storage.original_key({"name": "A/B: C?", "url": "u"}, {}) == "A_B_ C_"
    assert storage.original_key({"name": ""}, {}) == "원작"
