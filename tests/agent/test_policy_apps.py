import base64
import hashlib
import json
from datetime import datetime, timedelta

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from ogk_core.app_rules import match_app, sha256_file
from ogk_core.policy import PolicyRejected, accept, canonical, effective, load_default

DEFAULT = {"quota": {"weekday_min": 90}, "schedule": [], "apps": {}, "domains": {}}
BODY = {"schema": 1, "child_id": 3, "version": 5, "issued_at": "2026-11-11T08:00:00Z",
        "expires_after_days": 7, "author": "x", "quota": {}}


def keys():
    k = Ed25519PrivateKey.generate()
    pub = k.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return k, base64.b64encode(pub).decode()


def sign(k, body):
    return base64.b64encode(k.sign(canonical(body))).decode()


def test_canonical_form():
    assert canonical({"b": 1, "a": "é"}) == '{"a":"é","b":1}'.encode()


def test_valid_policy_accepted():
    k, pub = keys()
    accept(BODY, sign(k, BODY), pub, 3, 4)


def test_bad_signature_rejected():
    k, pub = keys()
    sig = sign(k, BODY)
    with pytest.raises(PolicyRejected):
        accept({**BODY, "version": 6}, sig, pub, 3, 4)
    with pytest.raises(PolicyRejected):
        accept(BODY, sign(keys()[0], BODY), pub, 3, 4)
    with pytest.raises(PolicyRejected):
        accept(BODY, "!!notb64", pub, 3, 4)


@pytest.mark.parametrize("current", [5, 9])
def test_old_or_equal_version_rejected(current):
    k, pub = keys()
    with pytest.raises(PolicyRejected):
        accept(BODY, sign(k, BODY), pub, 3, current)


def test_wrong_child_rejected():
    k, pub = keys()
    with pytest.raises(PolicyRejected):
        accept(BODY, sign(k, BODY), pub, 4, 0)


def test_policy_older_than_7_days_falls_back():
    body, fb = effective(BODY, datetime(2026, 11, 18, 8, 0, 1), DEFAULT)
    assert fb and body["version"] == 0 and body["author"] == "Chính sách mặc định"
    assert body["quota"] == DEFAULT["quota"]


def test_policy_6_days_old_is_kept_and_no_cache_falls_back():
    assert effective(BODY, datetime(2026, 11, 17, 8, 0), DEFAULT) == (BODY, False)
    assert effective(None, datetime(2026, 11, 17), DEFAULT)[1] is True


def test_load_default_reads_repo_file():
    from pathlib import Path
    d = load_default(Path(__file__).parents[2] / "data" / "default_policy.json")
    assert d["quota"]["weekday_min"] == 90


SHA = "ab" * 32
POL = {"apps": {"block": [{"name": "Game.exe", "sha256": SHA}], "allow": [], "group_of": {SHA: "game"}}}


def test_renamed_exe_still_blocked_by_hash():
    d = match_app("totally_innocent.exe", SHA, POL)
    assert d.blocked and d.group == "game" and d.reason


def test_name_match_is_case_insensitive_when_no_hash():
    assert match_app("GAME.EXE", None, POL).blocked
    assert not match_app("notepad.exe", "cd" * 32, POL).blocked


def test_allow_beats_block():
    pol = {"apps": {**POL["apps"], "allow": [{"name": "game.exe"}]}}
    assert not match_app("game.exe", SHA, pol).blocked


def test_sha256_file(tmp_path):
    p = tmp_path / "a.bin"; p.write_bytes(b"hello")
    assert sha256_file(p) == hashlib.sha256(b"hello").hexdigest()


def test_group_by_exe_name_and_shell_never_blocked():
    from ogk_core.app_rules import match_app
    from ogk_core.policy import author_label
    pol = {"apps": {"block": [{"name": "explorer.exe"}, {"name": "game.exe"}], "allow": [],
                    "group_of": {"game.exe": "game"}}}
    d = match_app("Game.exe", None, pol)
    assert d.blocked and d.group == "game"
    assert not match_app("explorer.exe", None, pol).blocked  # NT6
    assert author_label({"author": "parent:1"}) == "Bố/Mẹ"
    assert author_label({"author": "system"}) == author_label({}) == "OGK (luật mặc định)"


@pytest.mark.parametrize("name", ["explorer.exe", "osk.exe", "narrator.exe", "magnify.exe"])
def test_game_renamed_to_a_windows_tool_is_still_blocked(name):
    d = match_app(name, SHA, POL, exe="C:\\Users\\An\\Games\\" + name)
    assert d.blocked and d.group == "game"


@pytest.mark.parametrize("exe", [r"C:\Windows\explorer.exe", r"c:\windows\System32\osk.exe",
                                 r"\\?\C:\Windows\SysWOW64\osk.exe"])
def test_real_windows_tools_are_never_blocked(exe):
    name = exe.rsplit("\\", 1)[1]
    pol = {"apps": {"block": [{"name": name}], "allow": [], "group_of": {}}}
    assert not match_app(name, None, pol, exe=exe).blocked  # NT6


@pytest.mark.parametrize("exe", [r"C:\Windows\Temp\osk.exe", r"C:\Windows\System32\..\..\Games\osk.exe",
                                 r"C:\WindowsX\osk.exe"])
def test_lookalike_paths_get_no_exemption(exe):
    assert match_app("osk.exe", SHA, POL, exe=exe).blocked
