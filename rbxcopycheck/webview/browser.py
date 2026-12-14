"""내장 브라우저 창. 부모(tkinter)와 자식(웹뷰)이 로컬 소켓으로 대화한다."""
import json
import os
import queue
import socket
import subprocess
import threading
import time
import uuid

from .support import POPEN_FLAGS, child_command, child_env


VIDEO_JS = ("(function(){var v=document.querySelector('video'); if(!v) return null;"
            "return {time:v.currentTime,duration:v.duration||0,paused:v.paused,title:document.title,url:location.href};})()")
PLAY_JS = "(function(){var v=document.querySelector('video'); if(!v) return false; v.play(); return true;})()"
PAUSE_JS = "(function(){var v=document.querySelector('video'); if(!v) return false; v.pause(); return true;})()"
SEEK_JS = "(function(){var v=document.querySelector('video'); if(!v) return false; v.currentTime=%.2f; return true;})()"


def webview_main(url, port, token, title=None, x=None, y=None, width=None, height=None):
    """별도 프로세스로 실행되는 내장 브라우저 창. 부모 프로그램과 로컬 소켓으로 대화한다
    (tkinter와 웹뷰는 둘 다 메인 스레드가 필요해서 한 프로세스에서 같이 돌릴 수 없음)"""
    import webview
    geo = {k: int(v) for k, v in (("x", x), ("y", y)) if v not in (None, "")}
    win = webview.create_window(title or "Google - 원작 찾기 (RbxCopyCheck)", url,
                                width=int(width or 1100), height=int(height or 800), **geo)

    def serve():
        try:
            s = socket.create_connection(("127.0.0.1", port), timeout=20)
            s.settimeout(None)
            f = s.makefile("rw", encoding="utf-8", newline="\n")
            f.write(token + "\n"); f.flush()
        except OSError:
            win.destroy(); return
        for line in f:
            cmd = line.strip()
            try:
                if cmd == "GET":
                    out = {"url": win.get_current_url(), "title": win.evaluate_js("document.title"),
                           "text": win.evaluate_js("document.body ? document.body.innerText.slice(0, 4000) : ''")}
                elif cmd.startswith("NAV "):
                    win.load_url(cmd[4:]); out = {"ok": True}
                elif cmd == "QUIT":
                    win.destroy(); return
                elif cmd == "VIDEO":
                    out = {"video": win.evaluate_js(VIDEO_JS)}
                elif cmd in ("PLAY", "PAUSE"):
                    out = {"ok": win.evaluate_js(PLAY_JS if cmd == "PLAY" else PAUSE_JS)}
                elif cmd.startswith("SEEK "):
                    out = {"ok": win.evaluate_js(SEEK_JS % float(cmd[5:]))}
                else:
                    continue
            except Exception as e:
                out = {"error": str(e)}
            f.write(json.dumps(out, ensure_ascii=False) + "\n"); f.flush()
        win.destroy()   # 부모가 종료되면 창도 닫는다

    webview.start(serve)
    os._exit(0)


class GoogleWindow:
    def __init__(self, title=None, geom=None):
        self.extra = ([title or ""] + [str(g) for g in geom]) if (title or geom) else []
        self.proc, self.f, self.q = None, None, queue.Queue()
        self._lock = threading.Lock()

    def alive(self):
        return self.proc is not None and self.proc.poll() is None

    def _cmd(self, url, port, token):
        return child_command() + ["--webview", url, str(port), token] + self.extra

    def open(self, url):
        if self.alive() and self.f:
            self._send("NAV " + url)
            return
        self.close()
        srv = socket.socket()
        srv.bind(("127.0.0.1", 0)); srv.listen(1)
        port, token = srv.getsockname()[1], uuid.uuid4().hex
        self.f, self.q = None, queue.Queue()
        self.proc = subprocess.Popen(self._cmd(url, port, token), stdin=subprocess.DEVNULL,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                     creationflags=POPEN_FLAGS, env=child_env())
        threading.Thread(target=self._accept, args=(srv, token, self.q), daemon=True).start()

    def _accept(self, srv, token, q):
        srv.settimeout(30)
        try:
            conn, _ = srv.accept()
        except OSError:
            return
        finally:
            srv.close()
        f = conn.makefile("rw", encoding="utf-8", newline="\n")
        if f.readline().strip() != token:   # 다른 프로그램의 접속은 거부
            conn.close(); return
        self.f = f
        try:
            for line in f:
                if line.startswith("{"):
                    q.put(json.loads(line))
        except Exception:
            pass

    def _send(self, s):
        with self._lock:
            self.f.write(s + "\n"); self.f.flush()

    def current(self, timeout=12):
        """지금 창에서 보고 있는 페이지의 주소, 제목, 본문 텍스트"""
        if not self.alive():
            raise RuntimeError("Google 창이 열려 있지 않습니다. 먼저 '검색'으로 여세요")
        t0 = time.time()
        while not self.f and time.time() - t0 < timeout:
            time.sleep(0.1)
        if not self.f:
            raise RuntimeError("Google 창이 아직 준비되지 않았습니다. 잠시 후 다시 눌러 주세요")
        while not self.q.empty():
            self.q.get_nowait()
        self._send("GET")
        try:
            r = self.q.get(timeout=timeout)
        except queue.Empty:
            raise RuntimeError("Google 창이 응답하지 않습니다")
        if r.get("error"):
            raise RuntimeError(r["error"])
        return r

    def ask(self, cmd, timeout=12):
        """창에 명령(VIDEO/PLAY/PAUSE/SEEK n)을 보내고 응답(dict)을 받는다"""
        if not self.alive():
            raise RuntimeError("영상 창이 열려 있지 않습니다. 먼저 'YouTube에서 찾기'로 여세요")
        t0 = time.time()
        while not self.f and time.time() - t0 < timeout:
            time.sleep(0.1)
        if not self.f:
            raise RuntimeError("영상 창이 아직 준비되지 않았습니다. 잠시 후 다시 눌러 주세요")
        while not self.q.empty():
            self.q.get_nowait()
        self._send(cmd)
        want = "video" if cmd == "VIDEO" else "ok"
        t0 = time.time()
        while True:   # 직전 NAV 등의 늦은 응답은 건너뛴다
            try:
                r = self.q.get(timeout=max(0.1, timeout - (time.time() - t0)))
            except queue.Empty:
                raise RuntimeError("영상 창이 응답하지 않습니다")
            if r.get("error"):
                raise RuntimeError(r["error"])
            if want in r:
                return r

    def close(self):
        try:
            if self.f:
                self._send("QUIT")
        except Exception:
            pass
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.terminate()
            except Exception:
                pass
        self.proc, self.f = None, None


GW = GoogleWindow()
