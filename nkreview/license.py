"""Licence keys: who may use this installation, and until when.

A key is a small JSON record signed with Ed25519:

    ODR1-<base64url(JSON)>.<base64url(signature)>
    JSON: {"v": 1, "id": "L-2026-007", "name": "AG Muster, Uni X",
           "issued": "2026-10-14", "expires": "2027-10-14", "beta": true}

"beta" is optional (keys from before it have none): only a key with "beta": true
lets the lab switch on beta versions. Older apps ignore the field.

Only the PUBLIC key is in here — it can check a key, not make one. Keys are
issued by the separate management app, which holds the private key (never in
this repository). Same scheme as ErysReview (ErysReview/docs/lizenz-und-updates.md); the
public key is also in docs/license-public-key.txt (written by ODReview Management).

Stages, counted from `expires` (the last valid day):

    ok        more than WARN_DAYS before expiry
    expiring  the last WARN_DAYS days — a quiet note
    grace     up to GRACE_DAYS after expiry — everything still works, loud note
    expired   after that — view and export only
    none      no key, or one that does not verify — same as expired

**Enforced only in the compiled build.** Running from source the check is off
(whoever has the source can delete it anyway); ODREVIEW_LICENSE_ENFORCE=1 turns it
on for trying it out. Compiled (Cython, tools/build_release.py) this module is
a .so / .pyd, not a .py.

Nothing here may raise on bad input: a broken key is "none", not a crash.
"""

from __future__ import annotations

import base64
import binascii
import datetime as _dt
import json
import os
from dataclasses import dataclass
from pathlib import Path

PREFIX = "ODR1-"
WARN_DAYS = 30
GRACE_DAYS = 30
# Next to the app folder's run/install scripts; the management app puts it
# there for a lab's install ZIP or stick. Read once, then kept in the settings.
LICENSE_FILE = "lizenz.odr"

# Ed25519, raw 32 bytes. Private half: ~/.odreview-license/private.key on the
# issuer's Mac (ODReview Management). Replacing this invalidates every issued key.
PUBLIC_KEY_B64 = "Waf6XxNbEfX9xPrQL7fbzjPbjYUE2IrKk7CyGnwUvWE="

OK, EXPIRING, GRACE, EXPIRED, NONE = "ok", "expiring", "grace", "expired", "none"


@dataclass(frozen=True)
class License:
    id: str
    name: str
    issued: _dt.date
    expires: _dt.date
    beta: bool = False


@dataclass(frozen=True)
class Status:
    state: str
    lic: License | None = None
    # expiring: days until expiry · grace: days of grace left · else 0
    days: int = 0

    @property
    def writable(self) -> bool:
        return self.state in (OK, EXPIRING, GRACE)


def enforced() -> bool:
    return not __file__.endswith(".py") or os.environ.get("ODREVIEW_LICENSE_ENFORCE") == "1"


def _b64d(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def _b64e(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode("ascii").rstrip("=")


def _public_key(raw_b64: str | None):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    return Ed25519PublicKey.from_public_bytes(base64.b64decode(raw_b64 or PUBLIC_KEY_B64))


def parse(key: str, public_key_b64: str | None = None) -> License | None:
    """The licence in `key` if its signature verifies, else None."""
    try:
        key = "".join(str(key).split())               # pasted from a mail: line breaks, spaces
        if not key.startswith(PREFIX):
            return None
        body, sig = key[len(PREFIX):].split(".", 1)
        payload = _b64d(body)
        from cryptography.exceptions import InvalidSignature
        try:
            _public_key(public_key_b64).verify(_b64d(sig), payload)
        except InvalidSignature:
            return None
        d = json.loads(payload.decode("utf-8"))
        if d.get("v") != 1:
            return None
        return License(id=str(d["id"]), name=str(d["name"]),
                       issued=_dt.date.fromisoformat(d["issued"]),
                       expires=_dt.date.fromisoformat(d["expires"]),
                       beta=d.get("beta") is True)
    except (ValueError, KeyError, TypeError, binascii.Error, UnicodeDecodeError, ImportError):
        return None


def sign(lic: License, private_key) -> str:
    """Make a key (management app, tests). `private_key`: an Ed25519PrivateKey."""
    d = {"v": 1, "id": lic.id, "name": lic.name, "issued": lic.issued.isoformat(), "expires": lic.expires.isoformat()}
    if lic.beta:
        d["beta"] = True
    payload = json.dumps(d, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return PREFIX + _b64e(payload) + "." + _b64e(private_key.sign(payload))


def effective_today(last_seen: str, now: _dt.date | None = None) -> _dt.date:
    """Today, but never earlier than a day this installation has already seen:
    turning the computer's clock back does not make an expired key valid."""
    now = now or _dt.date.today()
    try:
        return max(now, _dt.date.fromisoformat(last_seen))
    except (ValueError, TypeError):
        return now


def status_of(lic: License | None, today: _dt.date) -> Status:
    if lic is None:
        return Status(NONE)
    left = (lic.expires - today).days
    if left > WARN_DAYS:
        return Status(OK, lic)
    if left >= 0:
        return Status(EXPIRING, lic, left)
    if left >= -GRACE_DAYS:
        return Status(GRACE, lic, GRACE_DAYS + left)
    return Status(EXPIRED, lic)


def app_root() -> Path:
    """The installed app folder (holds run.command / install.bat)."""
    return Path(__file__).resolve().parent.parent


def adopt_file(settings, root: Path | None = None, public_key_b64: str | None = None) -> bool:
    """Take a valid lizenz.odr from the app folder into the settings when it
    is newer than the key already there (a renewal handed out on a stick).
    True = the settings changed (caller saves)."""
    f = (root or app_root()) / LICENSE_FILE
    try:
        key = f.read_text(encoding="utf-8").strip()
    except OSError:
        return False
    new = parse(key, public_key_b64)
    if new is None:
        return False
    cur = parse(settings.license_key, public_key_b64) if settings.license_key else None
    if cur is not None and cur.expires >= new.expires:
        return False
    settings.license_key = key
    return True


def current(settings, now: _dt.date | None = None) -> Status:
    """Status of this installation's key; remembers the latest day seen
    (settings.license_last_seen — caller saves)."""
    today = effective_today(settings.license_last_seen, now)
    settings.license_last_seen = today.isoformat()
    return status_of(parse(settings.license_key) if settings.license_key else None, today)


def beta_allowed(settings) -> bool:
    """May this installation be offered beta versions? Only with a key that
    allows it; from source (licence not enforced) always."""
    if not enforced():
        return True
    lic = parse(settings.license_key) if settings.license_key else None
    return lic is not None and lic.beta


class LocalSettings:
    """The licence fields of this computer's app.json (license_key, license_last_seen)."""

    def __init__(self):
        from .paths import app_support_dir
        self._file = app_support_dir() / "app.json"
        try:
            self._d = json.loads(self._file.read_text("utf-8"))
        except (OSError, ValueError):
            self._d = {}
        self.license_key = str(self._d.get("license_key") or "")
        self.license_last_seen = str(self._d.get("license_last_seen") or "")

    def save(self) -> None:
        try:
            d = json.loads(self._file.read_text("utf-8"))     # keep what others wrote meanwhile
        except (OSError, ValueError):
            d = {}
        d.update(license_key=self.license_key, license_last_seen=self.license_last_seen)
        self._file.write_text(json.dumps(d, indent=2), "utf-8")
