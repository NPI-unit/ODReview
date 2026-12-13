"""Images or folders dropped on the main window: link their folders to the study, or copy the
images into one of the study's folders. No Qt here; the window asks and shows the progress."""

from __future__ import annotations

from pathlib import Path

from .state import IMG_EXTS, list_images


def is_image(p: Path) -> bool:
    return p.is_file() and p.suffix.lower() in IMG_EXTS and not p.name.startswith(".")


def images_in(paths: list[Path]) -> list[Path]:
    """Every image the drop brings: dropped images, and the images under dropped folders."""
    out: list[Path] = []
    for p in paths:
        out += list_images(p) if p.is_dir() else ([p] if is_image(p) else [])
    return out


def _inside(p: Path, folder: Path) -> bool:
    return p == folder or folder in p.parents


def folders_to_link(paths: list[Path], study_folders: list[str]) -> list[Path]:
    """The folders the study does not read yet: a dropped folder, or the folder of a dropped image.
    A folder inside one the study has is already read (sub-folders count)."""
    have = [Path(f).resolve() for f in study_folders]
    out: list[Path] = []
    for p in paths:
        f = (p if p.is_dir() else p.parent).resolve()
        if not p.is_dir() and not is_image(p):
            continue
        if any(_inside(f, h) for h in have + out):
            continue
        out = [o for o in out if not _inside(o, f)] + [f]     # a parent replaces its sub-folders
    return out


WIDE = 50          # more images than this beyond the dropped ones: the dialog warns


def count_images(folder: Path, cap: int = WIDE + 1) -> int:
    """Images under `folder` as the study would read them, counting stops at `cap` (the Desktop is big)."""
    import os
    n = 0
    for root, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d != "outputs"]
        n += sum(1 for f in files if Path(f).suffix.lower() in IMG_EXTS and not f.startswith("."))
        if n >= cap:
            break
    return n


def wide_links(paths: list[Path], links: list[Path]) -> list[tuple[Path, int]]:
    """Linked folders that bring clearly more than what was dropped: (folder, images in it, capped).
    Happens when single images are dropped and their folder is, say, the Desktop."""
    dropped = len(images_in(paths))
    out = []
    for f in links:
        if any(p.is_dir() and p.resolve() == f for p in paths):
            continue                                  # a folder dropped as itself is meant whole
        n = count_images(f, dropped + WIDE + 1)
        if n > dropped + WIDE:
            out.append((f, n))
    return out


def merged_folders(study_folders: list[str], new: list[Path]) -> list[str]:
    """The study's folder list with the new ones; a study folder inside a new one goes (read twice otherwise)."""
    keep = [f for f in study_folders if not any(_inside(Path(f).resolve(), n) for n in new)]
    return keep + [str(n) for n in new]


def copy_plan(paths: list[Path], target: Path) -> tuple[list[tuple[Path, Path]], list[Path]]:
    """(source, destination) pairs; a dropped folder keeps its name and inner structure.
    Second: images skipped because a file of that name is already there (nothing is overwritten)."""
    plan: list[tuple[Path, Path]] = []
    skipped: list[Path] = []
    for p in paths:
        if p.is_dir():
            pairs = [(src, target / p.name / src.relative_to(p.resolve())) for src in list_images(p)]
        elif is_image(p):
            pairs = [(p, target / p.name)]
        else:
            continue
        for src, dst in pairs:
            if Path(src).resolve() == dst.resolve():
                continue                                   # already in that folder
            (skipped if dst.exists() else plan).append(src if dst.exists() else (src, dst))
    return plan, skipped


def _selftest() -> None:
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        d = Path(d).resolve()
        (d / "study").mkdir(); (d / "new" / "sub").mkdir(parents=True)
        for f in ("new/a.tif", "new/sub/b.png", "new/notes.txt", "loose.jpg", "study/c.tif"):
            (d / f).write_bytes(b"x")
        drop = [d / "new", d / "loose.jpg", d / "study" / "c.tif"]
        assert sorted(p.name for p in images_in(drop)) == ["a.tif", "b.png", "c.tif", "loose.jpg"]
        assert folders_to_link(drop[:1], [str(d / "study")]) == [d / "new"]
        assert folders_to_link(drop, [str(d / "study")]) == [d]          # loose.jpg sits in d
        assert merged_folders([str(d / "study"), "/elsewhere"], [d]) == ["/elsewhere", str(d)]
        assert wide_links(drop, [d]) == []                               # d holds only a few images
        for k in range(WIDE + 5):
            (d / "study" / f"m{k}.tif").write_bytes(b"x")
        assert wide_links(drop, [d])[0][0] == d and wide_links(drop[:1], [d / "new"]) == []
        assert folders_to_link([d / "new" / "sub", d / "new"], []) == [d / "new"]
        (d / "study" / "loose.jpg").write_bytes(b"old")
        plan, skipped = copy_plan(drop, d / "study")
        assert sorted(dst.relative_to(d).as_posix() for _, dst in plan) == ["study/new/a.tif", "study/new/sub/b.png"]
        assert skipped == [d / "loose.jpg"]


if __name__ == "__main__":
    _selftest(); print("ok")
