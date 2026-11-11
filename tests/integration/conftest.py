import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(__file__))

from harness import Agent, Parent, Server  # noqa: E402


@pytest.fixture
def server(tmp_path):
    s = Server(tmp_path)
    s.start()
    yield s
    s.stop()


@pytest.fixture
def parent(server):
    p = Parent(server)
    yield p
    p.http.close()


@pytest.fixture
def make_agent(server, parent, tmp_path):
    """Factory: enrolls a new agent against the parent's child; all started agents stop at teardown."""
    made = []

    def _make(*, start=True, **kw):
        d = tmp_path / f"agent{len(made)}"
        d.mkdir()
        ag = Agent(server, d, **kw)
        ag.enroll(parent.code())
        made.append(ag)
        if start:
            ag.start()
        return ag
    yield _make
    for ag in made:
        ag.stop()
