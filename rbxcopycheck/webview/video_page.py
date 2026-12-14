"""영상 대조 창 프로세스: 로컬 페이지 한 장을 띄우고 결과를 부모에게 돌려준다."""
import json
import os
import socket
import threading
import webbrowser

from ..video.youtube import youtube_search_url


def webview_video_main(port, token, cfg_b64):
    """영상 대조 창(별도 프로세스): 로컬 페이지 한 장 안에서 YouTube 공식 플레이어 2개를 나란히 재생한다"""
    import webview, base64, http.server
    from .video_html import VIDEO_HTML
    cfg = json.loads(base64.b64decode(cfg_b64).decode("utf-8"))
    page = VIDEO_HTML.replace("__CFG__", json.dumps(cfg, ensure_ascii=False).replace("</", "<\\/")).encode("utf-8")

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(page))); self.end_headers(); self.wfile.write(page)

        def log_message(self, *a):
            pass
    srv = http.server.HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        s = socket.create_connection(("127.0.0.1", port), timeout=20)
        f = s.makefile("rw", encoding="utf-8", newline="\n")
        f.write(token + "\n"); f.flush()
    except OSError:
        return
    box = {}

    class Api:
        def done(self, data):
            try:
                f.write(json.dumps({"evidence": json.loads(data) if data else None}, ensure_ascii=False) + "\n"); f.flush()
            except Exception:
                pass
            box["w"].destroy()

        def search(self, q):
            webbrowser.open(youtube_search_url(q))
    box["w"] = webview.create_window("영상 대조 (RbxCopyCheck)", f"http://127.0.0.1:{srv.server_address[1]}/",
                                     js_api=Api(), width=1280, height=900)
    webview.start()
    os._exit(0)
