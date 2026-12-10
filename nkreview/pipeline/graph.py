"""Pipeline data: what a study stores (steps and the wires between them, branches
allowed, no loops), and the rules it must keep."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field


class PipelineError(ValueError):
    pass


@dataclass
class Node:
    id: str
    type: str
    params: dict = field(default_factory=dict)
    version: int = 1
    enabled: bool = True
    pos: list | None = None         # [x, y] in the editor, display only


@dataclass
class Pipeline:
    nodes: list[Node] = field(default_factory=list)
    template: str = ""
    edges: list = field(default_factory=list)       # [from id, to id]

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict | None) -> "Pipeline":
        d = d or {}
        nodes = [Node(**n) for n in d.get("nodes", [])]
        if "edges" in d:
            edges = [list(e) for e in d["edges"]]
        else:                           # schema ≤ 2: the order of the steps was the chain
            edges = [[a.id, b.id] for a, b in zip(nodes, nodes[1:])]
        return cls(nodes, d.get("template", ""), edges)

    # ── graph ──────────────────────────────────────
    def parents(self, nid: str) -> list[str]:
        return [a for a, b in self.edges if b == nid]

    def order(self) -> list[Node]:
        """All steps, each after the steps it reads from (stable: file order breaks ties).
        Raises PipelineError on a loop."""
        by_id = {n.id: n for n in self.nodes}
        indeg = {n.id: 0 for n in self.nodes}
        for a, b in self.edges:
            if a not in by_id or b not in by_id:
                raise PipelineError(f"A wire points to a step that does not exist ({a} → {b}).")
            indeg[b] += 1
        ready = [n.id for n in self.nodes if indeg[n.id] == 0]
        out = []
        while ready:
            nid = ready.pop(0); out.append(by_id[nid])
            for a, b in self.edges:
                if a == nid:
                    indeg[b] -= 1
                    if indeg[b] == 0:
                        ready.append(b)
            ready.sort(key=lambda i: self.nodes.index(by_id[i]))
        if len(out) != len(self.nodes):
            raise PipelineError("The workflow has a loop: a step leads back to itself.")
        return out

    def ancestors(self, nid: str) -> set[str]:
        seen, todo = set(), self.parents(nid)
        while todo:
            p = todo.pop()
            if p not in seen:
                seen.add(p); todo += self.parents(p)
        return seen

    def active(self) -> list[Node]:
        """Enabled steps in run order; a switched-off step passes its inputs through."""
        return [n for n in self.order() if n.enabled]

    def fingerprint(self) -> str:
        """Short hash of what changes an image's detection or measurement: the enabled steps'
        type, registry version and params, and the wires between them. Not in it: position,
        template name, switched-off steps, and Export / Review (they run after the results
        exist). A renamed step id counts as a change (the wires name ids)."""
        from .registry import get
        nodes = [n for n in self.active() if n.type not in NO_RESULT_STEPS]
        keep = {n.id for n in nodes}
        d = {"nodes": [[n.id, n.type, get(n.type).version, n.params] for n in nodes],
             "edges": sorted([a, b] for a, b in self.edges if a in keep and b in keep)}
        return hashlib.sha1(json.dumps(d, sort_keys=True, default=str).encode()).hexdigest()[:12]

    def validate(self) -> None:
        """Raise PipelineError with a sentence a user can act on."""
        from .registry import get
        if len({n.id for n in self.nodes}) != len(self.nodes):
            raise PipelineError("Two steps have the same id.")
        nodes = self.active()
        imports = [n for n in nodes if n.type == "import"]
        if len(imports) != 1 or self.ancestors(imports[0].id):
            raise PipelineError("The workflow must start with exactly one Import step.")
        by_type: dict = {}
        for n in nodes:
            by_type.setdefault(n.type, []).append(n.id)
        for a, b in (("measure", "classify"), ("review", "export")):
            for ia in by_type.get(a, []):
                if set(by_type.get(b, [])) & self.ancestors(ia):
                    raise PipelineError(f"“{a.capitalize()}” must come before “{b.capitalize()}”.")
        made = {n.id: set(get(n.type).outputs) for n in nodes}
        for n in nodes:
            nt = get(n.type)
            if n.type == "measure" and "image_display" in nt.inputs:
                raise PipelineError("Measuring must use the original image, not the enhanced one.")
            have = set().union(*(made.get(a, set()) for a in self.ancestors(n.id)))
            missing = [i for i in nt.inputs if i not in have and i not in BASE_INPUTS]
            if missing:
                raise PipelineError(f"Step “{n.id}” needs {', '.join(missing)}, which no step before it makes.")


# Steps that do not change a nucleus's contour or OD.
NO_RESULT_STEPS = ("export", "review")

# Given by the runner for every image, not made by a step.
BASE_INPUTS = ("source", "settings", "review")

TEMPLATES = {
    # today's ODReview: the app's segmentation, OD per nucleus, the export table
    "od_today": ["import", "measure", "export"],
    # pale nuclei too: enhanced image, one propose per model in parallel, merge, checker,
    # then OD on the original. (id, type, params), then the wires.
    "two_stage": ([("import", "import", {}), ("objective", "objective", {}), ("preprocess", "preprocess", {}),
                   ("propose_dab", "propose", {"model": "dab"}),
                   ("propose_instanseg_rgb", "propose", {"model": "instanseg_rgb"}),
                   ("propose_nuclei", "propose", {"model": "nuclei"}),
                   ("propose_instanseg", "propose", {"model": "instanseg"}),
                   ("merge", "merge", {}), ("check", "check", {}), ("review", "review", {}),
                   ("i0", "i0", {}), ("measure", "measure", {}), ("export", "export", {})],
                  [["import", "objective"], ["objective", "preprocess"],
                   *[["preprocess", f"propose_{m}"] for m in ("dab", "instanseg_rgb", "nuclei", "instanseg")],
                   *[[f"propose_{m}", "merge"] for m in ("dab", "instanseg_rgb", "nuclei", "instanseg")],
                   ["merge", "check"], ["check", "review"], ["review", "i0"], ["i0", "measure"],
                   ["measure", "export"]]),
}


def template(name: str) -> Pipeline:
    t = TEMPLATES[name]
    if isinstance(t, tuple):
        nodes, edges = t
        return Pipeline([Node(id=i, type=ty, params=dict(p)) for i, ty, p in nodes], template=name,
                        edges=[list(e) for e in edges])
    return Pipeline([Node(id=x, type=x) for x in t], template=name, edges=[[a, b] for a, b in zip(t, t[1:])])
