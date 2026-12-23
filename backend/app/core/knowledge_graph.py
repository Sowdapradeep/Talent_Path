"""C04 Skill knowledge graph (NetworkX).

Nodes: role:*, tech:*, concept:*.  Edges (attribute `kind`):
  role -> tech       requires (level)
  tech -> concept    contains
  concept -> concept prereq_of   (prereq -> dependent)
  tech -> tech       related     (reason)
Related knowledge personalises roadmaps and recommendations but never counts
as verified competency (Section 7 of the brief)."""
from __future__ import annotations

import networkx as nx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import CareerRole, Concept, ConceptPrereq, RoleTechnology, Technology, TechRelation

_cache: dict[int, nx.DiGraph] = {}


def build_graph(db: Session) -> nx.DiGraph:
    """Build the NetworkX knowledge graph: technologies containing concepts, prerequisite edges between concepts, roles
    needing technologies and related technologies.
    """
    g = nx.DiGraph()
    for t in db.scalars(select(Technology)):
        g.add_node(f"tech:{t.id}", kind="tech", name=t.name, category=t.category)
    for c in db.scalars(select(Concept)):
        g.add_node(f"concept:{c.id}", kind="concept", name=c.name, tech=c.technology_id,
                   difficulty=c.difficulty, hours=c.est_hours)
        g.add_edge(f"tech:{c.technology_id}", f"concept:{c.id}", kind="contains")
    for p in db.scalars(select(ConceptPrereq)):
        g.add_edge(f"concept:{p.prereq_id}", f"concept:{p.concept_id}", kind="prereq_of")
    for r in db.scalars(select(CareerRole)):
        g.add_node(f"role:{r.id}", kind="role", name=r.name)
    for rt in db.scalars(select(RoleTechnology)):
        g.add_edge(f"role:{rt.role_id}", f"tech:{rt.technology_id}", kind="requires", level=rt.required_level)
    for rel in db.scalars(select(TechRelation)):
        g.add_edge(f"tech:{rel.from_tech}", f"tech:{rel.to_tech}", kind="related", reason=rel.reason)
    return g


def graph(db: Session) -> nx.DiGraph:
    """Return the knowledge graph for this database, built once and cached."""
    key = id(db.get_bind())
    if key not in _cache:
        _cache[key] = build_graph(db)
    return _cache[key]


def reset_cache() -> None:
    """Forget the cached knowledge graphs, so the next call rebuilds them (after catalog changes)."""
    _cache.clear()


def prereq_subgraph(g: nx.DiGraph) -> nx.DiGraph:
    """Return a graph of concepts and prerequisite edges only."""
    edges = [(u, v) for u, v, d in g.edges(data=True) if d["kind"] == "prereq_of"]
    sg = nx.DiGraph()
    sg.add_nodes_from(n for n, d in g.nodes(data=True) if d["kind"] == "concept")
    sg.add_edges_from(edges)
    return sg


def all_prereqs(g: nx.DiGraph, concept_id: str) -> set[str]:
    """Transitive prerequisites of a concept (concept ids, without prefix)."""
    sg = prereq_subgraph(g)
    return {n.split(":", 1)[1] for n in nx.ancestors(sg, f"concept:{concept_id}")}


def concepts_for_technology(g: nx.DiGraph, tech_id: str, max_difficulty: int = 3) -> list[str]:
    """Return a technology's concepts up to a difficulty, easiest first."""
    return sorted(
        (v.split(":", 1)[1] for _, v, d in g.out_edges(f"tech:{tech_id}", data=True)
         if d["kind"] == "contains" and g.nodes[v]["difficulty"] <= max_difficulty),
        key=lambda c: (g.nodes[f"concept:{c}"]["difficulty"], c),
    )


def related_technologies(g: nx.DiGraph, tech_id: str) -> list[tuple[str, str]]:
    """Return the technologies related to this one, with the reason for each link."""
    return [(v.split(":", 1)[1], d["reason"]) for _, v, d in g.out_edges(f"tech:{tech_id}", data=True)
            if d["kind"] == "related"]


def topological_order(g: nx.DiGraph, concept_ids: set[str]) -> list[str]:
    """Prerequisites first; ties broken by technology, difficulty and id for a stable order."""
    sg = prereq_subgraph(g).subgraph(f"concept:{c}" for c in concept_ids)

    def key(n: str) -> tuple:
        d = g.nodes[n]
        return (d["difficulty"], d["tech"], n)

    return [n.split(":", 1)[1] for n in nx.lexicographical_topological_sort(sg, key=key)]


def to_json(g: nx.DiGraph) -> dict:
    """Serialise the graph as nodes and edges for the API."""
    return {
        "nodes": [{"id": n, **d} for n, d in g.nodes(data=True)],
        "edges": [{"source": u, "target": v, **d} for u, v, d in g.edges(data=True)],
    }
