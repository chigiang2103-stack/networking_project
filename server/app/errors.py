from typing import Literal


class NotFound(Exception):
    pass


class Conflict(Exception):
    def __init__(self, detail: str = "Xung đột dữ liệu"):
        super().__init__(detail)
        self.detail = detail


class AuthError(Exception):
    def __init__(self, code: Literal["invalid", "locked"]):
        super().__init__(code)
        self.code = code
