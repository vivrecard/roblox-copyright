"""화면 스모크 테스트: 창이 오류 없이 만들어지고 닫히는지만 본다. 화면이 없는 환경(CI)에서는 건너뛴다."""
import time
import tkinter as tk

import pytest


@pytest.fixture
def app(tmp_path, monkeypatch):
    from rbxcopycheck import config, storage
    from rbxcopycheck.ui import app as app_mod
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "CFG_FILE", tmp_path / "config.json")
    for mod in (storage, app_mod):
        monkeypatch.setattr(mod, "DB_DIR", tmp_path / "originals")
    # Windows에서 Tk 초기화가 가끔 라이브러리 파일을 못 읽어 실패한다. 화면이 없는 것과 구분하려고 다시 시도한다.
    for attempt in range(3):
        try:
            a = app_mod.App()
            break
        except tk.TclError:
            time.sleep(0.2)
    else:
        pytest.skip("화면을 열 수 없는 환경")
    a.withdraw()
    yield a
    a.destroy()


def web_item(**target):
    return {"type": "web", "label": "T", "target": {"name": "T", **target},
            "orig": {"name": "O", "url": "https://www.roblox.com/games/1"},
            "rows": [{"orig": "O", "score": 0.8, "res": {"name": 0.9, "desc": 0.7}}]}


def test_main_window_builds(app):
    from rbxcopycheck.config import APP_NAME
    app.update_idletasks()
    assert APP_NAME in app.title()
    assert app.listbox.size() == 0
    assert app.pct.cget("text") == "--%"


def test_web_original_appears_in_list(app):
    key = app.save_web_original({"kind": "web", "source": "steam", "name": "Lethal: Game?", "url": "u"})
    assert key == "Lethal_ Game_"
    assert app.listbox.get(0) == "[Steam] Lethal_ Game_"


def test_dialogs_open_and_close(app):
    from rbxcopycheck.ui.add_dialog import AddDialog
    from rbxcopycheck.ui.batch_dialog import BatchDialog
    from rbxcopycheck.ui.report_dialog import ReportDialog
    for dlg in (AddDialog(app), BatchDialog(app), ReportDialog(app, web_item(url="https://www.roblox.com/games/2"))):
        dlg.update_idletasks()
        dlg.destroy()


def test_report_buttons_locked_until_confirmed(app):
    from rbxcopycheck.ui.report_dialog import ReportDialog
    dlg = ReportDialog(app, web_item())
    assert all(b.instate(["disabled"]) for b in dlg.btns)
    dlg.ok.set(True)
    dlg._gate()
    assert dlg.btns[0].instate(["!disabled"])
    assert dlg.btns[5].instate(["disabled"]), "메일 앱 열기는 권리자 선택 시에만 켜진다"
    dlg.destroy()


def test_file_original_is_not_overwritten_without_consent(app, fx, monkeypatch):
    """같은 이름의 원작이 있으면 묻지도 않고 덮어쓰던 버그"""
    from rbxcopycheck.ui import app as app_mod
    target = app_mod.DB_DIR / "원작.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text('{"kind": "web", "name": "old"}', encoding="utf-8")
    monkeypatch.setattr(app_mod.filedialog, "askopenfilename", lambda **k: str(fx("original.rbxlx")))
    monkeypatch.setattr(app_mod.simpledialog, "askstring", lambda *a, **k: "원작")
    monkeypatch.setattr(app_mod.messagebox, "askyesno", lambda *a, **k: False)
    app.add_original_file()
    assert '"old"' in target.read_text(encoding="utf-8")


def test_status_notice_is_fully_visible(app):
    """맨 아래 안내 문구가 오른쪽 영역 밑의 좁은 자리에 들어가 잘려 보이던 버그"""
    app.deiconify()
    app.update()
    assert app.status.winfo_width() >= app.status.winfo_reqwidth()
    assert app.status.winfo_x() == 0, "안내 문구는 창 왼쪽 끝에서 시작해야 한다"


def test_failed_scan_clears_previous_result(app, monkeypatch):
    """B11: 검사가 오류로 끝나도 큰 숫자 칸에 직전 파일의 결과가 그대로 남던 버그"""
    from rbxcopycheck.ui import app as app_mod
    monkeypatch.setattr(app_mod.messagebox, "showerror", lambda *a, **k: None)
    app.pct.config(text="6.2%")
    app.verd.config(text="가장 유사한 원작: 원작  |  판정: 낮음")
    app.bar["value"] = 6.2
    app._fail("파일을 읽을 수 없습니다")
    assert app.pct.cget("text") == "--%"
    assert "낮음" not in app.verd.cget("text")
    assert float(app.bar["value"]) == 0


def test_blank_original_name_is_rejected(app, fx, monkeypatch):
    """N6: 이름을 공백으로만 입력하면 '.json' 원작이 등록되고 지울 수 없던 버그"""
    from rbxcopycheck.ui import app as app_mod
    shown = []
    monkeypatch.setattr(app_mod.filedialog, "askopenfilename", lambda **k: str(fx("original.rbxlx")))
    monkeypatch.setattr(app_mod.simpledialog, "askstring", lambda *a, **k: "   ")
    monkeypatch.setattr(app_mod.messagebox, "showerror", lambda *a, **k: shown.append(a))
    app.add_original_file()
    assert not list(app_mod.DB_DIR.glob("*.json")) if app_mod.DB_DIR.exists() else True
    assert app.listbox.size() == 0
    assert shown, "빈 이름은 안내 후 거부해야 한다"


def test_batch_detail_shows_percent(app, fx):
    """B12: 일괄 검사 상세에 '코드 0.1, 에셋 None'처럼 계산값이 그대로 나오던 버그"""
    from rbxcopycheck.engine.fingerprint import fingerprint
    from rbxcopycheck.evidence.check import check_target
    from rbxcopycheck.ui.batch_dialog import BatchDialog
    out = check_target(fingerprint(fx("unrelated.rbxlx")), {"원작": fingerprint(fx("original.rbxlx"))})
    dlg = BatchDialog(app)
    dlg._render({"label": "unrelated", "type": "file", **out})
    text = dlg.detail.get("1.0", "end")
    dlg.destroy()
    assert "코드 10%, 구조 0%, 에셋 -" in text


def test_batch_queue_limit_and_blank_count(app, tmp_path, monkeypatch):
    """50개를 넘긴 파일이 말없이 빠지고, '상위' 칸을 비우면 오류가 나던 문제"""
    from rbxcopycheck.ui import batch_dialog
    dlg = batch_dialog.BatchDialog(app)
    assert dlg.MAX_ITEMS == 50
    monkeypatch.setattr(batch_dialog.filedialog, "askopenfilenames", lambda **k: [f"{i}.rbxlx" for i in range(60)])
    dlg.add_files()
    assert len(dlg.queue) == 50 and "10개" in dlg.msg.cget("text")
    app.save_web_original({"kind": "web", "name": "원작", "url": "u"})
    asked = []
    monkeypatch.setattr(dlg, "_bg", lambda fn, done: asked.append(fn))
    dlg.orig_var.set("원작")
    dlg.setvar(str(dlg.n_var), "")
    dlg.discover()
    assert len(asked) == 1
    dlg.destroy()


def test_batch_video_result_after_rerun_is_ignored(app, fx):
    """일괄 검사를 다시 돌린 뒤 이전 영상 창에서 저장하면 다른 항목이 새로 고쳐지던 문제"""
    from rbxcopycheck.ui.batch_dialog import BatchDialog
    row = lambda n: {"label": n, "type": "file", "error": "x", "rows": [], "score": 0.0}
    dlg = BatchDialog(app)
    old, new = row("이전"), row("새것")
    dlg._done([old], "")
    dlg._clear_results()
    dlg._done([new], "")
    dlg._refresh(old)
    assert "이전" not in dlg.detail.get("1.0", "end")
    dlg._refresh(new)
    assert "새것" in dlg.detail.get("1.0", "end")
    dlg.destroy()


def test_weak_evidence_keeps_report_locked(app):
    """의심도 30% 미만이고 뒷받침할 근거가 없으면 확인란에 체크해도 제보 버튼이 켜지지 않는다"""
    from rbxcopycheck.ui.report_dialog import ReportDialog
    item = web_item()
    item["rows"][0].update(score=0.29, res={"name": 0.4, "desc": None})
    dlg = ReportDialog(app, item)
    dlg.ok.set(True)
    dlg.role.set("owner")
    dlg._gate()
    dlg._regen()
    assert all(b.instate(["disabled"]) for b in dlg.btns)
    dlg.destroy()


def test_batch_results_are_sorted_by_score(app):
    from rbxcopycheck.ui.batch_dialog import BatchDialog
    dlg = BatchDialog(app)
    dlg._done([{"label": str(s), "type": "web", "error": "x", "rows": [], "score": s} for s in (0.2, 0.9, 0.5)], "")
    assert [dlg.tree.item(i, "values")[0] for i in dlg.tree.get_children()] == ["0.9", "0.5", "0.2"]
    dlg.destroy()


def test_pasted_games_over_queue_limit_are_reported(app):
    """45개가 있을 때 링크 20개를 붙여넣으면 빠진 15개를 알리지 않던 문제"""
    from rbxcopycheck.ui.batch_dialog import BatchDialog
    dlg = BatchDialog(app)
    game = lambda i: {"name": f"g{i}", "universeId": i + 1}
    dlg._resolved(([game(i) for i in range(45)], 0), None)
    for add in (lambda: dlg._resolved(([game(i) for i in range(45, 65)], 0), None),
                lambda: dlg._disc_done([game(i) for i in range(45, 65)], None)):
        del dlg.queue[45:]
        add()
        assert len(dlg.queue) == 50 and "15개" in dlg.msg.cget("text")
    dlg.destroy()


def test_file_original_from_old_version_is_marked(app, fx):
    """이전 버전이 저장한 파일 원작은 비교 결과가 틀릴 수 있으므로 목록에서 알린다"""
    import json
    from rbxcopycheck.engine.fingerprint import fingerprint
    from rbxcopycheck.ui import app as app_mod
    app_mod.DB_DIR.mkdir(parents=True, exist_ok=True)
    new = fingerprint(fx("original.rbxlx"))
    old = {k: v for k, v in new.items() if k != "version"}
    for name, fp in (("a", new), ("b", old)):
        (app_mod.DB_DIR / f"{name}.json").write_text(json.dumps(fp), encoding="utf-8")
    app.refresh_list()
    assert app.listbox.get(0) == "[파일] a"
    assert "다시 추가" in app.listbox.get(1)
