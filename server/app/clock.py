from datetime import date, datetime, timedelta, timezone


def utcnow() -> datetime:
    """Naive UTC: the only 'now' used for DB columns."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def vn_day(ts: datetime) -> date:
    # Asia/Ho_Chi_Minh is a fixed UTC+7 (no DST).
    return (ts + timedelta(hours=7)).date()
