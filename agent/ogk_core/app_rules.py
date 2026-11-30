"""F2: app matching, hash first then name."""
import hashlib
import ntpath
import os
from dataclasses import dataclass


# NT6: the desktop shell and accessibility tools stay usable whatever the rules say
NEVER_BLOCK = frozenset({"explorer.exe", "osk.exe", "narrator.exe", "magnify.exe"})
_WINDIR = ntpath.normcase(os.environ.get("SystemRoot", r"C:\Windows"))
# exactly these folders: a standard user cannot write there, but can in e.g. Windows\Temp
_SYSTEM_DIRS = frozenset({_WINDIR, _WINDIR + r"\system32", _WINDIR + r"\syswow64"})


def _windows_tool(name: str, exe: str | None) -> bool:
    """A game renamed to explorer.exe is not the shell: the file must also sit in the Windows folders.
    An unreadable path keeps the exemption (accessibility first)."""
    if name not in NEVER_BLOCK:
        return False
    if not exe:
        return True
    path = ntpath.normcase(ntpath.normpath(exe.removeprefix("\\\\?\\")))
    return ntpath.dirname(path) in _SYSTEM_DIRS


@dataclass
class AppDecision:
    blocked: bool
    group: str | None = None
    reason: str | None = None


def sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _hit(rules: list[dict], name: str, sha: str | None) -> bool:
    return any((sha and r.get("sha256") and r["sha256"].lower() == sha) or
               (r.get("name") and r["name"].lower() == name) for r in rules)


def match_app(name: str, sha256: str | None, policy_body: dict, exe: str | None = None) -> AppDecision:
    """allow beats block; hash match is independent of file name."""
    name, sha = name.lower(), sha256.lower() if sha256 else None
    apps = policy_body["apps"]
    group_of = apps.get("group_of", {})
    group = (group_of.get(sha) if sha else None) or group_of.get(name)
    if _windows_tool(name, exe):
        return AppDecision(False)
    if _hit(apps.get("allow", []), name, sha):
        return AppDecision(False, group)
    if _hit(apps.get("block", []), name, sha):
        return AppDecision(True, group, "Ứng dụng này đã bị phụ huynh chặn")
    return AppDecision(False, group)
