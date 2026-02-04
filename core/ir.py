"""
core/ir.py  ─  Intermediate Representation for a workflow graph.

The GUI writes FlowGraph objects.  The code-generator and the runtime
interpreter both read them.  JSON round-trip is built in.
"""

from __future__ import annotations
from dataclasses import dataclass, field, asdict
from typing import Any, Optional
import json
import uuid


# ---------------------------------------------------------------------------
# Edge conditions  (the logic that lives on connections)
# ---------------------------------------------------------------------------

@dataclass
class Condition:
    """
    A single conditional rule on an edge.

    condition_type:
        "always"         – unconditional (default)
        "repeat_while"   – loop back while *expression* is truthy
        "repeat_n"       – loop back exactly *n* times
        "if_gt" / "if_lt"/ "if_eq" – branch on upstream result

    expression:
        Free-text expression evaluated against upstream result.
        e.g.  "result > 50"   or   "result.value < 100"

    max_iterations:
        Safety cap for repeat loops (default 100).
    """
    condition_type:  str           = "always"
    expression:      Optional[str] = None
    max_iterations:  int           = 100
    repeat_count:    int           = 1       # used by repeat_n


# ---------------------------------------------------------------------------
# Nodes & Edges
# ---------------------------------------------------------------------------

@dataclass
class FlowNode:
    """One box on the canvas."""
    node_id:    str                  # unique, e.g. uuid4
    class_name: str                  # maps to a discovered class
    params:     dict[str, Any]       = field(default_factory=dict)
    position:   dict[str, float]     = field(default_factory=lambda: {"x": 0.0, "y": 0.0})
    label:      Optional[str]        = None   # user-editable label


@dataclass
class FlowEdge:
    """One arrow on the canvas."""
    edge_id:   str
    source_id: str                   # FlowNode.node_id
    target_id: str                   # FlowNode.node_id
    condition: Condition             = field(default_factory=Condition)


# ---------------------------------------------------------------------------
# The full graph
# ---------------------------------------------------------------------------

@dataclass
class FlowGraph:
    """
    Top-level container.  This is what gets saved / loaded / exported.
    """
    graph_id:  str                          = field(default_factory=lambda: str(uuid.uuid4()))
    name:      str                          = "Untitled Flow"
    nodes:     list[FlowNode]               = field(default_factory=list)
    edges:     list[FlowEdge]               = field(default_factory=list)

    # ------------------------------------------------------------------
    # Convenience mutators  (used by the GUI layer)
    # ------------------------------------------------------------------

    def add_node(self, class_name: str, position: dict[str, float] | None = None, **params) -> FlowNode:
        node = FlowNode(
            node_id    = str(uuid.uuid4()),
            class_name = class_name,
            params     = params,
            position   = position or {"x": 0.0, "y": 0.0},
        )
        self.nodes.append(node)
        return node

    def remove_node(self, node_id: str) -> None:
        self.nodes = [n for n in self.nodes if n.node_id != node_id]
        # also remove dangling edges
        self.edges = [e for e in self.edges if e.source_id != node_id and e.target_id != node_id]

    def add_edge(self, source_id: str, target_id: str, condition: Condition | None = None) -> FlowEdge:
        edge = FlowEdge(
            edge_id   = str(uuid.uuid4()),
            source_id = source_id,
            target_id = target_id,
            condition = condition or Condition(),
        )
        self.edges.append(edge)
        return edge

    def remove_edge(self, edge_id: str) -> None:
        self.edges = [e for e in self.edges if e.edge_id != edge_id]

    # ------------------------------------------------------------------
    # Serialisation
    # ------------------------------------------------------------------

    def to_dict(self) -> dict:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2)

    @classmethod
    def from_dict(cls, data: dict) -> "FlowGraph":
        nodes = [FlowNode(**n) for n in data.get("nodes", [])]
        edges = [
            FlowEdge(
                edge_id   = e["edge_id"],
                source_id = e["source_id"],
                target_id = e["target_id"],
                condition = Condition(**e.get("condition", {})),
            )
            for e in data.get("edges", [])
        ]
        return cls(
            graph_id = data.get("graph_id", str(uuid.uuid4())),
            name     = data.get("name", "Untitled Flow"),
            nodes    = nodes,
            edges    = edges,
        )

    @classmethod
    def from_json(cls, json_str: str) -> "FlowGraph":
        return cls.from_dict(json.loads(json_str))