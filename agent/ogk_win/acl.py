"""ACL cho C:\\ProgramData\\OGK bằng icacls (dùng SID để không phụ thuộc ngôn ngữ Windows)."""
import os

from ogk_win import run

SYSTEM = "*S-1-5-18"
ADMINS = "*S-1-5-32-544"
USERS = "*S-1-5-32-545"
INTERACTIVE = "*S-1-5-4"


def build_secure_dir_argv(data_dir: str) -> list[list[str]]:
    # Users chỉ được đọc/duyệt chính thư mục (không OI/CI): file mới tạo sau này —
    # agent.db, agent.db-wal/-shm, secrets\ — chỉ kế thừa quyền SYSTEM + Administrators.
    return [["icacls", data_dir, "/inheritance:r",
             "/grant:r", f"{SYSTEM}:(OI)(CI)F", f"{ADMINS}:(OI)(CI)F", f"{USERS}:RX"]]


def build_token_acl_argv(token_path: str) -> list[str]:
    return ["icacls", token_path, "/grant", f"{INTERACTIVE}:R"]


def secure_data_dir(data_dir: str) -> None:
    os.makedirs(os.path.join(data_dir, "secrets"), exist_ok=True)
    for argv in build_secure_dir_argv(data_dir):
        run(argv)


def write_tray_token(data_dir: str, token: str) -> None:
    path = os.path.join(data_dir, "tray.token")
    with open(path, "w", encoding="ascii") as f:
        f.write(token)
    run(build_token_acl_argv(path))
