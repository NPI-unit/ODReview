"""Licence keys as in ErysReview (prefix ODR1-, own key pair). Run: .venv/bin/python tests/test_license.py"""
import helpers  # noqa: F401  (first: temp HOME)
import datetime as dt
import json
import tempfile
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization

from nkreview import license as lic

KEY = Ed25519PrivateKey.generate()
PUB = __import__("base64").b64encode(KEY.public_key().public_bytes(
    serialization.Encoding.Raw, serialization.PublicFormat.Raw)).decode()
L = lic.License("L-2026-001", "AG Test", dt.date(2026, 1, 1), dt.date(2026, 12, 31))


def test_public_key_matches_the_management_app():
    f = Path(__file__).resolve().parents[1] / "docs" / "license-public-key.txt"
    if f.is_file():                       # source tree only (a release has no docs/)
        assert lic.PUBLIC_KEY_B64 == f.read_text().strip()


def test_signed_key_verifies_and_tampering_fails():
    k = lic.sign(L, KEY)
    assert k.startswith("ODR1-") and lic.parse(k, PUB) == L
    assert lic.parse(k.replace("ODR1-", "ERYS1-"), PUB) is None
    body, sig = k[5:].split(".")
    import base64
    d = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
    d["expires"] = "2099-12-31"
    forged = "ODR1-" + base64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip("=") + "." + sig
    assert lic.parse(forged, PUB) is None
    assert lic.parse("rubbish") is None and lic.parse("") is None


def test_stages():
    assert lic.status_of(L, dt.date(2026, 6, 1)).state == lic.OK
    assert lic.status_of(L, dt.date(2026, 12, 20)).state == lic.EXPIRING
    assert lic.status_of(L, dt.date(2027, 1, 10)).state == lic.GRACE
    assert lic.status_of(L, dt.date(2027, 3, 1)).state == lic.EXPIRED
    assert lic.status_of(None, dt.date(2026, 6, 1)).state == lic.NONE
    assert lic.effective_today("2027-01-01", dt.date(2026, 6, 1)) == dt.date(2027, 1, 1)   # clock turned back


def test_licence_file_is_adopted_into_app_settings():
    root = Path(tempfile.mkdtemp())
    (root / lic.LICENSE_FILE).write_text(lic.sign(L, KEY), "utf-8")
    s = lic.LocalSettings()
    assert lic.adopt_file(s, root, PUB) and s.license_key.startswith("ODR1-")
    s.save()
    assert lic.LocalSettings().license_key == s.license_key
    assert not lic.adopt_file(lic.LocalSettings(), root, PUB)          # same key: nothing new


def test_installer_check_agrees_with_the_app():
    """tools/license_check.py (standard library only) accepts what nkreview.license accepts."""
    import importlib.util, subprocess, sys
    spec = importlib.util.spec_from_file_location("lc", Path(__file__).resolve().parents[1] / "tools" / "license_check.py")
    lc = importlib.util.module_from_spec(spec); spec.loader.exec_module(lc)
    assert lc.PUBLIC_KEY_B64 == lic.PUBLIC_KEY_B64 and lc.PREFIX == lic.PREFIX and lc.LICENSE_FILE == lic.LICENSE_FILE
    lc.PUBLIC_KEY_B64 = PUB
    root = Path(tempfile.mkdtemp())
    (root / lic.LICENSE_FILE).write_text(lic.sign(L, KEY), "utf-8")
    assert lc.find([root], today=dt.date(2026, 6, 1), settings=root / "none.json")[0] == lc.VALID
    (root / lic.LICENSE_FILE).write_text(lic.sign(L, KEY)[:-3] + "AAA", "utf-8")
    assert lc.find([root], today=dt.date(2026, 6, 1), settings=root / "none.json")[0] != lc.VALID


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("ok   ", n)
