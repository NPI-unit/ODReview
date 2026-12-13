"""The shared helpers work and keep HOME away from the real one (T003)."""
import helpers  # noqa: F401  (first: isolates HOME)
import os
from pathlib import Path

from helpers import circle, ellipse, settle, synthetic_image, temp_study


def test_home_is_not_the_real_one():
    import pwd
    real = pwd.getpwuid(os.getuid()).pw_dir
    assert Path(os.environ["HOME"]) != Path(real)
    from nkreview.paths import app_support_dir
    assert not str(app_support_dir()).startswith(real + "/Library")


def test_shapes_and_study():
    assert circle((21, 21), 10, 10, 5).sum() in range(75, 85)
    e = ellipse((41, 41), 20, 20, 5, 15)
    assert e[20, 5:35].sum() > e[5:35, 20].sum()
    img, lab = synthetic_image(cells=((50, 50, 10, 100), (120, 120, 8, 150)))
    assert lab.max() == 2 and img[50, 50, 0] == 100
    s, folder = temp_study(3)
    assert len(s.images()) == 3 and str(folder) in s.folders[0]
    settle(0.05)


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("ok   ", n)
