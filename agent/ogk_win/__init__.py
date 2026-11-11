"""Adapter Windows của agent OGK. Phần gọi hệ điều hành chỉ chạy trên Windows;
các hàm thuần (dựng argv, phân tích output) import và test được trên mọi nền tảng."""
import os
import subprocess
import sys

# C:\Program Files\OGK\agent — thư mục chứa ogk_win/, service/, tray/
AGENT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(os.environ.get("ProgramData", r"C:\ProgramData"), "OGK")


def run(argv: list[str], check: bool = True) -> str:
    """Chạy một lệnh hệ thống (argv cố định, không shell) và trả stdout."""
    # Công cụ console (netsh, icacls, ipconfig) in theo code page OEM.
    enc = "oem" if sys.platform == "win32" else "utf-8"
    p = subprocess.run(argv, check=check, capture_output=True, encoding=enc, errors="replace")
    return p.stdout
