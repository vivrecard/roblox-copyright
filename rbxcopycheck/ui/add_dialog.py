"""원작 추가 다이얼로그: 검색, 링크, 내장 브라우저."""
import re
import threading
import tkinter as tk
import urllib.parse
import webbrowser
from tkinter import simpledialog, ttk

from ..config import save_cfg
from ..net.http import fetch_page_text
from ..net.resolve import web_record_from_url
from ..net.roblox import is_roblox_game_url, roblox_from_url, roblox_search
from ..net.steam import STEAM_URL_RE, steam_details, steam_search
from ..net.websearch import google_search, web_search
from ..webview.browser import GW
from ..webview.support import webview_available


class AddDialog(tk.Toplevel):
    """원작 추가: Roblox 게임 검색 / Google 검색 / 링크 붙여넣기"""

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("원작 추가")
        self.geometry("760x640")
        self.transient(app)
        self.results = []
        self.mode = tk.StringVar(value="roblox")
        self.q = tk.StringVar()
        self.url = tk.StringVar()

        head = ttk.Frame(self); head.pack(fill="x", padx=10, pady=(10, 4))
        ttk.Radiobutton(head, text="Roblox 게임 검색", variable=self.mode, value="roblox").pack(side="left")
        ttk.Radiobutton(head, text="Steam 검색", variable=self.mode, value="steam").pack(side="left", padx=12)
        ttk.Radiobutton(head, text="웹 검색 (Google 창)", variable=self.mode, value="google").pack(side="left", padx=12)
        ttk.Button(head, text="Google 키 설정(선택)", command=self.google_setup).pack(side="right")

        row = ttk.Frame(self); row.pack(fill="x", padx=10, pady=4)
        ent = ttk.Entry(row, textvariable=self.q); ent.pack(side="left", fill="x", expand=True)
        ent.bind("<Return>", lambda e: self.search()); ent.focus_set()
        self.btn_search = ttk.Button(row, text="검색", command=self.search)
        self.btn_search.pack(side="left", padx=(6, 0))

        self.lb = tk.Listbox(self, height=10, exportselection=False)
        self.lb.pack(fill="both", expand=True, padx=10, pady=4)
        self.lb.bind("<<ListboxSelect>>", self.on_select)
        self.detail = tk.Text(self, height=8, wrap="word")
        self.detail.pack(fill="x", padx=10, pady=4)
        self.btn_add = ttk.Button(self, text="선택한 게임을 원작으로 추가", command=self.add_selected)
        self.btn_add.pack(padx=10, pady=4)

        ub = ttk.LabelFrame(self, text="링크로 추가 (Roblox 게임 주소 또는 공략, 위키 페이지 주소)")
        ub.pack(fill="x", padx=10, pady=6)
        ttk.Entry(ub, textvariable=self.url).pack(side="left", fill="x", expand=True, padx=6, pady=6)
        ttk.Button(ub, text="링크로 추가", command=self.add_url).pack(side="left", padx=6)

        gb = ttk.LabelFrame(self, text="Google 창 (프로그램 내 브라우저)")
        gb.pack(fill="x", padx=10, pady=4)
        ttk.Button(gb, text="현재 보던 페이지를 원작으로 추가", command=self.add_current).pack(side="left", padx=6, pady=6)
        ttk.Button(gb, text="Google 창 닫기", command=GW.close).pack(side="left")

        bottom = ttk.Frame(self); bottom.pack(fill="x", padx=10, pady=(0, 8))
        ttk.Button(bottom, text="내 파일(.rbxlx)로 추가 - 고급", command=self._add_file).pack(side="left")
        self.msg = ttk.Label(self, text="원작 이름을 검색해 보세요.", wraplength=720, foreground="gray")
        self.msg.pack(fill="x", padx=10, pady=(0, 8))

    def _add_file(self):
        self.app.add_original_file()

    def _show_detail(self, rec):
        self.detail.delete("1.0", "end")
        if rec:
            self.detail.insert("end", f"{rec.get('name')}\n제작자: {rec.get('creator') or '-'}   장르: "
                               f"{rec.get('genre') or '-'}\n{rec.get('url') or ''}\n\n{rec.get('description') or ''}")

    def google_setup(self):
        webbrowser.open("https://programmablesearchengine.google.com/")
        key = simpledialog.askstring("Google 검색 설정", "Google API 키를 입력하세요.\n(무료: 하루 100회 검색. "
                                     "열린 페이지에서 검색엔진을 만들고, Google Cloud에서 Custom Search API 키를 발급)",
                                     show="*", parent=self)
        if not key:
            return
        cx = simpledialog.askstring("Google 검색 설정", "검색엔진 ID(cx)를 입력하세요.", parent=self)
        if cx:
            self.app.cfg["google_key"], self.app.cfg["google_cx"] = key.strip(), cx.strip()
            save_cfg(self.app.cfg)
            self.msg.config(text="Google 키를 저장했습니다. 이제 웹 검색은 Google로 동작합니다.")

    def search(self):
        q = self.q.get().strip()
        if not q:
            return
        mode = self.mode.get()
        if mode == "google" and webview_available():
            self._open_google(q)
            return
        self.btn_search.state(["disabled"])
        self.msg.config(text="검색 중...")
        threading.Thread(target=self._search_worker, args=(mode, q), daemon=True).start()

    def _open_google(self, q):
        wq = q if re.search(r"roblox|로블록스", q, re.I) else q + " roblox"
        try:
            GW.open("https://www.google.com/search?" + urllib.parse.urlencode({"q": wq, "hl": "ko"}))
        except Exception as e:
            self._google_fallback(q, f"Google 창을 열지 못했습니다: {e}")
            return
        self.msg.config(text="Google 창을 열었습니다. 검색 결과에서 원하는 게임 페이지(Roblox, Steam, 위키 등)를 연 뒤 "
                             "'현재 보던 페이지를 원작으로 추가'를 누르세요.")
        self.after(5000, lambda: None if GW.alive() else self._google_fallback(
            q, "내장 브라우저를 열지 못했습니다 (Windows는 Microsoft Edge WebView2 런타임이 필요해요)"))

    def _google_fallback(self, q, why):
        self.msg.config(text=f"{why}\nDuckDuckGo로 대신 검색합니다...")
        self.btn_search.state(["disabled"])
        threading.Thread(target=self._search_worker, args=("google", q), daemon=True).start()

    def add_current(self):
        self._run(self._from_window, None)

    @staticmethod
    def _from_window(_):
        info = GW.current()
        url = info.get("url") or ""
        if re.search(r"https?://(www\.)?google\.[a-z.]+/search", url):
            raise ValueError("검색 결과 화면입니다. 결과에서 게임 페이지를 연 뒤 다시 눌러 주세요")
        if is_roblox_game_url(url) or STEAM_URL_RE.search(url):
            try:
                return web_record_from_url(url)
            except Exception:
                pass
        return {"kind": "web", "source": "web", "name": (info.get("title") or url)[:120],
                "description": re.sub(r"\s+", " ", info.get("text") or "")[:2000], "url": url}

    def _search_worker(self, mode, q):
        try:
            if mode == "roblox":
                res = roblox_search(q)
            elif mode == "steam":
                res = steam_search(q)
            else:
                wq = q if re.search(r"roblox|로블록스", q, re.I) else q + " roblox"
                g = self.app.cfg
                res = google_search(g, wq) if (g.get("google_key") and g.get("google_cx")) else web_search(wq)
            err = None
        except Exception as e:
            res, err = [], str(e)
        self.after(0, self._search_done, res, err)

    def _search_done(self, res, err):
        self.btn_search.state(["!disabled"])
        self.results = res
        self.lb.delete(0, "end")
        self._show_detail(None)
        for r in res:
            sub = f"  - {r.get('creator')}" if r.get("creator") else ""
            self.lb.insert("end", f"{r.get('name')}{sub}")
        if err:
            self.msg.config(text=f"검색 실패: {err}\n인터넷 연결을 확인하거나, 아래 '링크로 추가'를 써 보세요.")
        elif not res:
            self.msg.config(text="검색 결과가 없습니다. 다른 이름으로 검색해 보세요.")
        else:
            src = {"roblox": "Roblox", "steam": "Steam"}.get(self.mode.get()) or ("Google" if self.app.cfg.get("google_key") else "DuckDuckGo")
            self.msg.config(text=f"{src}에서 {len(res)}개 찾았습니다. 목록에서 골라 '원작으로 추가'를 누르세요.")

    def on_select(self, _e=None):
        sel = self.lb.curselection()
        if sel:
            self._show_detail(self.results[sel[0]])

    def add_selected(self):
        sel = self.lb.curselection()
        if not sel:
            self.msg.config(text="목록에서 게임을 먼저 선택하세요.")
            return
        self._run(self._enrich, self.results[sel[0]])

    def add_url(self):
        u = self.url.get().strip()
        if u:
            self._run(web_record_from_url, u)

    @staticmethod
    def _enrich(rec):
        if rec.get("source") == "steam":
            try:
                return steam_details(rec["appId"])
            except Exception:
                return rec
        if rec.get("source") not in ("google", "search"):
            return rec
        u = rec.get("url", "")
        if is_roblox_game_url(u):
            try:
                return roblox_from_url(u)
            except Exception:
                return rec
        try:
            _, text = fetch_page_text(u)
            rec = dict(rec, description=(rec.get("description", "") + "\n" + text)[:2000])
        except Exception:
            pass
        return rec

    def _run(self, fn, arg):
        self.msg.config(text="원작 정보를 가져오는 중...")

        def work():
            try:
                rec, err = fn(arg), None
            except Exception as e:
                rec, err = None, str(e)
            self.after(0, self._added, rec, err)
        threading.Thread(target=work, daemon=True).start()

    def _added(self, rec, err):
        if err or not rec:
            self.msg.config(text=f"추가 실패: {err}")
            return
        key = self.app.save_web_original(rec)
        self.msg.config(text=f"'{key}' 원작으로 추가했습니다. 계속 추가하거나 창을 닫으세요.")
