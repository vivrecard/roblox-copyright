"""영상 대조 다이얼로그: 웹뷰 창을 띄우고 사용자가 남긴 근거를 받아 온다."""
import json
import re
import socket
import subprocess
import threading
import uuid
from tkinter import messagebox

from ..evidence.checklist import CHECKLIST
from ..video.youtube import yt_time_url
from ..webview.support import POPEN_FLAGS, child_command, child_env, webview_available


def _video_url(vid):
    """영상 번호가 올바른 형식일 때만 주소로 만든다 (창에서 온 값을 그대로 믿지 않는다)"""
    return f"https://www.youtube.com/watch?v={vid}" if re.fullmatch(r"[A-Za-z0-9_-]{11}", str(vid or "")) else None


class VideoCompareDialog:
    """영상 대조: 원작, 의심 게임의 YouTube 게임플레이를 프로그램 자체 창 한 장에서 나란히 재생하고 같은 장면을 기록한다.
    영상 내려받기, 프레임 추출, 화면 캡처는 하지 않는다(YouTube 약관)."""

    def __init__(self, app, item, on_apply=None):
        self.app, self.item, self.on_apply = app, item, on_apply
        top, t = item["rows"][0], item["target"]
        cfg = {"orig": top["orig"], "target": t.get("name") or t.get("file") or item["label"], "checklist": CHECKLIST}
        if not webview_available():
            messagebox.showinfo("안내", "영상 창에는 pywebview가 필요합니다(빌드 스크립트가 설치해요).", parent=app)
            return
        import base64
        srv = socket.socket(); srv.bind(("127.0.0.1", 0)); srv.listen(1)
        port, token = srv.getsockname()[1], uuid.uuid4().hex
        b64 = base64.b64encode(json.dumps(cfg, ensure_ascii=False).encode("utf-8")).decode()
        self.proc = subprocess.Popen(child_command() + ["--webview-video", str(port), token, b64], stdin=subprocess.DEVNULL,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                     creationflags=POPEN_FLAGS, env=child_env())
        threading.Thread(target=self._listen, args=(srv, token), daemon=True).start()

    def _listen(self, srv, token):
        srv.settimeout(30)
        try:
            conn, _ = srv.accept()
        except OSError:
            return
        finally:
            srv.close()
        f = conn.makefile("r", encoding="utf-8", newline="\n")
        if f.readline().strip() != token:
            conn.close(); return
        for line in f:
            if line.startswith("{"):
                try:
                    ev = json.loads(line).get("evidence")
                except Exception:
                    continue
                if ev:
                    self.app.after(0, self._finish, ev)
                break

    def _finish(self, ev):
        it = self.item
        vids = {}
        for s in ("orig", "target"):
            v = (ev.get("videos") or {}).get(s) or {}
            url = _video_url(v.get("id"))
            vids[s] = {"url": url, "title": str(v.get("title") or "")[:120]} if url else None
        marks = []
        for m in ev.get("marks", [])[:50]:
            try:
                ot, tt = float(m["orig_t"]), float(m["target_t"])
            except Exception:
                continue
            # 표시한 뒤 다른 영상을 불러올 수 있으므로, 마지막 영상이 아니라 표시할 때 보던 영상으로 링크를 만든다
            ou, tu = _video_url(m.get("orig_id")), _video_url(m.get("target_id"))
            if ou and tu:
                marks.append({"orig_t": ot, "target_t": tt, "note": str(m.get("note") or "")[:120],
                              "orig_url": yt_time_url(ou, ot), "target_url": yt_time_url(tu, tt)})
        idx = [i for i in ev.get("checked_idx", []) if isinstance(i, int) and 0 <= i < len(CHECKLIST)]
        it["play_evidence"] = {"videos": vids, "marks": marks, "checked": [CHECKLIST[i] for i in idx], "checked_idx": idx,
                               "note": str(ev.get("note") or "")[:500]}
        if self.on_apply:
            self.on_apply()
