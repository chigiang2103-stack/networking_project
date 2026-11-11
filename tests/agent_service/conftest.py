import os
import sys

sys.path.insert(0, os.path.dirname(__file__))  # importlib mode: let tests import fake_adapter directly

import pytest  # noqa: E402

from fake_adapter import FakeClock, FakeWinAdapter  # noqa: E402
from ogk_core.clock import TrustedClock  # noqa: E402
from ogk_core.events import new_event  # noqa: E402,F401
from service.events import EventLog  # noqa: E402
from service.notices import AuditOutbox, NoticeQueue  # noqa: E402
from service.store import Store  # noqa: E402


@pytest.fixture
def adapter():
    return FakeWinAdapter()


@pytest.fixture
def fc():
    return FakeClock()


@pytest.fixture
def clock(fc):
    return TrustedClock(monotonic=fc.monotonic, wall=fc.wall)


@pytest.fixture
def store(adapter):
    s = Store(adapter)
    yield s
    s.close()


@pytest.fixture
def notices(fc):
    return NoticeQueue(monotonic=fc.monotonic)


@pytest.fixture
def audit():
    return AuditOutbox()


@pytest.fixture
def events(store, clock):
    return EventLog(store, clock)
