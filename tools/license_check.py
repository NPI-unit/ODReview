"""Licence check for the installers — standard library only.

The installers run before any package is installed (no `cryptography`), so
this file verifies the Ed25519 signature itself (RFC 8032, section 6) with the
same public key as nkreview/license.py (tests/test_license_check.py checks
both agree on real keys). It decides nothing the app does not decide again:
the app checks the key on every start. This only keeps a lab from installing
something it cannot use.

    python license_check.py find DIR [DIR ...]   valid key found? (lizenz.odr in a DIR, else the app settings)
    python license_check.py ask DIR              ask for a key in the console, write DIR/lizenz.odr
    python license_check.py check FILE           is the key in FILE valid?

Exit codes: 0 valid · 1 no key found · 2 a key, but invalid or expired.
The last line printed is the message for the user (German).
"""

from __future__ import annotations

import base64
import datetime as _dt
import hashlib
import json
import os
import sys
from pathlib import Path

PREFIX = "ODR1-"
LICENSE_FILE = "lizenz.odr"
GRACE_DAYS = 30                       # = nkreview.license.GRACE_DAYS: the app still works then
PUBLIC_KEY_B64 = "Waf6XxNbEfX9xPrQL7fbzjPbjYUE2IrKk7CyGnwUvWE="   # = nkreview.license.PUBLIC_KEY_B64
MAX_KEY_CHARS = 4000                  # a real key is ~250 characters

VALID, NONE, BAD = 0, 1, 2

# ── Ed25519 verification (RFC 8032, 6. reference implementation) ──
_P = 2 ** 255 - 19
_Q = 2 ** 252 + 27742317777372353535851937790883648493


def _inv(x: int) -> int:
    return pow(x, _P - 2, _P)


_D = -121665 * _inv(121666) % _P
_SQRT_M1 = pow(2, (_P - 1) // 4, _P)


def _add(a, b):
    A = (a[1] - a[0]) * (b[1] - b[0]) % _P
    B = (a[1] + a[0]) * (b[1] + b[0]) % _P
    C = 2 * a[3] * b[3] * _D % _P
    D = 2 * a[2] * b[2] % _P
    E, F, G, H = B - A, D - C, D + C, B + A
    return (E * F % _P, G * H % _P, F * G % _P, E * H % _P)


def _mul(s: int, pt):
    q = (0, 1, 1, 0)
    while s > 0:
        if s & 1:
            q = _add(q, pt)
        pt = _add(pt, pt)
        s >>= 1
    return q


def _equal(a, b) -> bool:
    return (a[0] * b[2] - b[0] * a[2]) % _P == 0 and (a[1] * b[2] - b[1] * a[2]) % _P == 0


def _recover_x(y: int, sign: int):
    if y >= _P:
        return None
    x2 = (y * y - 1) * _inv(_D * y * y + 1) % _P
    if x2 == 0:
        return None if sign else 0
    x = pow(x2, (_P + 3) // 8, _P)
    if (x * x - x2) % _P != 0:
        x = x * _SQRT_M1 % _P
    if (x * x - x2) % _P != 0:
        return None
    if (x & 1) != sign:
        x = _P - x
    return x


_GY = 4 * _inv(5) % _P
_GX = _recover_x(_GY, 0)
_G = (_GX, _GY, 1, _GX * _GY % _P)


def _decompress(s: bytes):
    if len(s) != 32:
        return None
    y = int.from_bytes(s, "little")
    sign = y >> 255
    y &= (1 << 255) - 1
    x = _recover_x(y, sign)
    return None if x is None else (x, y, 1, x * y % _P)


def verify(public: bytes, msg: bytes, signature: bytes) -> bool:
    if len(public) != 32 or len(signature) != 64:
        return False
    a = _decompress(public)
    r = _decompress(signature[:32])
    if a is None or r is None:
        return False
    s = int.from_bytes(signature[32:], "little")
    if s >= _Q:
        return False
    h = int.from_bytes(hashlib.sha512(signature[:32] + public + msg).digest(), "little") % _Q
    return _equal(_mul(s, _G), _add(r, _mul(h, a)))


# ── keys ──
def _b64d(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def parse(key: str, public_key_b64: str | None = None) -> dict | None:
    """{"name", "expires"} if the signature verifies, else None. Never raises."""
    try:
        key = "".join(str(key).split())
        if len(key) > MAX_KEY_CHARS or not key.startswith(PREFIX):
            return None
        body, sig = key[len(PREFIX):].split(".", 1)
        payload = _b64d(body)
        if not verify(base64.b64decode(public_key_b64 or PUBLIC_KEY_B64), payload, _b64d(sig)):
            return None
        d = json.loads(payload.decode("utf-8"))
        if d.get("v") != 1:
            return None
        return {"name": str(d["name"]), "expires": _dt.date.fromisoformat(d["expires"])}
    except (ValueError, KeyError, TypeError, UnicodeDecodeError):
        return None


def check(key: str, today: _dt.date | None = None, public_key_b64: str | None = None) -> tuple[int, str]:
    """(VALID | BAD, message)."""
    lic = parse(key, public_key_b64)
    if lic is None:
        return BAD, "Dieser Lizenzkey ist ungültig. Bitte den ganzen Key einfügen, auch den Teil nach dem Punkt."
    today = today or _dt.date.today()
    if (today - lic["expires"]).days > GRACE_DAYS:
        return BAD, f"Dieser Lizenzkey ist am {lic['expires']:%d.%m.%Y} abgelaufen."
    return VALID, f"Lizenz gültig: {lic['name']}, bis {lic['expires']:%d.%m.%Y}"


def settings_file() -> Path:
    """The app's app.json (persistence.app_support_dir, without creating it)."""
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "NKReview" / "app.json"
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA", str(Path.home()))) / "NKReview" / "app.json"
    return Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config"))) / "nkreview" / "app.json"


def _read(path: Path) -> str | None:
    try:
        if path.is_file() and path.stat().st_size <= MAX_KEY_CHARS * 4:
            return path.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeDecodeError):
        pass
    return None


def find(dirs: list[Path], today: _dt.date | None = None, settings: Path | None = None) -> tuple[int, str]:
    """A valid key in a lizenz.odr of `dirs` or in the app settings (an
    installation being renewed has its key there). The first valid one wins;
    BAD only if keys were found and none is valid."""
    candidates = [_read(Path(d) / LICENSE_FILE) for d in dirs]
    try:
        s = settings or settings_file()
        raw = json.loads(s.read_text(encoding="utf-8")) if s.is_file() and s.stat().st_size < 1_000_000 else {}
        candidates.append(str(raw.get("license_key", "")) if isinstance(raw, dict) else None)
    except (OSError, ValueError, UnicodeDecodeError):
        pass
    last = None
    for key in candidates:
        if key:
            code, msg = check(key, today)
            if code == VALID:
                return VALID, msg
            last = msg
    return (BAD, last) if last else (NONE, "Keine Lizenz gefunden.")


def write(dir_: Path, key: str) -> None:
    (Path(dir_) / LICENSE_FILE).write_text("".join(key.split()) + "\n", encoding="utf-8")


def main(argv: list[str]) -> int:
    for stream in (sys.stdout, sys.stderr):      # a lab name in a console code page must not crash the check
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    if len(argv) >= 2 and argv[0] == "find":
        code, msg = find([Path(a) for a in argv[1:]])
    elif len(argv) == 2 and argv[0] == "check":
        code, msg = check(_read(Path(argv[1])) or "")
    elif len(argv) == 2 and argv[0] == "ask":
        code, msg = BAD, ""
        for _ in range(3):
            try:
                key = input("Lizenzkey einfügen (beginnt mit ODR1-), dann Enter: ")
            except EOFError:
                break
            code, msg = check(key)
            print(msg)
            if code == VALID:
                write(Path(argv[1]), key)
                break
        if code != VALID:
            msg = "Ohne gültigen Lizenzkey wird ODReview nicht installiert."
    else:
        print(__doc__)
        return 64
    print(msg)
    return code


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
