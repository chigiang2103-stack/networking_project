"""Cửa sổ tkinter của tray, chạy trên một luồng riêng; mọi yêu cầu đến qua hàng đợi
`(loại, dữ liệu)` để chỉ luồng này chạm vào tkinter."""
import logging
import queue
import threading

try:
    import tkinter as tk
except ImportError:  # Python không kèm Tk (ví dụ máy dev); chỉ phần thuần dùng được
    tk = None

from tray import messages as M
from tray.client import LocalApiError

log = logging.getLogger("ogk.tray.overlay")

TITLE_FONT = ("Segoe UI", 14, "bold")
BODY_FONT = ("Segoe UI", 12)
PAD = {"padx": 16, "pady": 8}
EYE_SEC = 20
SCHEDULE_SEC = 10


def grace_should_close(left_sec: int, seen_grace: bool, state: str | None) -> bool:
    """Đóng khi hết đếm ngược, hoặc khi service đã vào ân hạn rồi quay về "ok" (được thêm giờ).
    Phải thấy "grace" trước: status chỉ cập nhật mỗi 5s nên lúc mở cửa sổ có thể vẫn còn "ok"."""
    return left_sec <= 0 or (seen_grace and state == "ok")


def eye_should_close(left_sec: int, grace_open: bool) -> bool:
    """Đóng khi hết đếm ngược, hoặc khi cửa sổ ân hạn mở ở cùng góc: lời nhắc lưu bài quan trọng hơn."""
    return left_sec <= 0 or grace_open


def is_open(win) -> bool:
    return win is not None and bool(win.winfo_exists())


class Overlay:
    def __init__(self, q: queue.Queue, client, get_status, on_exit=None):
        self.q = q
        self.client = client
        self.get_status = get_status
        self.on_exit = on_exit
        self.grace_win = self.eye_win = None

    def run(self) -> None:
        try:
            self.root = tk.Tk()
        except Exception:
            # Không có overlay thì tray vẫn chạy (biểu tượng + toast), nhưng phải để lại dấu vết.
            log.exception("tkinter unavailable; overlay windows disabled")
            return
        self.root.withdraw()
        self.root.after(200, self._pump)
        self.root.mainloop()

    def _pump(self) -> None:
        try:
            while True:
                kind, payload = self.q.get_nowait()
                try:
                    getattr(self, "_on_" + kind)(payload)
                except Exception:  # một cửa sổ hỏng không được làm chết tray
                    log.exception("overlay %s failed", kind)
        except queue.Empty:
            pass
        self.root.after(200, self._pump)

    def _bg(self, fn, done) -> None:
        """Gọi Local API ngoài luồng tkinter, rồi báo kết quả qua hàng đợi."""
        def work():
            try:
                resp = fn()
            except LocalApiError:
                resp = None
            self.q.put(("message", (M.APP_NAME, done(resp))))
        threading.Thread(target=work, daemon=True).start()

    def _window(self, title: str, topmost: bool = True) -> tk.Toplevel:
        w = tk.Toplevel(self.root)
        w.title(title)
        w.resizable(False, False)
        if topmost:
            w.attributes("-topmost", True)
        w.lift()
        return w

    def _buttons(self, w, *items) -> None:
        row = tk.Frame(w)
        row.pack(**PAD)
        for text, cmd in items:
            tk.Button(row, text=text, font=BODY_FONT, command=cmd, padx=12).pack(side="left", padx=6)

    # --- các loại yêu cầu ---
    def _on_message(self, payload) -> tk.Toplevel:
        title, text = payload
        w = self._window(title)
        tk.Label(w, text=text, font=BODY_FONT, wraplength=380, justify="left").pack(**PAD)
        self._buttons(w, (M.OK, w.destroy))
        return w

    def _on_about(self, _payload) -> None:
        w = self._window(M.ABOUT_TITLE, topmost=False)
        tk.Label(w, text=M.ABOUT_TITLE, font=TITLE_FONT).pack(**PAD)
        tk.Label(w, text=M.ABOUT_TEXT, font=BODY_FONT, justify="left").pack(**PAD)
        self._buttons(w, (M.OK, w.destroy))
        w.focus_force()

    def _on_notice(self, n: dict) -> None:
        if n["kind"] in ("blocked_domain", "blocked_app"):
            self._blocked(n)
        elif n["kind"] == "grace":
            self._grace()
        elif n["kind"] == "schedule":
            # Khóa sau khoảng 5 giây, nên không đếm ngược 60 giây; cũng không có nút xin thêm giờ vì giờ
            # được thêm không mở được khung giờ. Tự đóng để lần sau mở máy em không thấy câu cũ.
            self.root.after(SCHEDULE_SEC * 1000, self._on_message((n["title"], n["message"])).destroy)
        elif n["kind"] == "eye_break":
            self._eye_break(n)
        else:  # reply và các loại khác cần cửa sổ
            title = M.REPLY_TITLE if n["kind"] == "reply" else n["title"]
            self._on_message((title, n["message"]))

    def _blocked(self, n: dict) -> None:
        w = self._window(n["title"])
        tk.Label(w, text=n["title"], font=TITLE_FONT, wraplength=400).pack(**PAD)
        if n.get("subject"):
            tk.Label(w, text=n["subject"], font=BODY_FONT, fg="#555").pack()
        tk.Label(w, text=n["message"], font=BODY_FONT, wraplength=400, justify="left").pack(**PAD)
        author = (self.get_status() or {}).get("policy_author")
        if author:
            tk.Label(w, text=M.RULE_BY.format(author=author), font=BODY_FONT).pack(**PAD)
        items = [(M.BLOCKED_OK, w.destroy)]
        if n.get("can_appeal"):
            def appeal():
                w.destroy()
                self._bg(lambda: self.client.request("wrong_block", n.get("subject") or ""),
                         lambda r: M.APPEAL_SENT if r and r.get("ok") and not r.get("queued")
                         else M.request_result(r))
            items.append((M.BLOCKED_APPEAL, appeal))
        self._buttons(w, *items)

    def _grace(self) -> None:
        # Cửa sổ nhỏ ở góc, luôn trên cùng nhưng KHÔNG chiếm màn hình, KHÔNG giữ bàn phím
        # (không grab_set) để em còn lưu bài.
        if is_open(self.grace_win):
            return
        left = [(self.get_status() or {}).get("grace_left_sec") or 60]
        seen_grace = [False]
        w = self.grace_win = self._window(M.GRACE_TITLE)
        w.geometry(f"+{w.winfo_screenwidth() - 420}+{w.winfo_screenheight() - 260}")
        tk.Label(w, text=M.GRACE_TEXT, font=TITLE_FONT, wraplength=360).pack(**PAD)
        label = tk.Label(w, font=BODY_FONT)
        label.pack(**PAD)
        self._buttons(w, (M.MENU_ASK_15, lambda: self._bg(
            lambda: self.client.request("more_time", "screen_time", 15), M.request_result)))

        def tick():
            if not w.winfo_exists():
                return
            state = (self.get_status() or {}).get("state")
            seen_grace[0] = seen_grace[0] or state == "grace"
            if grace_should_close(left[0], seen_grace[0], state):
                w.destroy()
                return
            label.config(text=M.GRACE_LEFT.format(sec=left[0]))
            left[0] -= 1
            w.after(1000, tick)
        tick()

    def _eye_break(self, n: dict) -> None:
        # Như cửa sổ ân hạn: ở góc, luôn trên cùng, KHÔNG giữ bàn phím; em đang gõ vẫn gõ tiếp được.
        if is_open(self.eye_win) or is_open(self.grace_win):
            return
        w = self.eye_win = self._window(n["title"])
        w.geometry(f"+{w.winfo_screenwidth() - 420}+{w.winfo_screenheight() - 300}")
        tk.Label(w, text=n["message"], font=BODY_FONT, wraplength=360, justify="left").pack(**PAD)
        label = tk.Label(w, font=TITLE_FONT)
        label.pack(**PAD)
        self._buttons(w, (M.OK, w.destroy))

        def tick(left: int) -> None:
            if not w.winfo_exists():
                return
            if eye_should_close(left, is_open(self.grace_win)):
                w.destroy()
                return
            label.config(text=M.EYE_LEFT.format(sec=left))
            self.root.after(1000, tick, left - 1)  # hẹn trên root: hẹn trên w thì Tcl báo lỗi khi em đóng sớm
        tick(EYE_SEC)

    def _on_uninstall(self, _payload) -> None:
        w = self._window(M.UNINSTALL_TITLE)
        tk.Label(w, text=M.UNINSTALL_PROMPT, font=BODY_FONT, wraplength=360).pack(**PAD)
        pw = tk.Entry(w, show="•", font=BODY_FONT, width=28)
        pw.pack(**PAD)
        pw.focus_force()

        def done(r):
            if r and r.get("ok") and self.on_exit:
                # Thoát tray sau 3 giây để nhả biểu tượng khay hệ thống và khóa thư mục cài đặt cho uninstall.ps1
                threading.Timer(3.0, self.on_exit).start()
            return r["message"] if r and r.get("message") else M.UNINSTALL_FAILED

        def submit(_event=None):
            password = pw.get()
            w.destroy()
            if password:
                self._bg(lambda: self.client.uninstall(password), done)
        pw.bind("<Return>", submit)
        self._buttons(w, (M.UNINSTALL_BUTTON, submit), (M.CANCEL, w.destroy))
