"""install.bat stays installable: CRLF + ASCII, the Windows versions are the Mac's tested ones.
Run: .venv/bin/python tests/test_windows_install.py"""
import helpers  # noqa: F401,E402  (first: temp HOME/APPDATA, Qt offscreen; never the real app data)
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _pins(f):
    return dict(re.findall(r"^([A-Za-z0-9_.\-]+)==([^\s\;]+)", (ROOT / f).read_text("utf-8"), re.M))


def test_batch_files_are_crlf_ascii():
    for f in ("install.bat", "run.bat"):
        b = (ROOT / f).read_bytes()
        assert b.isascii() and b.count(b"\n") == b.count(b"\r\n"), f


def test_constraints_follow_the_mac_lock():
    mac = {k: v for k, v in _pins("requirements-lock-macos.txt").items() if not k.lower().startswith(("pyobjc", "appnope"))}
    assert _pins("constraints-windows.txt") == mac, "regenerate constraints-windows.txt from the lock"
    bat = (ROOT / "install.bat").read_text("ascii")
    assert f"torch=={mac['torch']}" in bat and f"torchvision=={mac['torchvision']}" in bat
    ci = (ROOT / ".github" / "workflows" / "windows-build.yml").read_text("utf-8")
    assert f"torch=={mac['torch']}" in ci and f"torchvision=={mac['torchvision']}" in ci
    for iss in re.findall(r"installer/windows/\S+\.iss", ci):
        assert (ROOT / iss).is_file(), iss


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("ok   ", n)
