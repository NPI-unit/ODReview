"""Runs a pipeline on one image, step by step, and skips a step whose inputs
and params are unchanged (cache key chained from the source file onwards)."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from .graph import Pipeline
from .registry import get


class Cancelled(Exception):
    pass


@dataclass
class Context:
    values: dict = field(default_factory=dict)
    progress: Callable[[float, str], None] = lambda f, t: None
    cancelled: Callable[[], bool] = lambda: False
    branches: dict = field(default_factory=dict)    # name -> [(step id, value)] from all upstream steps

    def __getitem__(self, k):
        return self.values[k]

    def get(self, k, default=None):
        return self.values.get(k, default)

    def all(self, k) -> list:
        """Every upstream step's value for k, in run order (parallel branches: one each)."""
        return list(self.branches.get(k, []))


def source_key(path: Path, settings) -> str:
    st = Path(path).stat()
    s = json.dumps(settings.__dict__ if settings is not None else None, default=str, sort_keys=True)
    return hashlib.sha1(f"{Path(path).resolve()}|{st.st_mtime_ns}|{st.st_size}|{s}".encode()).hexdigest()


def run(pipe: Pipeline, ctx: Context, cache: dict | None = None, key: str = "",
        upto: str | None = None) -> Context:
    """`ctx.values` holds source (ImageInfo), settings, review. `cache` maps step key ->
    outputs; pass the same dict again to reuse what did not change. `upto`: only that step and
    the steps it reads from (preview on a sample image). Each step sees only its upstream steps.
    shortcut: the cache lives in memory only; keep it on disk once whole studies run headless."""
    pipe.validate()
    nodes = pipe.active()
    if upto is not None:
        want = pipe.ancestors(upto) | {upto}
        nodes = [n for n in nodes if n.id in want]
    base = dict(ctx.values)
    keys: dict = {}                 # step id -> cache key, chained from its upstream steps
    lives: dict = {}                # step id -> reads the review, itself or upstream
    outs: dict = {}                 # step id -> its outputs
    root = key
    for i, n in enumerate(nodes):
        if ctx.cancelled():
            raise Cancelled()
        nt = get(n.type)
        params = {**nt.params_schema, **n.params}
        up = [u.id for u in nodes[:i] if u.id in pipe.ancestors(n.id)]     # run order
        key = hashlib.sha1(json.dumps([[keys[u] for u in sorted(up)] or [root], n.type, nt.version, params],
                                      sort_keys=True, default=str).encode()).hexdigest()
        keys[n.id] = key
        # the review changes with every click: steps that read it, and all after them, run each time
        live = lives[n.id] = ("review" in nt.inputs or "review" in nt.optional
                              or any(lives[u] for u in up))
        if cache is not None and not live and key in cache:
            outs[n.id] = cache[key]
            continue
        view = Context(dict(base), ctx.progress, ctx.cancelled)
        for u in up:
            view.values.update(outs[u])
            for name, v in outs[u].items():
                view.branches.setdefault(name, []).append((u, v))
        ctx.progress(i / len(nodes), n.id)
        out = nt.run(view, params)
        if set(out) != set(nt.outputs):
            raise RuntimeError(f"Step {n.type} returned {sorted(out)}, not {sorted(nt.outputs)}")
        outs[n.id] = out
        if cache is not None and not live:
            cache[key] = out
    for n in nodes:
        ctx.values.update(outs[n.id])
        for name, v in outs[n.id].items():
            ctx.branches.setdefault(name, []).append((n.id, v))
    ctx.progress(1.0, "")
    return ctx
