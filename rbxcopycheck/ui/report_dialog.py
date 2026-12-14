"""제보 준비 다이얼로그."""
import tkinter as tk
import urllib.parse
import webbrowser
from pathlib import Path
from tkinter import filedialog, ttk

from ..evidence.strength import strength
from ..report.drafts import REPORT_MIN_SCORE, ROBLOX_COPYRIGHT_MAIL, ROBLOX_IP_PLATFORM, build_report


class ReportDialog(tk.Toplevel):
    """제보 초안 작성기 - 자동 제출 없음. 사용자가 직접 확인, 수정, 전송"""

    def __init__(self, app, item):
        super().__init__(app)
        self.app, self.item = app, item
        self.title("제보 준비")
        self.geometry("820x760")
        self.transient(app)
        top = item["rows"][0]
        t = item["target"]
        self.role = tk.StringVar(value="third")
        self.ok = tk.BooleanVar(value=False)
        info = (f"대상: {t.get('name')}  ({t.get('url') or '-'})\n"
                f"원작: {top['orig']}  |  자동 의심도 {top['score']*100:.0f}%"
                + (f"  |  AI 추정 {item['ai_est']}%" if item.get("ai_est") is not None else ""))
        ttk.Label(self, text=info, justify="left").pack(anchor="w", padx=10, pady=(10, 4))
        rb = ttk.LabelFrame(self, text="① 내 입장 선택")
        rb.pack(fill="x", padx=10, pady=4)
        ttk.Radiobutton(rb, text="저는 원작 권리자가 아닙니다 → 원작 개발사에 알리는 메일 초안 (공익 제보)",
                        variable=self.role, value="third", command=self._regen).pack(anchor="w", padx=8, pady=2)
        ttk.Radiobutton(rb, text="저는 원작 권리자(또는 위임받은 대리인)입니다 → Roblox 저작권 신고서 초안",
                        variable=self.role, value="owner", command=self._regen).pack(anchor="w", padx=8, pady=2)
        self.warn = ttk.Label(self, text="", wraplength=780, foreground="#a33", justify="left")
        self.warn.pack(fill="x", padx=10, pady=4)
        self.weak = strength(item)[0] == "low" and top["score"] < REPORT_MIN_SCORE
        ttk.Checkbutton(self, text="대상 게임과 원작을 직접 열어 비교해 확인했고, 위 수치는 추정일 뿐 증거가 아님을 이해합니다",
                        variable=self.ok, command=self._gate).pack(anchor="w", padx=10, pady=2)
        self.txt = tk.Text(self, wrap="word", height=22)
        self.txt.pack(fill="both", expand=True, padx=10, pady=4)
        bar = ttk.Frame(self); bar.pack(fill="x", padx=10, pady=(2, 4))
        self.btns = [
            ttk.Button(bar, text="초안 복사", command=self.copy),
            ttk.Button(bar, text="파일로 저장", command=self.save),
            ttk.Button(bar, text="원작 페이지 열기", command=lambda: self._open(top_url(item))),
            ttk.Button(bar, text="대상 게임 페이지 열기", command=lambda: self._open(t.get("url"))),
            ttk.Button(bar, text="Roblox 신고 안내 열기", command=lambda: self._open(ROBLOX_IP_PLATFORM)),
            ttk.Button(bar, text="메일 앱 열기", command=self.mail)]
        for b in self.btns:
            b.pack(side="left", padx=3)
        self.msg = ttk.Label(self, text="", foreground="gray", wraplength=780)
        self.msg.pack(fill="x", padx=10, pady=(0, 8))
        self._regen()
        self._gate()

    def _regen(self):
        owner = self.role.get() == "owner"
        self.warn.config(text=(
            "신고서의 주소, 서명, 선서 문구는 본인이 직접 확인해 채워야 합니다. 사실과 다르게 알면서 신고하면 미국 저작권법 "
            "512(f)에 따라 책임을 질 수 있습니다. Roblox는 저작권 신고를 권리자 또는 대리인에게서만 받습니다."
            if owner else
            "Roblox 공식 문서상 저작권 신고는 권리자 또는 대리인만 낼 수 있고, 제3자용 IP 신고 창구는 확인되지 않았습니다. "
            "권리자가 아닌 분이 권리자인 것처럼 신고하면 허위 진술이 됩니다. 이 초안은 '알려주는' 용도이며 법적 신고가 아닙니다."))
        self.txt.delete("1.0", "end")
        self.txt.insert("end", build_report(self.role.get(), self.item))
        for b in (self.btns[4], self.btns[5]):
            b.state(["!disabled"] if owner and self.ok.get() and not self.weak else ["disabled"])

    def _gate(self):
        enabled = self.ok.get() and not self.weak
        for b in self.btns:
            b.state(["!disabled"] if enabled else ["disabled"])
        self._regen_buttons()
        if self.weak:
            self.msg.config(text="자동 의심도가 낮아(30% 미만) 제보를 권장하지 않습니다. 근거가 충분할 때만 사용하세요.")
        elif not self.ok.get():
            self.msg.config(text="직접 확인했다는 항목에 체크하면 복사, 저장, 열기 버튼이 켜집니다.")
        else:
            self.msg.config(text="초안은 자유롭게 수정하세요. 이 프로그램은 어떤 곳에도 자동으로 제출하지 않습니다.")

    def _regen_buttons(self):
        owner = self.role.get() == "owner"
        enabled = self.ok.get() and not self.weak
        for b in (self.btns[4], self.btns[5]):
            b.state(["!disabled"] if (owner and enabled) else ["disabled"])

    def _open(self, url):
        if url:
            webbrowser.open(url)

    def copy(self):
        self.clipboard_clear()
        self.clipboard_append(self.txt.get("1.0", "end").strip())
        self.msg.config(text="초안을 복사했습니다.")

    def save(self):
        f = filedialog.asksaveasfilename(defaultextension=".txt", initialfile="report_draft.txt",
                                         filetypes=[("텍스트", "*.txt")], parent=self)
        if f:
            Path(f).write_text(self.txt.get("1.0", "end"), encoding="utf-8")
            self.msg.config(text=f"저장했습니다: {f}")

    def mail(self):
        self.copy()
        t = self.item["target"]
        webbrowser.open(f"mailto:{ROBLOX_COPYRIGHT_MAIL}?subject=" +
                        urllib.parse.quote(f'Copyright infringement notice - Roblox experience "{t.get("name")}"'))
        self.msg.config(text="초안을 복사했어요. 메일 앱이 열리면 본문에 붙여넣고, 빈칸을 채운 뒤 직접 전송하세요.")


def top_url(item):
    return (item["orig"] or {}).get("url") or ""
