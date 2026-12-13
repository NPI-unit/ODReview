"""Pipeline data, rules and runner, without models.

    ./.venv/bin/python tests/test_pipeline.py        (pytest works too)
"""

from __future__ import annotations

import helpers  # noqa: F401,E402  (first: temp HOME/APPDATA, Qt offscreen; never the real app data)
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nkreview.analysis import analyze  # noqa: E402
from nkreview.pipeline import Context, Node, Pipeline, PipelineError, run, template  # noqa: E402
from nkreview.pipeline.runner import source_key  # noqa: E402
from nkreview.state import Review, Settings, load_image  # noqa: E402
from nkreview.study import ImageInfo  # noqa: E402


def _image(folder: Path) -> ImageInfo:
    from PIL import Image
    img = np.full((200, 260, 3), 216, np.uint8)
    yy, xx = np.mgrid[:200, :260]
    img[(yy - 100) ** 2 + (xx - 130) ** 2 <= 30 ** 2] = 150
    p = folder / "x_001.png"; Image.fromarray(img).save(p)
    return ImageInfo(p, folder, {"subject": "A"})


def _raises(pipe: Pipeline, words: str) -> None:
    try:
        pipe.validate()
    except PipelineError as e:
        assert words in str(e), e
    else:
        raise AssertionError("no error")


def test_rules():
    template("od_today").validate()
    _raises(Pipeline([Node("m", "measure")]), "start with exactly one Import")
    _raises(Pipeline([Node("i", "import"), Node("e", "export")]), "needs measures")
    _raises(Pipeline([Node("i", "import"), Node("i", "measure")]), "same id")


def test_branches_and_loops():
    # import feeds two measure branches, each with its own export: allowed
    p = Pipeline([Node("i", "import"), Node("m1", "measure"), Node("m2", "measure"),
                  Node("e1", "export"), Node("e2", "export")],
                 edges=[["i", "m1"], ["i", "m2"], ["m1", "e1"], ["m2", "e2"]])
    p.validate()
    assert [n.id for n in p.order()] == ["i", "m1", "m2", "e1", "e2"]
    assert p.ancestors("e2") == {"i", "m2"}
    p.edges.append(["e1", "i"])
    _raises(p, "loop")
    # an export whose branch has no measure step is refused, even if another branch has one
    q = Pipeline([Node("i", "import"), Node("m", "measure"), Node("e", "export")],
                 edges=[["i", "m"], ["i", "e"]])
    _raises(q, "needs measures")
    # a switched-off step passes through
    r = template("od_today"); r.nodes.insert(1, Node("x", "measure", enabled=False))
    r.edges = [["import", "x"], ["x", "measure"], ["measure", "export"]]
    r.validate()


def test_roundtrip():
    p = template("od_today")
    assert Pipeline.from_dict(p.to_dict()) == p


def test_same_rows_as_analyze_and_import_is_cached():
    with tempfile.TemporaryDirectory() as d:
        info = _image(Path(d))
        s = Settings(method="threshold")
        direct = analyze(info.folder, info.path, load_image(info.path), s, Review()).rows
        cache: dict = {}
        key = source_key(info.path, s)
        ctx = run(template("od_today"), Context({"source": info, "settings": s, "review": Review()}), cache, key)
        assert ctx["measures"].rows == direct
        assert len(ctx["table"]) == 1 and ctx["table"][0]["subject"] == "A"
        assert len(cache) == 1                                    # import only: the rest reads the review
        from nkreview.pipeline import registry
        imp = registry.NODE_TYPES["import"]
        calls = []
        orig = imp.run
        imp.run = lambda self, c, p: calls.append(1) or orig(self, c, p)
        try:
            run(template("od_today"), Context({"source": info, "settings": s, "review": Review()}), cache, key)
            assert calls == []
            run(template("od_today"), Context({"source": info, "settings": s, "review": Review()}), cache,
                source_key(info.path, Settings(method="threshold", threshold=0.1)))
            assert calls == [1]                                   # other settings: run again
        finally:
            imp.run = orig



def test_branches_see_only_upstream_and_preview_reuses_cache():
    from nkreview.pipeline import Cancelled, registry
    calls = []

    class Prop(registry.NodeType):
        type = "t_prop"; inputs = ("image_original",); outputs = ("proposals",); preview = True
        params_schema = {"model": "a"}
        def run(self, ctx, params):
            calls.append(params["model"]); return {"proposals": params["model"]}

    class Merge(registry.NodeType):
        type = "t_merge"; inputs = ("proposals",); outputs = ("candidates",)
        def run(self, ctx, params):
            return {"candidates": [v for _, v in ctx.all("proposals")]}

    registry.register(Prop); registry.register(Merge)
    try:
        with tempfile.TemporaryDirectory() as d:
            info = _image(Path(d)); s = Settings()
            p = Pipeline([Node("i", "import"), Node("a", "t_prop", {"model": "a"}), Node("b", "t_prop", {"model": "b"}),
                          Node("m", "t_merge"), Node("only_a", "t_merge")],
                         edges=[["i", "a"], ["i", "b"], ["a", "m"], ["b", "m"], ["a", "only_a"]])
            new = lambda: Context({"source": info, "settings": s, "review": Review()})
            cache: dict = {}; key = source_key(info.path, s)
            # preview of one proposer: runs import and that proposer, nothing else
            ctx = run(p, new(), cache, key, upto="b")
            assert calls == ["b"] and "candidates" not in ctx.values
            # preview of the merge: reuses b from the cache, runs a; sees both branches
            ctx = run(p, new(), cache, key, upto="m")
            assert calls == ["b", "a"] and ctx["candidates"] == ["a", "b"]
            # a step on branch a never sees branch b
            ctx = run(p, new(), cache, key)
            assert calls == ["b", "a"] and [v for k, v in ctx.all("candidates") if k == "only_a"] == [["a"]]
            # another parameter on a: only a and what follows it run again
            p.nodes[1].params["model"] = "a2"
            run(p, new(), cache, key)
            assert calls == ["b", "a", "a2"]
            # cancel
            c = new(); c.cancelled = lambda: True
            try:
                run(p, c, cache, key); raise AssertionError("not cancelled")
            except Cancelled:
                pass
    finally:
        registry.NODE_TYPES.pop("t_prop"); registry.NODE_TYPES.pop("t_merge")


def test_new_steps_give_todays_result():
    """T054: objective, review and I₀ with their defaults measure as analyze() does; merge
    joins the proposals in trust order whatever the branch order; two_stage is valid."""
    from nkreview.analysis import area_limits
    from nkreview.detection.merge import merge
    from nkreview.pipeline import registry
    from nkreview.pipeline.nodes.steps import Proposal
    template("two_stage").validate()
    with tempfile.TemporaryDirectory() as d:
        info = _image(Path(d))
        s = Settings(method="threshold", min_cell_area=50, edge_margin=3)
        direct = analyze(info.folder, info.path, load_image(info.path), s, Review()).rows
        ids = ["import", "objective", "review", "i0", "measure", "export"]
        p = Pipeline([Node(i, i) for i in ids], edges=[[a, b] for a, b in zip(ids, ids[1:])])
        ctx = run(p, Context({"source": info, "settings": s, "review": Review()}))
        assert ctx["size_limits"] == area_limits(s, info.path)
        assert ctx["measures"].rows == direct
        assert ctx["i0"].fields and ctx["i0"].overrides == {}
        # a changed I₀ step changes the measurement
        p.nodes[3].params = {"fields": 1}
        ctx = run(p, Context({"source": info, "settings": s, "review": Review()}))
        assert ctx["i0"].overrides == {"i0_fields": 1} and all(len(c.fields) <= 1 for c in ctx["measures"].cells.values())
    # merge: proposals arrive in any branch order, trust order decides
    a = np.zeros((40, 40), np.int32); a[5:15, 5:15] = 1
    b = np.zeros((40, 40), np.int32); b[6:16, 6:16] = 1; b[25:35, 25:35] = 2
    img = np.full((40, 40, 3), 200, np.uint8)

    class Ctx(Context):
        pass
    info = ImageInfo(Path("x.png"), Path("."), {})
    c = Ctx({"image_original": img, "source": info, "settings": Settings()},
            branches={"proposals": [("p2", Proposal("instanseg", b)), ("p1", Proposal("dab", a))]})
    cand = registry.get("merge").run(c, {})["candidates"]
    want, src = merge({"dab": a, "instanseg": b})
    assert (cand.labels == want).all() and cand.sources == src and cand.features.shape[0] == 2

def test_classify_node_equals_analysis_class():
    from PIL import Image
    from nkreview.classes import template
    from nkreview.pipeline.registry import get
    with tempfile.TemporaryDirectory() as d:
        info = _image(Path(d))
        s = Settings(method="threshold", pos_threshold=0.05)
        res = analyze(info.folder, info.path, np.array(Image.open(info.path)), s, Review())
        assert res.rows
        node = get("classify")
        out = node.run({"measures": res, "settings": s}, {"schema": ""})["classes"]
        assert out == {r["cell"]: r["class"] for r in res.rows} and set(out.values()) <= {"negative", "positive"}
        k = node.run({"measures": res, "settings": s}, {"schema": "ki67_4"})["classes"]
        assert set(k.values()) <= set(c["key"] for c in template("ki67_4")["classes"])


if __name__ == "__main__":
    failed = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn(); print("ok   ", name)
            except Exception as e:          # noqa: BLE001
                failed += 1; print("FAIL ", name, f"{type(e).__name__}: {e}")
    sys.exit(1 if failed else 0)
