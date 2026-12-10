"""Node types by name. A node module registers its class with @register."""

from __future__ import annotations

NODE_TYPES: dict[str, type] = {}


class NodeType:
    type: str = ""
    version: int = 1               # raise when the result changes for the same params
    inputs: tuple[str, ...] = ()
    optional: tuple[str, ...] = ()  # read when present
    outputs: tuple[str, ...] = ()
    params_schema: dict = {}       # name -> default
    needs_engine: bool = False     # needs PyTorch (the engine download)
    preview: bool = False          # costs time: "Preview on sample image"; False = updates at once

    def run(self, ctx, params: dict) -> dict:
        raise NotImplementedError


def register(cls: type) -> type:
    NODE_TYPES[cls.type] = cls
    return cls


def get(type_: str) -> NodeType:
    if not NODE_TYPES:
        from . import nodes  # noqa: F401 — registers the built-in nodes
    try:
        return NODE_TYPES[type_]()
    except KeyError:
        raise KeyError(f"Unknown step “{type_}”") from None
