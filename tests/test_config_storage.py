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
