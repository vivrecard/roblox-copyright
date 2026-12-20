"""공개 게임 검사와 일괄 검사 다이얼로그."""
import threading
import tkinter as tk
import urllib.error
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from ..engine.fingerprint import fingerprint
from ..evidence.check import check_target
from ..evidence.facts import facts_lines
from ..evidence.strength import banner_for, strength
from ..net.roblox import is_roblox_game_url, roblox_from_url, roblox_search
from ..similarity.meta import orig_profile, same_game
from ..storage import load_db
from .report_dialog import ReportDialog
from .video_dialog import VideoCompareDialog


class BatchDialog(tk.Toplevel):
    """공개 게임 검사, 일괄 검사 (파일/링크/이름 목록/원작 이름으로 모방 게임 탐색)"""
    MAX_ITEMS = 50

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("공개 게임 검사, 일괄 검사")
        self.geometry("1000x820")
        self.queue, self.found, self.results = [], [], []
        self.q, self.extra = tk.StringVar(), tk.StringVar()
        self.n_var, self.orig_var = tk.IntVar(value=15), tk.StringVar()

        box1 = ttk.LabelFrame(self, text="① 검사할 게임 모으기")
        box1.pack(fill="x", padx=10, pady=(10, 4))
        r1 = ttk.Frame(box1); r1.pack(fill="x", padx=6, pady=4)
        e = ttk.Entry(r1, textvariable=self.q); e.pack(side="left", fill="x", expand=True)
        e.bind("<Return>", lambda _e: self.search_found())
        ttk.Button(r1, text="Roblox 게임 검색", command=self.search_found).pack(side="left", padx=6)
        self.lb_found = tk.Listbox(box1, height=5, selectmode="extended", exportselection=False)
        self.lb_found.pack(fill="x", padx=6)
        ttk.Button(box1, text="선택한 게임을 대기열에 추가", command=self.add_found).pack(anchor="w", padx=6, pady=4)
        r2 = ttk.Frame(box1); r2.pack(fill="x", padx=6, pady=2)
        ttk.Button(r2, text="링크, 이름 목록 붙여넣기…", command=self.paste_list).pack(side="left")
        ttk.Button(r2, text="파일 여러 개 추가…", command=self.add_files).pack(side="left", padx=6)
        ttk.Button(r2, text="폴더의 파일 모두 추가…", command=self.add_folder).pack(side="left")
        r3 = ttk.Frame(box1); r3.pack(fill="x", padx=6, pady=(4, 6))
        ttk.Label(r3, text="원작과 비슷한 게임 탐색:").pack(side="left")
        self.cb = ttk.Combobox(r3, textvariable=self.orig_var, width=26, postcommand=self._refresh_origs)
        self.cb.pack(side="left", padx=4)
        ttk.Entry(r3, textvariable=self.extra, width=16).pack(side="left")
        ttk.Label(r3, text="(추가 검색어)  상위").pack(side="left", padx=2)
        ttk.Spinbox(r3, from_=5, to=30, textvariable=self.n_var, width=4).pack(side="left")
        ttk.Button(r3, text="탐색해서 대기열에 추가", command=self.discover).pack(side="left", padx=6)

        box2 = ttk.LabelFrame(self, text="② 검사 대기열 (최대 50개)")
        box2.pack(fill="x", padx=10, pady=4)
        self.lb_q = tk.Listbox(box2, height=4, exportselection=False)
        self.lb_q.pack(side="left", fill="x", expand=True, padx=6, pady=6)
        ttk.Button(box2, text="비우기", command=self.clear).pack(side="left", padx=6)

        run = ttk.Frame(self); run.pack(fill="x", padx=10, pady=4)
        self.btn_run = ttk.Button(run, text="검사 시작", command=self.start)
        self.btn_run.pack(side="left")
        self.prog = ttk.Progressbar(run, length=260); self.prog.pack(side="left", padx=8)
        self.msg = ttk.Label(run, text="검사할 게임을 모아 보세요.", foreground="gray")
        self.msg.pack(side="left")

        box3 = ttk.LabelFrame(self, text="③ 결과 (의심도 높은 순)")
        box3.pack(fill="both", expand=True, padx=10, pady=4)
        cols = ("대상", "제작자", "가장 비슷한 원작", "의심도", "AI 추정", "판정", "방식")
        self.tree = ttk.Treeview(box3, columns=cols, show="headings", height=8)
        for c, w in zip(cols, (200, 110, 170, 60, 60, 70, 130)):
            self.tree.heading(c, text=c); self.tree.column(c, width=w, anchor="w")
        self.tree.pack(fill="x", padx=6, pady=6)
        self.tree.bind("<<TreeviewSelect>>", self.show_detail)
        self.detail = tk.Text(box3, wrap="word", height=10)
        self.detail.pack(fill="both", expand=True, padx=6)
        self.detail.tag_configure("red", foreground="#d00000", font=("Helvetica", 13, "bold"))
        self.detail.tag_configure("warn", foreground="#b45f00", font=("Helvetica", 12, "bold"))
        self.detail.tag_configure("head", font=("Helvetica", 11, "bold"))
        self.tree.tag_configure("high", foreground="#d00000")
        bb = ttk.Frame(box3); bb.pack(anchor="e", padx=6, pady=6)
        ttk.Button(bb, text="영상 대조…", command=self.play).pack(side="left", padx=4)
        ttk.Button(bb, text="선택 항목 제보 준비…", command=self.report).pack(side="left", padx=4)

    # ---- 모으기
    def _say(self, t):
        self.msg.config(text=t)

    def _refresh_origs(self):
        self.cb["values"] = sorted(load_db())

    @staticmethod
    def _key(item):
        if item["type"] == "file":
            return item["path"]
        r = item["rec"]
        return r.get("universeId") or r.get("url") or r.get("name")

    def _enqueue(self, item):
        if len(self.queue) >= self.MAX_ITEMS:
            self._say(f"대기열은 최대 {self.MAX_ITEMS}개입니다 (서버 보호를 위한 제한)")
            return False
        if any(self._key(x) == self._key(item) for x in self.queue):
            return False
        self.queue.append(item)
        self.lb_q.insert("end", ("[파일] " if item["type"] == "file" else "[Roblox] ") + item["label"])
        return True

    def _enqueue_all(self, items, cut=0):
        """(넣은 수, 안내 문구). 자리가 없어 빠진 수를 알린다. 이미 있는 항목은 빠진 것으로 세지 않는다"""
        have = {self._key(x) for x in self.queue}
        new = list({self._key(x): x for x in items if self._key(x) not in have}.values())
        n = sum(self._enqueue(x) for x in new)
        cut += len(new) - n
        return n, f" (최대 {self.MAX_ITEMS}개라 {cut}개는 넣지 못했습니다)" if cut else ""

    def clear(self):
        self.queue.clear(); self.lb_q.delete(0, "end")

    def _bg(self, fn, done):
        def work():
            try:
                r, err = fn(), None
            except urllib.error.HTTPError as e:
                r, err = None, ("요청이 너무 많아 잠시 제한됐습니다(429). 잠시 후 다시 시도하세요" if e.code == 429 else f"HTTP {e.code}")
            except Exception as e:
                r, err = None, str(e)
            self.after(0, done, r, err)
        threading.Thread(target=work, daemon=True).start()

    def search_found(self):
        q = self.q.get().strip()
        if q:
            self._say("검색 중...")
            self._bg(lambda: roblox_search(q), self._found_done)

    def _found_done(self, res, err):
        self.found = res or []
        self.lb_found.delete(0, "end")
        for r in self.found:
            self.lb_found.insert("end", f"{r['name']}  - {r.get('creator') or ''}")
        self._say(f"검색 실패: {err}" if err else f"{len(self.found)}개 찾았습니다")

    def add_found(self):
        n, left = self._enqueue_all([{"type": "web", "rec": self.found[i], "label": self.found[i]["name"]}
                                     for i in self.lb_found.curselection()])
        self._say(f"{n}개를 대기열에 추가했습니다 (총 {len(self.queue)}개){left}")

    def paste_list(self):
        w = tk.Toplevel(self); w.title("링크, 이름 목록"); w.geometry("520x360"); w.transient(self)
        ttk.Label(w, text="한 줄에 하나씩: roblox.com/games/... 링크 또는 게임 이름").pack(anchor="w", padx=8, pady=6)
        t = tk.Text(w, height=12); t.pack(fill="both", expand=True, padx=8)

        def go():
            lines = [l.strip() for l in t.get("1.0", "end").splitlines() if l.strip()]
            cut, lines = max(0, len(lines) - self.MAX_ITEMS), lines[:self.MAX_ITEMS]
            w.destroy()
            self._say(f"{len(lines)}개 확인 중...")
            self._bg(lambda: self._resolve(lines), lambda res, err: self._resolved(res, err, cut))
        ttk.Button(w, text="추가", command=go).pack(pady=8)

    @staticmethod
    def _resolve(lines):
        out, fails = [], 0
        for l in lines:
            try:
                if is_roblox_game_url(l):
                    out.append(roblox_from_url(l))
                else:
                    hit = roblox_search(l, 1)
                    if hit:
                        out.append(hit[0])
                    else:
                        fails += 1
            except urllib.error.HTTPError:
                raise
            except Exception:
                fails += 1
        return out, fails

    def _resolved(self, res, err, cut=0):
        if err:
            self._say(f"실패: {err}")
            return
        recs, fails = res
        n, left = self._enqueue_all([{"type": "web", "rec": r, "label": r["name"]} for r in recs], cut)
        self._say(f"{n}개 추가" + (f", {fails}개는 찾지 못했습니다" if fails else "") + left)

    def _enqueue_files(self, paths):
        _, left = self._enqueue_all([{"type": "file", "path": p, "label": Path(p).name} for p in paths])
        self._say(f"대기열 {len(self.queue)}개{left}")

    def add_files(self):
        self._enqueue_files(filedialog.askopenfilenames(parent=self, filetypes=[("Roblox XML", "*.rbxlx *.rbxmx")]))

    def add_folder(self):
        d = filedialog.askdirectory(parent=self)
        if d:
            self._enqueue_files(str(f) for f in sorted(list(Path(d).rglob("*.rbxlx")) + list(Path(d).rglob("*.rbxmx"))))

    def discover(self):
        name = self.orig_var.get().strip()
        db = load_db()
        if name not in db:
            self._say("먼저 원작을 선택하세요 (원작 목록에서)")
            return
        try:
            count = int(self.n_var.get())
        except (tk.TclError, ValueError):   # 칸을 비웠거나 숫자가 아닌 값을 넣은 경우
            count = 15
        orig, n = db[name], max(5, min(30, count))
        q = (orig_profile(name, orig)[0] + " " + self.extra.get()).strip()
        self._say(f"'{q}'로 Roblox에서 비슷한 게임 탐색 중... (이름이 비슷한 게임 위주로 찾아요)")
        self._bg(lambda: [r for r in roblox_search(q, n) if not same_game(r, orig)], self._disc_done)

    def _disc_done(self, res, err):
        if err:
            self._say(f"탐색 실패: {err}")
            return
        n, left = self._enqueue_all([{"type": "web", "rec": r, "label": r["name"]} for r in res])
        self._say(f"{n}개를 대기열에 추가했습니다 (총 {len(self.queue)}개){left}")

    # ---- 검사
    def start(self):
        db = load_db()
        if not self.queue:
            self._say("대기열이 비어 있습니다")
            return
        if not db:
            self._say("원작이 없습니다. 메인 창에서 '원작 추가 (검색)'로 먼저 추가하세요")
            return
        self.app._save_settings()
        cfg = self.app._cfg_snapshot()
        use_ai = self.app.use_ai.get()
        items = list(self.queue)
        self.btn_run.state(["disabled"]); self.prog.config(maximum=len(items), value=0)
        self._clear_results()
        threading.Thread(target=self._run, args=(items, db, cfg, use_ai), daemon=True).start()

    def _clear_results(self):
        self.results = []
        self.tree.delete(*self.tree.get_children()); self.detail.delete("1.0", "end")

    def _run(self, items, db, cfg, use_ai):
        results, note = [], ""
        ai_min = 0.0 if len(items) == 1 else 0.4
        for i, item in enumerate(items, 1):
            self.after(0, lambda i=i, n=item["label"]: (self.prog.config(value=i - 1), self._say(f"{i}/{len(items)} 검사 중: {n}")))
            try:
                t = fingerprint(item["path"]) if item["type"] == "file" else item["rec"]
                out = check_target(t, db, cfg if use_ai else None, ai_min)
            except urllib.error.HTTPError as e:
                if e.code == 429:   # 서버가 막았으면 남은 항목은 보내지 않는다
                    note = f" ({i}번째에서 요청 제한으로 중단, 잠시 후 다시 시도하세요)"
                    break
                results.append({"label": item["label"], "type": item["type"], "error": f"HTTP {e.code}",
                                "rows": [], "score": 0.0})
                continue
            except Exception as e:
                results.append({"label": item["label"], "type": item["type"], "error": str(e), "rows": [], "score": 0.0})
                continue
            top = out["rows"][0] if out["rows"] else None
            results.append({"label": item["label"], "type": item["type"], "target": t,
                            "creator": t.get("creator", "") if item["type"] == "web" else "",
                            "rows": out["rows"], "skipped": out["skipped"], "ai": out["ai"], "ai_est": out["ai_est"], "facts": out["facts"],
                            "facts_orig": out.get("facts_orig"),
                            "orig": db.get(top["orig"]) if top else None, "score": top["score"] if top else 0.0})
        self.after(0, self._done, results, note)

    def _row_values(self, r):
        if r.get("error"):
            return (r["label"], "", "-", "-", "-", "오류", r["error"][:30]), ()
        if not r["rows"]:
            return (r["label"], r.get("creator", ""), "-", "-", "-", "제외", "; ".join(r["skipped"])[:30]), ()
        top = r["rows"][0]
        lvl, _ = strength(r)
        name = {"high": "카피 의심 높음" if r["type"] == "web" else "유사 요소 많음", "mid": "의심", "low": "낮음"}[lvl]
        ai = f"{r['ai_est']}%" if r.get("ai_est") is not None else "-"
        return ((r["label"], r.get("creator", ""), top["orig"], f"{r['score']*100:.0f}%", ai, name, top["mode"]),
                ("high",) if lvl == "high" else ())

    def _done(self, results, note):
        self.btn_run.state(["!disabled"])
        self.results = sorted(results, key=lambda r: -r["score"])
        self.prog.config(value=len(self.results))
        for idx, r in enumerate(self.results):
            vals, tags = self._row_values(r)
            self.tree.insert("", "end", iid=str(idx), values=vals, tags=tags)
        self._say(f"검사 완료: {len(self.results)}개{note}. 항목을 누르면 근거가 표시됩니다.")

    def _render(self, r):
        d = self.detail
        d.delete("1.0", "end")
        d.insert("end", f"대상: {r['label']}\n\n")
        if r.get("error"):
            d.insert("end", "오류: " + r["error"] + "\n")
            return
        if not r.get("rows"):
            d.insert("end", "비교할 원작이 없습니다 (제외: " + ", ".join(r.get("skipped", [])) + ")\n")
            return
        top = r["rows"][0]
        for text, tag in banner_for(r, top["orig"]):
            d.insert("end", text + "\n\n", tag)
        fl = facts_lines(r)
        d.insert("end", f"[확인된 사실 - 원작 '{r.get('facts_orig') or top['orig']}' 기준]\n", "head")
        d.insert("end", ("\n".join(fl) if fl else "• 객관적으로 확인된 일치 요소가 없습니다") + "\n\n")
        d.insert("end", "[자동 점수 - 추정]\n", "head")
        pct = lambda v: "-" if v is None else f"{v:.0%}"
        for row in r["rows"][:3]:
            x = row["res"]
            if row["mode"].startswith("코드"):
                d.insert("end", f"■ {row['orig']}: {row['score']*100:.0f}% (코드 {pct(x['code'])}, 구조 {pct(x['structure'])}, 에셋 {pct(x['assets'])})\n")
            else:
                d.insert("end", f"■ {row['orig']}: {row['score']*100:.0f}% (이름 {x['name']:.0%}, 설명 {pct(x.get('desc'))}) - 공개 정보만 비교\n")
        if r.get("skipped"):
            d.insert("end", "제외: " + ", ".join(r["skipped"]) + "\n")
        if r.get("ai"):
            d.insert("end", "\n[AI 검수 - 추정]\n" + r["ai"] + "\n")
        d.insert("end", "\n※ 자동 수치는 참고 지표입니다. 두 게임의 게임플레이 영상을 직접 보고 확인하세요 ('영상 대조…').")

    def show_detail(self, _e=None):
        sel = self.tree.selection()
        if sel:
            self._render(self.results[int(sel[0])])

    def _selected(self):
        sel = self.tree.selection()
        if not sel:
            self._say("결과에서 항목을 먼저 선택하세요")
            return None
        return self.results[int(sel[0])]

    def play(self):
        r = self._selected()
        if r is None:
            return
        if not r.get("rows") or not r.get("orig"):
            messagebox.showinfo("안내", "비교할 원작이 있는 항목만 영상 대조를 할 수 있어요.", parent=self)
            return
        VideoCompareDialog(self.app, r, on_apply=lambda: self._refresh(r))

    def _refresh(self, r):
        if not self.winfo_exists():
            return
        # 영상 창을 열어 둔 사이 다시 검사하면 순서가 바뀌므로 번호가 아니라 항목 자체로 찾는다
        idx = next((i for i, x in enumerate(self.results) if x is r), None)
        if idx is None:
            self._say("다시 검사하기 전의 결과라 영상 근거를 반영하지 않았습니다. 새 결과에서 영상 대조를 다시 해 주세요")
            return
        vals, tags = self._row_values(r)
        self.tree.item(str(idx), values=vals, tags=tags)
        self._render(r)

    def report(self):
        r = self._selected()
        if r is None:
            return
        if r.get("type") != "web" or not r.get("rows") or not r.get("orig"):
            messagebox.showinfo("안내", "제보는 이미 공개된 Roblox 게임(검색, 링크로 추가한 게임)에만 쓸 수 있어요.", parent=self)
            return
        ReportDialog(self.app, r)
