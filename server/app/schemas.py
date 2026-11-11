from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, StringConstraints, model_validator


class LoginIn(BaseModel):
    email: str
    password: str


# ---- policy ----
_DOMAIN_RE = r"^([a-z0-9-]{1,63}\.)+[a-z]{2,63}$"
Domain = Annotated[
    str,
    BeforeValidator(lambda v: v.strip().lower() if isinstance(v, str) else v),
    StringConstraints(pattern=_DOMAIN_RE, max_length=253),
]
Category = Literal["education", "entertainment", "social", "game", "inappropriate",
                   "uncategorized", "vpn_proxy", "doh"]
Minutes = Annotated[int, Field(ge=0, le=1440)]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Quota(_Strict):
    weekday_min: Minutes
    weekend_min: Minutes
    groups: dict[str, Minutes | None] = {}


class AppRule(_Strict):
    name: Annotated[str, StringConstraints(min_length=1, max_length=260)]
    sha256: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")] | None = None


class Apps(_Strict):
    block: list[AppRule] = []
    allow: list[AppRule] = []
    group_of: dict[str, str] = {}


class Domains(_Strict):
    block: list[Domain] = []
    allow: list[Domain] = []
    block_categories: list[Category] = []
    safesearch: bool = True
    block_doh: bool = True


class PolicyIn(_Strict):
    quota: Quota
    schedule: Annotated[list[Annotated[str, StringConstraints(pattern=r"^[01]{48}$")]],
                        Field(min_length=7, max_length=7)]
    apps: Apps
    domains: Domains


class PolicyPut(PolicyIn):
    base_version: int


# ---- children ----
class ChildIn(_Strict):
    nickname: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
    birth_year: Annotated[int, Field(ge=1900, le=2100)]


class ChildPatch(_Strict):
    nickname: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)] | None = None
    birth_year: Annotated[int, Field(ge=1900, le=2100)] | None = None


# ---- devices ----
class EnrollCodeIn(_Strict):
    guardian_confirmed: Literal[True]


class EnrollIn(_Strict):
    code: Annotated[str, StringConstraints(min_length=8, max_length=16)]
    fp_hash: Annotated[str, StringConstraints(pattern=r"^[0-9a-fA-F]{64}$")]
    device_name: Annotated[str, StringConstraints(min_length=1, max_length=64)]


class RefreshIn(_Strict):
    refresh_token: str


class CommandIn(_Strict):
    type: Literal["lock_now", "unlock", "add_minutes"]
    minutes: Annotated[int, Field(ge=1, le=240)] | None = None

    @model_validator(mode="after")
    def _need_minutes(self):
        if self.type == "add_minutes" and self.minutes is None:
            raise ValueError("add_minutes cần số phút")
        return self
