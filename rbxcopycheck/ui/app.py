"""메인 창: 원작 목록, 파일 검사, AI 설정, 결과 표시."""
import json
import re
import threading
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

from ..ai.client import ai_ready
from ..ai.ollama import DEFAULT_LOCAL_MODEL, LOCAL_MODELS, has_model, ollama_models, ollama_pull, start_ollama
from ..ai.prompts import ai_cross_check, ai_identify
from ..config import APP_NAME, APP_VERSION, DB_DIR, load_cfg, save_cfg
from ..engine.compare import compare, verdict
from ..engine.fingerprint import fingerprint
from ..evidence.candidates import find_candidates
from ..evidence.facts import facts_lines, file_facts
from ..evidence.strength import banner_for
from ..storage import load_db, original_key, split_db
from ..webview.browser import GW
from .add_dialog import AddDialog
from .batch_dialog import BatchDialog


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"{APP_NAME} v{APP_VERSION}")
        self.geometry("920x640")
        self.minsize(760, 520)
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.cfg = load_cfg()
        self._keys = []
        self._build()
        self.refresh_list()
        self.after(300, self.refresh_ai_state)

    def _on_close(self):
        GW.close()
        self.destroy()

    def _build(self):
        pad = {"padx": 8, "pady": 6}
        left = ttk.LabelFrame(self, text="① 원작 게임 목록")
        left.pack(side="left", fill="y", **pad)
        self.listbox = tk.Listbox(left, width=30, height=20, exportselection=False)
        self.listbox.pack(fill="y", expand=True, padx=6, pady=6)
        ttk.Button(left, text="원작 추가 (검색)", command=self.add_original).pack(fill="x", padx=6, pady=2)
        ttk.Button(left, text="선택 삭제", command=self.del_original).pack(fill="x", padx=6, pady=(2, 8))

        right = ttk.Frame(self)
        right.pack(side="left", fill="both", expand=True, **pad)

        top = ttk.LabelFrame(right, text="② 검사할 게임 파일 업로드")
        top.pack(fill="x")
        row = ttk.Frame(top); row.pack(fill="x", padx=6, pady=6)
        self.btn_scan = ttk.Button(row, text="파일 선택 & 검사 시작", command=self.pick_and_scan)
        self.btn_scan.pack(side="left")
        ttk.Button(row, text="공개 게임, 일괄 검사 / 제보", command=lambda: BatchDialog(self)).pack(side="left", padx=8)
        self.use_ai = tk.BooleanVar(value=self.cfg.get("use_ai", True))
        self.backend = tk.StringVar(value=self.cfg.get("backend", "local"))
        self.model = tk.StringVar(value=self.cfg.get("local_model", DEFAULT_LOCAL_MODEL))
        aibox = ttk.LabelFrame(top, text="AI 설정")
        aibox.pack(fill="x", padx=6, pady=(0, 6))
        r1 = ttk.Frame(aibox); r1.pack(fill="x", padx=6, pady=4)
        ttk.Checkbutton(r1, text="AI 대조 사용", variable=self.use_ai).pack(side="left")
        ttk.Radiobutton(r1, text="내장 로컬 AI (무료, 오프라인)", variable=self.backend,
                        value="local").pack(side="left", padx=10)
        ttk.Radiobutton(r1, text="Claude API", variable=self.backend, value="claude").pack(side="left")
        r2 = ttk.Frame(aibox); r2.pack(fill="x", padx=6, pady=(0, 4))
        ttk.Label(r2, text="로컬 모델:").pack(side="left")
        ttk.Combobox(r2, textvariable=self.model, values=LOCAL_MODELS, width=22).pack(side="left", padx=4)
        self.btn_setup = ttk.Button(r2, text="AI 준비 / 설치", command=self.setup_ai)
        self.btn_setup.pack(side="left", padx=4)
        ttk.Button(r2, text="Claude API 키", command=self.set_key).pack(side="left", padx=4)
        self.ai_state = ttk.Label(aibox, text="로컬 AI 상태 확인 중...", foreground="gray")
        self.ai_state.pack(anchor="w", padx=8, pady=(0, 4))
        self.dl = ttk.Progressbar(aibox, maximum=100)

        res = ttk.LabelFrame(right, text="③ 결과")
        res.pack(fill="both", expand=True, pady=(8, 0))
        self.pct = ttk.Label(res, text="--%", font=("Helvetica", 40, "bold"))
        self.pct.pack(pady=(8, 0))
        self.verd = ttk.Label(res, text="파일을 업로드하면 복제율이 표시됩니다", font=("Helvetica", 12))
        self.verd.pack()
        self.ai_lbl = ttk.Label(res, text="", font=("Helvetica", 13, "bold"))
        self.ai_lbl.pack()
        self.bar = ttk.Progressbar(res, maximum=100, length=400)
        self.bar.pack(pady=6)
        self.out = tk.Text(res, wrap="word", height=14)
        self.out.pack(fill="both", expand=True, padx=6, pady=6)
        self.out.tag_configure("red", foreground="#d00000", font=("Helvetica", 13, "bold"))
        self.out.tag_configure("warn", foreground="#b45f00", font=("Helvetica", 12, "bold"))
        self.out.tag_configure("head", font=("Helvetica", 11, "bold"))
        self.status = ttk.Label(self, text="자동 분석은 참고 지표입니다. 최종 판단은 사람이 확인하세요.",
                                relief="sunken", anchor="w")
        # 왼쪽 목록과 오른쪽 영역보다 먼저 자리를 잡아야 창 전체 너비를 쓴다. 나중에 배치하면 남은 좁은 칸에 들어가 잘린다
        self.status.pack(side="bottom", fill="x", before=left)

    # ---- 원작 관리
    def refresh_list(self):
        self.listbox.delete(0, "end")
        self._keys = []
        for n, o in sorted(load_db().items()):
            tag = "[파일]" if "scripts" in o else {"roblox": "[Roblox]", "steam": "[Steam]"}.get(o.get("source"), "[웹]")
            self._keys.append(n)
            self.listbox.insert("end", f"{tag} {n}")

    def add_original(self):
        AddDialog(self)

    def save_web_original(self, rec):
        key = original_key(rec, load_db())
        DB_DIR.mkdir(parents=True, exist_ok=True)
        (DB_DIR / f"{key}.json").write_text(json.dumps(rec), encoding="utf-8")
        self.refresh_list()
        self.status.config(text=f"원작 '{key}' 추가 완료 (공개 정보 기반)")
        return key

    def add_original_file(self):
        f = filedialog.askopenfilename(title="원작 게임 파일 선택",
                                       filetypes=[("Roblox XML", "*.rbxlx *.rbxmx"), ("모든 파일", "*.*")])
        if not f:
            return
        name = simpledialog.askstring("원작 이름", "이 원작의 이름을 입력하세요:",
                                      initialvalue=Path(f).stem, parent=self)
        if name is None:
            return
        name = re.sub(r'[\\/:*?"<>|\r\n\t]', "_", name.strip()).strip(" .")
        if not name:
            # 공백만 넣으면 '.json' 파일이 생겨 목록에 빈 줄로 보이고 지울 수도 없었다
            messagebox.showerror("이름 필요", "원작 이름을 한 글자 이상 입력하세요.", parent=self)
            return
        if (DB_DIR / f"{name}.json").exists() and not messagebox.askyesno(
                "덮어쓰기", f"'{name}' 원작이 이미 있습니다. 덮어쓸까요?", parent=self):
            return
        try:
            fp = fingerprint(f)
        except Exception as e:
            messagebox.showerror("오류", str(e)); return
        DB_DIR.mkdir(parents=True, exist_ok=True)
        (DB_DIR / f"{name}.json").write_text(json.dumps(fp))
        self.refresh_list()
        self.status.config(text=f"원작 '{name}' 등록 완료 (스크립트 {len(fp['scripts'])}개)")

    def del_original(self):
        sel = self.listbox.curselection()
        if not sel:
            return
        name = self._keys[sel[0]]
        if messagebox.askyesno("삭제", f"'{name}' 을(를) 삭제할까요?"):
            (DB_DIR / f"{name}.json").unlink(missing_ok=True)
            self.refresh_list()

    def set_key(self):
        k = simpledialog.askstring("API 키", "Anthropic API 키를 입력하세요.\n(이 컴퓨터에만 저장됩니다)",
                                   show="*", parent=self)
        if k is not None:
            self.cfg["api_key"] = k.strip()
            save_cfg(self.cfg)
            if k.strip():
                self.backend.set("claude")
                self.use_ai.set(True)
                self._save_settings()

    # ---- AI 설정 / 내장 로컬 AI
    def _save_settings(self):
        self.cfg.update(use_ai=self.use_ai.get(), backend=self.backend.get(),
                        local_model=self.model.get().strip() or DEFAULT_LOCAL_MODEL)
        save_cfg(self.cfg)

    def _cfg_snapshot(self):
        return {"backend": self.backend.get(),
                "local_model": self.model.get().strip() or DEFAULT_LOCAL_MODEL,
                "api_key": self.cfg.get("api_key", "")}

    def refresh_ai_state(self):
        model = self.model.get().strip() or DEFAULT_LOCAL_MODEL

        def work():
            inst = ollama_models()
            if inst is None:
                txt = "로컬 AI: 꺼져 있음 - 'AI 준비 / 설치'를 눌러 시작하세요"
            elif has_model(inst, model):
                txt = f"로컬 AI: 준비 완료 ✓ ({model})"
            else:
                txt = f"로컬 AI 엔진은 켜져 있지만 모델({model})이 없습니다 - 'AI 준비 / 설치'를 누르세요"
            self.after(0, lambda: self.ai_state.config(text=txt))
        threading.Thread(target=work, daemon=True).start()

    def setup_ai(self):
        self._save_settings()
        self.btn_setup.state(["disabled"])
        model = self.model.get().strip() or DEFAULT_LOCAL_MODEL
        threading.Thread(target=self._setup_worker, args=(model,), daemon=True).start()

    def _setup_worker(self, model):
        try:
            inst = ollama_models()
            if inst is None:
                self.after(0, lambda: self.ai_state.config(text="로컬 AI 엔진을 시작하는 중..."))
                if not start_ollama():
                    self.after(0, self._need_install)
                    return
                inst = ollama_models() or []
            if not has_model(inst, model):
                self.after(0, lambda: self.dl.pack(fill="x", padx=8, pady=(0, 6)))
                ollama_pull(model, lambda st, d, t: self.after(0, self._on_progress, st, d, t))
            self.after(0, self._setup_done, f"로컬 AI: 준비 완료 ✓ ({model})")
        except Exception as e:
            self.after(0, self._setup_done, f"로컬 AI 준비 실패: {e}")

    def _on_progress(self, st, done, total):
        if done and total:
            pct = done * 100 / total
            self.dl["value"] = pct
            self.ai_state.config(text=f"AI 모델 내려받는 중... {pct:.0f}%  (처음 한 번만, 용량이 커서 시간이 걸립니다)")
        else:
            self.ai_state.config(text=f"AI 준비 중: {st}")

    def _setup_done(self, text):
        self.dl.pack_forget()
        self.ai_state.config(text=text)
        self.btn_setup.state(["!disabled"])

    def _need_install(self):
        self._setup_done("로컬 AI 엔진(Ollama)이 설치되어 있지 않습니다")
        if messagebox.askyesno("로컬 AI 엔진 필요",
                               "내장 로컬 AI를 구동하려면 무료 AI 엔진(Ollama)을 1회 설치해야 합니다.\n"
                               "다운로드 페이지를 열까요?\n\n설치 후 'AI 준비 / 설치'를 다시 눌러 주세요."):
            webbrowser.open("https://ollama.com/download")

    # ---- 검사
    def pick_and_scan(self):
        if not load_db() and not self.use_ai.get():
            messagebox.showinfo("안내", "왼쪽 '원작 추가'로 원작을 검색해 추가하거나,\n"
                                "'AI 대조 사용'을 켜서 AI가 비슷한 게임을 찾게 하세요.")
            return
        self._save_settings()
        f = filedialog.askopenfilename(title="검사할 게임 파일",
                                       filetypes=[("Roblox XML", "*.rbxlx *.rbxmx"), ("모든 파일", "*.*")])
        if not f:
            return
        self.btn_scan.state(["disabled"])
        self.status.config(text="분석 중...")
        self.out.delete("1.0", "end")
        self._clear_result("분석 중...")
        threading.Thread(target=self._worker, args=(f, self.use_ai.get(), self._cfg_snapshot()), daemon=True).start()

    def _worker(self, path, use_ai, cfg):
        try:
            sub = fingerprint(path)
            files, webs = split_db(load_db())
            results = sorted(((compare(sub, o), n) for n, o in files.items()),
                             key=lambda x: -x[0]["score"])
            cross = ident = notice = None
            if use_ai:
                ok, why = ai_ready(cfg)
                if not ok:
                    notice = why
                else:
                    notes = []
                    say = lambda t: self.after(0, lambda: self.status.config(text=t))
                    if results or webs:
                        say("AI가 원작과 대조하는 중... (로컬 AI는 PC 사양에 따라 몇 분 걸릴 수 있어요)")
                        cross = ai_cross_check(cfg, sub, results, webs)
                    say("Roblox에서 비슷한 게임을 검색하는 중...")
                    cands, state = find_candidates(sub)
                    if cands:
                        say("AI가 검색된 후보와 대조하는 중...")
                        ident = ai_identify(cfg, sub, cands)
                    elif state == "error":
                        notes.append("Roblox 검색에 접속하지 못해 '알려진 게임 식별'을 건너뛰었습니다. 인터넷 연결을 확인하세요.")
                    elif state == "noquery":
                        notes.append("파일명, 화면 문구에서 검색어로 쓸 만한 이름을 찾지 못해 '알려진 게임 식별'을 건너뛰었습니다. "
                                     "(파일명을 게임 이름으로 바꾸면 정확해져요)")
                    else:
                        notes.append("Roblox 검색에서 비슷한 게임 후보를 찾지 못했습니다.")
                    notice = "\n".join(notes) or None
            item = None
            if results:
                top_res, top_name = results[0]
                item = {"type": "file", "rows": [{"orig": top_name, "score": top_res["score"], "mode": "코드, 구조, 에셋", "res": top_res}],
                        "facts": file_facts(sub, files[top_name])}
            self.after(0, self._show, sub, results, cross, ident, notice, webs, item)
        except Exception as e:
            self.after(0, self._fail, str(e))

    def _clear_result(self, why):
        """이전 검사 결과를 지운다. 오류가 나도 직전 파일의 숫자가 남아 있으면 이번 결과로 오해한다"""
        self.pct.config(text="--%")
        self.verd.config(text=why)
        self.bar["value"] = 0
        self.ai_lbl.config(text="")

    def _fail(self, msg):
        self.btn_scan.state(["!disabled"])
        self.status.config(text="오류")
        self._clear_result("분석하지 못했습니다. 오류 내용을 확인하고 다른 파일을 선택하세요")
        messagebox.showerror("오류", msg)

    def _show(self, sub, results, cross, ident, notice=None, webs=None, item=None):
        self.btn_scan.state(["!disabled"])
        fmt = lambda v: "-" if v is None else f"{v:.0%}"
        lines = [f"검사 파일: {sub['file']}  (스크립트 {len(sub['scripts'])}개, 에셋 {len(sub['assets'])}개)\n"]
        if results:
            top, top_name = results[0]
            pct = top["score"] * 100
            self.pct.config(text=f"{pct:.1f}%")
            self.verd.config(text=f"가장 유사한 원작: {top_name}  |  판정: {verdict(pct)}")
            self.bar["value"] = pct
            for res, name in results:
                lines.append(f"■ 원작(파일) '{name}': 복제율 {res['score']*100:.1f}%")
                lines.append(f"   코드 {fmt(res['code'])} / 구조 {fmt(res['structure'])} / 에셋 {fmt(res['assets'])}")
                for sim, s, o in res["pairs"][:3]:
                    lines.append(f"   - {s['path']}  ≈  {o['path']}  ({sim:.0%})")
                lines.append("")
        else:
            self.pct.config(text="--%")
            self.verd.config(text="공개 정보만 있는 원작이라 규칙 기반 복제율은 계산할 수 없습니다 - AI 추정을 참고하세요"
                             if webs else "등록된 파일 원작이 없어 규칙 기반 분석은 생략했습니다")
            self.bar["value"] = 0
        if webs:
            lines.append("■ 공개 정보 원작 (이름, 설명만 있어 코드 비교 불가): " + ", ".join(webs) + "\n")
        est = None
        if cross:
            m = re.search(r"AI_ESTIMATE:\s*(\d{1,3})", cross)
            if m:
                est = min(100, int(m.group(1)))
                cross = re.sub(r"AI_ESTIMATE:[^\n]*\n?", "", cross, count=1).strip()
            lines.append("[AI 원작 대조]\n" + cross + "\n")
        self.ai_lbl.config(text=f"AI 추정 복제율: {est}%" if est is not None else "")
        if ident:
            lines.append("[AI 알려진 게임 식별 - Roblox 검색 후보 기반 추정이며 확인된 사실이 아닙니다]\n" + ident)
        if notice:
            lines.append("\n[AI 안내]\n" + notice)
        if item:
            top_name = item["rows"][0]["orig"]
            for text, tag in banner_for(item, top_name):
                self.out.insert("end", text + "\n\n", tag)
            fl = facts_lines(item)
            if fl:
                self.out.insert("end", f"[확인된 사실 - 원작 '{top_name}' 기준]\n", "head")
                self.out.insert("end", "\n".join(fl) + "\n\n")
        self.out.insert("end", "\n".join(lines))
        self.status.config(text="검사 완료")
