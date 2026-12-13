"""Merging models in rank order and splitting into rounds (plan task 2, research R4/R6)."""

import helpers  # noqa: F401,E402  (first: temp HOME/APPDATA, Qt offscreen; never the real app data)
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np

from nkreview.detection import rank

N = 200


def disc(y, x, r):
    yy, xx = np.ogrid[:N, :N]
    return ((yy - y) ** 2 + (xx - x) ** 2 <= r * r).astype(np.int32)


def blank():
    return np.full((N, N, 3), 200, np.uint8)


def test_one_model_keeps_its_labels_and_splits_by_paleness():
    lab = disc(50, 50, 8) + 2 * disc(140, 140, 8)
    img = blank()
    img[lab == 1] = 160                         # 40 darker than the background
    img[lab == 2] = 195                         # 5 darker: pale
    r = rank.rank({"nuclei_ft": lab}, img, {"pale_grey": 15})
    assert np.array_equal(r.labels > 0, lab > 0)
    assert r.round_of == [1, 2] and r.found_by == [["nuclei_ft"], ["nuclei_ft"]]


def test_two_models_split_by_agreement_and_contour_from_the_higher_rank():
    a, b = disc(30, 30, 6), disc(31, 30, 7)                        # IoU ≥ 0.3
    r = rank.rank({"nuclei_ft": a, "instanseg": b + 2 * disc(120, 120, 6)}, blank(), {"agree_min": 2})
    assert r.found_by == [["instanseg", "nuclei_ft"], ["instanseg"]]
    assert r.round_of == [1, 2]
    assert np.array_equal(r.labels == 1, a > 0)                    # ft's contour


def test_a_fragment_inside_a_higher_ranked_object_is_dropped():
    big, frag = disc(60, 60, 14), disc(60, 60, 4)
    assert rank.rank({"nuclei_ft": big, "instanseg": frag}, blank(), {}).labels.max() == 1


def test_split_renumbers_round_one_and_lists_round_two():
    a = disc(30, 30, 6)
    r = rank.rank({"nuclei_ft": a, "instanseg": a + 2 * disc(120, 120, 6)}, blank(), {"agree_min": 2})
    one, two = rank.split(r)
    assert one.max() == 1 and np.array_equal(one > 0, a > 0) and two == [1]


def test_no_model_gives_empty_result():
    r = rank.rank({}, blank(), {})
    assert r.labels.shape == (N, N) and r.labels.max() == 0 and r.found_by == []


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("ok   ", name)
