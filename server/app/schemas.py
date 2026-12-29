from datetime import date, datetime, timezone
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (AfterValidator, TypeAdapter, BaseModel, BeforeValidator, ConfigDict, Field,
                      StringConstraints, model_validator)


class LoginIn(BaseModel):
    email: str = Field(max_length=256)
    password: str = Field(max_length=256)


class AccountIn(BaseModel):
    email: str = Field(max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(max_length=256)


class PasswordChange(BaseModel):
    old_password: str = Field(max_length=256)
    new_password: str = Field(max_length=256)


# ---- policy ----
_DOMAIN_RE = r"^([a-z0-9-]{1,63}\.)+[a-z]{2,63}$"
Domain = Annotated[
    str,
    BeforeValidator(lambda v: v.strip().lower() if isinstance(v, str) else v),
    StringConstraints(pattern=_DOMAIN_RE, max_length=253),
]
Domain_adapter = TypeAdapter(Domain)
Category = Literal["education", "entertainment", "social", "game", "inappropriate",
                   "uncategorized", "vpn_proxy", "doh"]
# "Hạn chế": vào được nhưng tính vào ngân sách nhóm cùng tên (quota.groups); chỉ 4 nhóm có ngân sách
LimitCategory = Literal["education", "entertainment", "social", "game"]
Minutes = Annotated[int, Field(ge=0, le=1440)]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


HHMM = Annotated[str, StringConstraints(pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$|^24:00$")]


class GroupWindow(_Strict):
    """Hours a group may be used: days is Mon..Sun as 7 chars of 0/1, start < end, same day."""
    days: Annotated[str, StringConstraints(pattern=r"^[01]{7}$")] = "1111111"
    start: HHMM
    end: HHMM

    @model_validator(mode="after")
    def _order(self):
        if self.start >= self.end:
            raise ValueError("giờ bắt đầu phải trước giờ kết thúc")
        return self


class Quota(_Strict):
    weekday_min: Minutes
    weekend_min: Minutes
    groups: dict[str, Minutes | None] = {}
    windows: dict[LimitCategory, GroupWindow] = {}
    eye_break: bool = True  # 20-20-20 eye rest; policies stored before this field lack it, which means on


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
    limit_categories: list[LimitCategory] = []
    safesearch: bool = True
    block_doh: bool = True

    @model_validator(mode="after")
    def _one_level(self):
        if set(self.block_categories) & set(self.limit_categories):
            raise ValueError("một nhóm không thể vừa Chặn vừa Hạn chế")
        return self


class PolicyIn(_Strict):
    quota: Quota
    schedule: Annotated[list[Annotated[str, StringConstraints(pattern=r"^[01]{48}$")]],
                        Field(min_length=7, max_length=7)]
    apps: Apps
    domains: Domains


class PolicyPut(PolicyIn):
    base_version: int


# ---- children ----
def _not_future(y: int) -> int:
    if y > datetime.now(timezone.utc).year:
        raise ValueError("Năm sinh không hợp lệ")
    return y


class ChildIn(_Strict):
    nickname: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
    birth_year: Annotated[int, Field(ge=1900), AfterValidator(_not_future)]


class ChildPatch(_Strict):
    nickname: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)] | None = None
    birth_year: Annotated[int, Field(ge=1900), AfterValidator(_not_future)] | None = None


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
    # take_break: khóa máy N phút rồi tự mở; lift_limit: bỏ hạn mức thời gian của riêng hôm nay
    type: Literal["lock_now", "unlock", "add_minutes", "take_break", "lift_limit"]
    minutes: Annotated[int, Field(ge=1, le=240)] | None = None

    @model_validator(mode="after")
    def _need_minutes(self):
        if self.type in ("add_minutes", "take_break") and self.minutes is None:
            raise ValueError(f"{self.type} cần số phút")
        return self


# ---- device API ----
def _naive_utc(v: datetime) -> datetime:
    # Aware input is converted to UTC; naive input is taken to be UTC already.
    try:
        return v.astimezone(timezone.utc).replace(tzinfo=None) if v.tzinfo else v
    except OverflowError as e:
        raise ValueError("thời gian ngoài phạm vi") from e


NaiveUtc = Annotated[datetime, AfterValidator(_naive_utc)]
EventType = Literal["app_start", "app_stop", "domain_query", "blocked_app", "blocked_domain",
                    "quota_warning", "locked", "unlock_request", "override_granted"]


class HeartbeatIn(_Strict):
    policy_version: int
    day: date
    used_today_sec: Annotated[int, Field(ge=0, le=86400)]
    state: Literal["active", "idle", "locked", "paused"]
    wall_time: NaiveUtc
    queue_len: Annotated[int, Field(ge=0)]
    acks: Annotated[list[int], Field(max_length=100)] = []
    # seconds used today per app/web group (education, game, …), for the parent's overview
    groups_sec: Annotated[dict[Annotated[str, StringConstraints(max_length=24)],
                               Annotated[int, Field(ge=0, le=86400)]], Field(max_length=20)] = {}


class EventIn(_Strict):
    idem_key: UUID
    ts: NaiveUtc
    type: EventType
    subject: Annotated[str, StringConstraints(min_length=1, max_length=253, pattern=r"^[^/:]+$")]
    duration_sec: Annotated[int, Field(ge=0, le=86400)] | None = None
    policy_id: int | None = None


class EventBatch(_Strict):
    events: Annotated[list[EventIn], Field(max_length=100)]


class DeviceAuditIn(_Strict):
    action: Literal["clock_tamper", "policy_fallback", "tray_missing", "safe_mode_boot",
                    "dns_reset"]
    detail: dict


class UninstallIn(_Strict):
    parent_password: str


# ---- kid requests ----
class KidRequestIn(_Strict):
    type: Literal["more_time", "wrong_block"]
    subject: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=253)]
    minutes: Annotated[int, Field(ge=5, le=120)] | None = None

    @model_validator(mode="after")
    def _check(self):
        if self.type == "more_time" and self.minutes is None:
            raise ValueError("more_time cần số phút")
        if self.type == "wrong_block":
            self.subject = Domain_adapter.validate_python(self.subject)  # lower case; raises -> 422
        return self


class RequestResolveIn(_Strict):
    status: Literal["approved", "denied"]
    reply: Annotated[str, StringConstraints(max_length=500)] | None = None
    minutes: Annotated[int, Field(ge=5, le=120)] | None = None


# ---- reward tasks ----
class TaskIn(_Strict):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    kind: Literal["chore", "study", "other"]
    minutes: Annotated[int, Field(ge=5, le=60)]


class TaskPatch(_Strict):
    status: Literal["approved", "open"]


class KidSessionIn(_Strict):
    token: str
