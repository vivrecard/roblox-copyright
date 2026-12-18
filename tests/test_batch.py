"""일괄 검사의 작업 스레드 로직. 화면 없이 가짜 객체로 돌린다."""
import urllib.error

from rbxcopycheck.ui import batch_dialog


class FakeDialog:
    def __init__(self):
        self.done = None

    def after(self, ms, fn, *args):
        if getattr(fn, "__name__", "") == "_done":
            self.done = args

    def _done(self, results, note):
        pass


def run_with_http_error(monkeypatch, code, n=3):
    calls = []

    def failing(t, db, cfg, ai_min):
        calls.append(t)
        raise urllib.error.HTTPError("https://example.invalid", code, "error", None, None)

    monkeypatch.setattr(batch_dialog, "check_target", failing)
    dlg = FakeDialog()
    items = [{"type": "web", "rec": {"name": str(i)}, "label": str(i)} for i in range(n)]
    batch_dialog.BatchDialog._run(dlg, items, {}, None, False)
    results, note = dlg.done
    return calls, results, note


def test_batch_stops_sending_requests_after_rate_limit(monkeypatch):
    """429를 받고 '중단'이라고 표시하면서 실제로는 남은 항목을 계속 요청하던 버그"""
    calls, results, note = run_with_http_error(monkeypatch, 429)
    assert len(calls) == 1
    assert "중단" in note


def test_batch_keeps_other_http_errors_in_results(monkeypatch):
    """429가 아닌 HTTP 오류 항목이 결과 표에서 말없이 사라지던 버그"""
    calls, results, note = run_with_http_error(monkeypatch, 500)
    assert len(calls) == 3
    assert [r["error"] for r in results] == ["HTTP 500"] * 3
