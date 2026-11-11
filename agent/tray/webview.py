"""Cửa sổ "Hôm nay em đã dùng gì": mở trang /kid của server bằng pywebview.

Chạy thành tiến trình riêng (`pythonw -m tray.webview`) vì pywebview cần luồng chính,
còn luồng chính của tray đã dành cho pystray."""
from tray import messages as M
from tray.client import BASE_URL, LocalApiError, LocalClient, read_token


def main() -> None:
    try:
        url = LocalClient(BASE_URL, read_token()).kid_link()
    except LocalApiError:
        url = None
    if not url:
        import tkinter as tk
        from tkinter import messagebox
        root = tk.Tk()
        root.withdraw()
        messagebox.showinfo(M.OFFLINE_TITLE, M.OFFLINE)
        root.destroy()
        return
    import webview
    webview.create_window(M.TODAY_TITLE, url, width=420, height=720)
    webview.start()


if __name__ == "__main__":
    main()
