"""Build a release ZIP: the `nkreview` package compiled with Cython (no
source; Windows: bytecode), plus everything the installers need. Ported from
ODReview/tools/build_release.py; the Windows Setup.exe packs the staged folder
(installer/windows/odreview.iss).

    .venv-build/bin/python tools/build_release.py                # compile + pack
    .venv-build/bin/python tools/build_release.py --no-compile   # reuse build/cython

.venv-build = Python 3.12 + requirements-lock-macos.txt + cython + setuptools
(never shipped). Output:

    dist/ODReview-<version>-<os>.zip    one top folder ODReview/

Naming and layout are what the updater and ODReview Management expect
(ODReview/docs/lizenz-und-updates.md, ODReview Management). The staged folder is smoke-tested before it is
zipped: the modules import from .so/.pyc only (so the licence is enforced),
the installer's self-test passes, and the test suite runs against them.

**Windows: bytecode (.pyc), not Cython.** Windows 11 Smart App Control
refuses unsigned DLLs it has no reputation for, and a Cython module is a DLL
(.pyd). In one 18.0.4 build it let 59 of 60 through and blocked
profile_diff.pyd — enough for the app not to start. Without a code-signing
certificate the Windows release ships sourceless .pyc instead (docstrings
blanked as below); they are loaded by the signed python.exe and not checked.
Weaker protection than Cython, but it runs everywhere.

**Why Cython, not Nuitka.** Nuitka's compiled methods are a type of their own;
PySide does not recognise them as methods of a QObject, so it never drops their
signal connections when a window is deleted. Rebuilding the main window from
Einstellungen (language / theme / text size) then crashed (segfault) — Nuitka's
PySide6 plugin only helps when PySide itself is compiled in, which it is not
here. Cython's methods are ordinary bound methods to PySide.

Only `__init__.py` (the version), `__main__.py` (starts the app, needed for
`python -m nkreview`) stay as text. Docstrings are blanked
before compiling — line numbers kept, so tracebacks from a lab still point at
the right line of the source.
"""

from __future__ import annotations

import argparse
import ast
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Not inside the repository on macOS: an iCloud-synced Desktop makes conflict
# copies ("sidebar 3.py") of files rewritten in quick succession — they ended
# up compiled into a release. ODREVIEW_BUILD_DIR overrides.
BUILD = Path(os.environ.get("ODREVIEW_BUILD_DIR") or
             (Path.home() / "Library" / "Caches" / "ODReview-build" if sys.platform == "darwin" else ROOT / "build"))
CY_SRC = BUILD / "cython"                 # working copy that gets compiled
PLAIN = {"__init__.py", "__main__.py"}   # stay text: run before anything compiled
CY_DIRECTIVES = {"binding": True,          # methods are real bound methods (PySide!)
                 "annotation_typing": False,   # type hints stay hints, as in Python
                 "always_allow_keywords": True, "embedsignature": False}
STAGE = BUILD / "release" / "ODReview"
DIST = ROOT / "dist"

COMMON = ["assets", "CHANGELOG.md", "LICENSE", "requirements.txt", "tools/check_install.py",
          "tools/license_check.py",           # the installers refuse to install without a valid key
          "vendor/models"]                    # weights of model ft          # the installers refuse to install without a valid key
PER_OS = {
    "macos": ["install.command", "run.command", "run-qt.command", "ODReview installieren.app",
              "requirements-lock-macos.txt", "tools/installer_gui.py"],
    "windows": ["install.bat", "run.bat", "constraints-windows.txt"],
}
# Tests that need the source tree, a real Cellpose model or a display of
# their own are left out of the compiled run; everything else must pass.
SKIP_TESTS = {"test_installer_gui.py",          # drives install.command itself
              "test_windows_install.py",       # reads the lock files of the source tree
              "test_review_flow.py"}           # greps the app's .py source


TARGET = ""          # the OS staged for; set in main()


def this_os() -> str:
    return {"darwin": "macos", "win32": "windows"}.get(sys.platform, sys.platform)


def version() -> str:
    m = re.search(r'__version__\s*=\s*"([^"]+)"', (ROOT / "nkreview" / "__init__.py").read_text())
    return m.group(1)


def tracked(rel: str) -> list[Path]:
    """Files under `rel` that git tracks — never stray copies in the folder
    (e.g. "license 2.py" from a synced Desktop) and never untracked work."""
    out = subprocess.run(["git", "ls-files", "-z", "--", rel], cwd=ROOT, capture_output=True, check=True).stdout
    files = [ROOT / f for f in out.decode("utf-8").split("\0") if f]
    if not files:
        raise SystemExit(f"nothing tracked under {rel}")
    return files


def blank_docstrings(src: str) -> str:
    """Replace every docstring by "" and keep the line count."""
    lines = src.splitlines(keepends=True)
    docs = []
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) \
                    and isinstance(first.value.value, str):
                docs.append(first.value)
    raw = [ln.encode("utf-8") for ln in lines]                         # ast offsets count UTF-8 bytes
    for c in sorted(docs, key=lambda c: c.lineno, reverse=True):      # bottom-up: offsets stay valid
        a, b = c.lineno - 1, c.end_lineno - 1
        joined = raw[a][:c.col_offset] + b'""' + raw[b][c.end_col_offset:]
        raw[a:b + 1] = [b"\n"] * (b - a) + [joined]                   # blank lines above, same count
    out = b"".join(raw).decode("utf-8")
    ast.parse(out)
    if out.count("\n") != src.count("\n"):
        raise SystemExit("blanking docstrings changed the line count")
    return out


def compile_package() -> Path:
    shutil.rmtree(CY_SRC, ignore_errors=True)
    pkg = CY_SRC / "nkreview"
    for f in tracked("nkreview"):
        if f.suffix != ".py":
            continue
        dst = pkg / f.relative_to(ROOT / "nkreview")
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(blank_docstrings(f.read_text(encoding="utf-8")), encoding="utf-8")
    script = (
        "from pathlib import Path\n"
        "from setuptools import setup\n"
        "from Cython.Build import cythonize\n"
        f"mods = [str(p) for p in Path('nkreview').rglob('*.py') if p.name not in {sorted(PLAIN)!r}]\n"
        f"setup(ext_modules=cythonize(mods, language_level=3, quiet=True, compiler_directives={CY_DIRECTIVES!r}),\n"
        "      script_args=['build_ext', '--inplace'])\n")
    print("» Cython: compiling nkreview …", flush=True)
    env = dict(os.environ)
    if sys.platform == "darwin":
        # universal2: one set of modules for Apple silicon and Intel Macs
        env["ARCHFLAGS"] = "-arch arm64 -arch x86_64"
    subprocess.run([sys.executable, "-c", script], cwd=CY_SRC, check=True, env=env)
    if sys.platform == "darwin":
        so = next((CY_SRC / "nkreview").glob("license.*.so"))
        archs = subprocess.run(["lipo", "-archs", str(so)], capture_output=True, text=True).stdout.split()
        if set(archs) != {"arm64", "x86_64"}:
            raise SystemExit(f"modules are not universal2: {archs}")
    return module_file()


def compile_bytecode() -> Path:
    """Windows: every module (but PLAIN) as a sourceless .pyc next to where its
    .py was — see "Windows: bytecode" above. The .py of PLAIN stay as text."""
    import py_compile
    shutil.rmtree(CY_SRC, ignore_errors=True)
    pkg = CY_SRC / "nkreview"
    print("» Bytecode: compiling nkreview …", flush=True)
    for f in tracked("nkreview"):
        if f.suffix != ".py":
            continue
        rel = f.relative_to(ROOT)
        dst = CY_SRC / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(blank_docstrings(f.read_text(encoding="utf-8")), encoding="utf-8")
        if f.name not in PLAIN:
            # dfile: tracebacks name nkreview/….py, so line numbers point into the source
            py_compile.compile(str(dst), cfile=str(dst.with_suffix(".pyc")), dfile=rel.as_posix(), doraise=True,
                               invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH)
            dst.unlink()
    return module_file()


def module_file() -> Path:
    """The compiled package folder (build/cython/nkreview); every module built
    (.so/.pyd from Cython, or .pyc on Windows)."""
    pkg = CY_SRC / "nkreview"
    if TARGET == "windows":
        pyc = [p for p in pkg.rglob("*.pyc") if "__pycache__" not in p.parts]
        if not pyc or list(pkg.rglob("*.pyd")):
            raise SystemExit("not compiled to bytecode: run without --no-compile")
        return pkg
    py = [p for p in pkg.rglob("*.py") if p.name not in PLAIN]
    missing = [p for p in py if not list(p.parent.glob(f"{p.stem}.*.so")) + list(p.parent.glob(f"{p.stem}.*.pyd"))]
    if not py or missing:
        raise SystemExit(f"not compiled: {[str(m.relative_to(pkg)) for m in missing] or 'nothing built'}")
    return pkg


def build_commit() -> str:
    """The commit this build comes from; "-dirty" when tracked files differ
    from it. publish_release.py signs a ZIP only if this equals the tag's commit."""
    sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT,
                           capture_output=True, text=True).stdout.strip()
    return (sha or "unknown") + ("-dirty" if dirty else "")


def stage(os_: str, module: Path) -> Path:
    shutil.rmtree(STAGE.parent, ignore_errors=True)
    STAGE.mkdir(parents=True)
    for f in module.rglob("*"):                    # compiled modules + the plain __init__/__main__
        if (f.suffix in (".so", ".pyd", ".pyc") and "__pycache__" not in f.parts) or f.name in PLAIN:
            dst = STAGE / "nkreview" / f.relative_to(module)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, dst)
    for src in tracked("nkreview"):                # data files of the package (default studies, help pages)
        if src.suffix not in (".py", ".pyi", ".c", ".pyx"):
            dst = STAGE / src.relative_to(ROOT)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
    for rel in COMMON + PER_OS[os_]:
        for src in tracked(rel):                   # a folder: its tracked files; a file: itself
            dst = STAGE / src.relative_to(ROOT)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst, follow_symlinks=False)
    (STAGE / "BUILD_COMMIT").write_text(build_commit() + "\n")
    leaked = [p for p in (STAGE / "nkreview").rglob("*") if p.suffix in (".py", ".pyi", ".c", ".pyx")
              and p.name not in PLAIN]
    if leaked:
        raise SystemExit(f"source files ended up in the release: {leaked}")
    return STAGE





def smoke_test(stage_dir: Path, py_cmd: list[str] | None = None, label: str = "") -> None:
    """py_cmd: how to run Python (default: this one)."""
    py_cmd = py_cmd or [sys.executable]
    if label:
        print(f"» Tests {label}", flush=True)
    probe = ("import nkreview, nkreview.license as l, nkreview.qt.app as a;"
             "assert l.__file__.endswith(('.so', '.pyd', '.pyc')) and a.__file__.endswith(('.so', '.pyd', '.pyc'));"
             "assert l.enforced(), 'licence not enforced';"
             "assert not (l.parse.__doc__ or ''), 'docstrings left in';"
             "print('compiled', nkreview.__version__, 'enforced')")
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    env.pop("ODREVIEW_LICENSE_ENFORCE", None)
    subprocess.run([*py_cmd, "-c", probe], cwd=stage_dir, env=env, check=True)
    subprocess.run([*py_cmd, "tools/check_install.py"], cwd=stage_dir, env=env, check=True)

    # The test suite against the compiled module: a throw-away copy of the
    # staged folder with tests/ beside it (tests import from their parent).
    with tempfile.TemporaryDirectory() as tmp:
        run = Path(tmp) / "ODReview"
        shutil.copytree(stage_dir, run, symlinks=True)
        for src in tracked("tests"):
            dst = run / src.relative_to(ROOT)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        # The compiled module always enforces the licence; for the tests it
        # behaves as from source (ODREVIEW_LICENSE_ENFORCE decides). Only in this
        # throw-away run — nothing of it is shipped.
        hook = Path(tmp) / "hook"; hook.mkdir()
        (hook / "sitecustomize.py").write_text(
            f"import os, sys\nsys.path.insert(0, {str(run)!r})\nimport nkreview.license as _l\n"
            "_l.enforced = lambda: os.environ.get('ODREVIEW_LICENSE_ENFORCE') == '1'\n")
        test_env = dict(env, PYTHONPATH=str(hook))
        failed = []
        tests = sorted(p for p in (run / "tests").glob("test_*.py") if p.name not in SKIP_TESTS)
        for t in tests:
            r = subprocess.run([*py_cmd, str(t)], cwd=run, env=test_env, capture_output=True,
                               text=True, encoding="utf-8", errors="replace")
            print(("  ok   " if r.returncode == 0 else "  FAIL ") + t.name, flush=True)
            if r.returncode != 0:
                failed.append((t.name, (r.stdout + r.stderr)[-1500:]))
        if failed:
            for name, out in failed:
                print(f"\n── {name} ──\n{out}")
            raise SystemExit(f"{len(failed)} test(s) failed against the compiled module")


def pack(stage_dir: Path, os_: str, ver: str) -> Path:
    DIST.mkdir(exist_ok=True)
    out = DIST / f"ODReview-{ver}-{os_}.zip"
    out.unlink(missing_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(stage_dir.rglob("*")):
            arc = Path("ODReview") / p.relative_to(stage_dir)
            if p.is_symlink():
                info = zipfile.ZipInfo(str(arc))
                info.external_attr = (0o120777 << 16)
                z.writestr(info, os.readlink(p))
            elif p.is_file():
                z.write(p, arc)                    # keeps the executable bits of the .command files
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-compile", action="store_true", help="reuse the modules in build/cython")
    ap.add_argument("--no-tests", action="store_true", help="skip the smoke test (not for releases)")
    ap.add_argument("--os", choices=("macos", "windows"), help="stage for this OS (windows on a Mac: bytecode, "
                    "to check the layout; the Setup.exe is still built on Windows)")
    a = ap.parse_args()
    if sys.version_info[:2] != (3, 12):
        raise SystemExit("build with Python 3.12 (.venv-build) — the installers run 3.12")
    global TARGET
    os_, ver = a.os or this_os(), version()
    TARGET = os_
    build = compile_bytecode if os_ == "windows" else compile_package
    module = module_file() if a.no_compile else build()
    d = stage(os_, module)
    if not a.no_tests:
        smoke_test(d, label="(this Mac)" if os_ == "macos" else "")
    out = pack(d, os_, ver)
    print(f"\n✓ {out}  ({out.stat().st_size / 1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
