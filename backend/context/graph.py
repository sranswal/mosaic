"""Neo4j read-side for the UI: per-candidate subgraph and a graph-derived JD match.

Cognee writes the graph (seed.py cognify); this module only reads it. Everything degrades to
{"available": False} if Neo4j or the dataset is missing, so the direct engine never depends on it.
"""

import asyncio
import os
import re
from functools import lru_cache

import config
from context.evidence import _mentions

DOC_LABELS = [  # heading prefix written by context/render.py → short label
    ("# Resume", "resume"), ("# Application history", "applications"), ("# Interview feedback", "feedback"),
    ("# Projects", "projects"), ("# GitHub", "github"), ("# External", "external"),
]
STRUCTURAL = {"is_part_of", "made_from", "belongs_to_set"}


def _doc_label(text: str) -> str:
    for prefix, label in DOC_LABELS:
        if text.startswith(prefix):
            return label
    return "doc"


@lru_cache(maxsize=1)
def _driver():
    from neo4j import GraphDatabase
    if not os.environ.get("GRAPH_DATABASE_URL"):
        raise RuntimeError("GRAPH_DATABASE_URL not set")
    return GraphDatabase.driver(os.environ["GRAPH_DATABASE_URL"],
                                auth=(os.environ["GRAPH_DATABASE_USERNAME"], os.environ["GRAPH_DATABASE_PASSWORD"]))


_dataset_ids: dict[str, str] = {}
DATASETS_FILE = config.DATA_DIR / "graph_datasets.json"   # written by seed.py cognify; lets prod read Neo4j without cognee


async def dataset_id(cid: str) -> str | None:
    if not _dataset_ids and DATASETS_FILE.exists():
        import json
        _dataset_ids.update(json.loads(DATASETS_FILE.read_text()))
    if not _dataset_ids:
        try:
            from cognee.modules.data.methods import get_datasets
            from cognee.modules.users.methods import get_default_user
            user = await get_default_user()
            for d in await get_datasets(user.id):
                _dataset_ids[d.name] = str(d.id)
        except Exception as e:  # noqa: BLE001
            print(f"[graph] dataset lookup failed: {type(e).__name__}: {e}")
            return None
    return _dataset_ids.get(f"cand_{cid}")


def _subgraph_sync(ds: str) -> dict:
    with _driver().session(database=os.environ.get("GRAPH_DATABASE_NAME", "neo4j")) as s:
        chunks = s.run("MATCH (c:DocumentChunk) WHERE $ds IN c.source_dataset_ids RETURN c.id AS id, c.text AS text", ds=ds).data()
        ents = s.run("MATCH (e:Entity) WHERE $ds IN e.source_dataset_ids "
                     "OPTIONAL MATCH (e)-[:is_a]->(t:EntityType) "
                     "RETURN e.id AS id, e.name AS name, e.description AS description, collect(t.name) AS types", ds=ds).data()
        contains = s.run("MATCH (c:DocumentChunk)-[:contains]->(e:Entity) WHERE $ds IN c.source_dataset_ids "
                         "RETURN c.id AS src, e.id AS dst", ds=ds).data()
        rels = s.run("MATCH (a:Entity)-[r]->(b:Entity) WHERE $ds IN a.source_dataset_ids "
                     "RETURN a.id AS src, type(r) AS type, b.id AS dst", ds=ds).data()
    nodes = [{"id": c["id"], "kind": "doc", "label": _doc_label(c["text"] or ""), "text": (c["text"] or "")[:400]} for c in chunks]
    nodes += [{"id": e["id"], "kind": "entity", "label": e["name"], "types": [t for t in e["types"] if t],
               "description": (e["description"] or "")[:200]} for e in ents]
    edges = [{"source": r["src"], "target": r["dst"], "type": "contains"} for r in contains]
    edges += [{"source": r["src"], "target": r["dst"], "type": r["type"]} for r in rels if r["type"] not in STRUCTURAL]
    return {"available": True, "nodes": nodes, "edges": edges}


async def subgraph(cid: str) -> dict:
    ds = await dataset_id(cid)
    if not ds:
        return {"available": False, "reason": "Candidate not in the knowledge graph (run `python seed.py cognify`)", "nodes": [], "edges": []}
    try:
        return await asyncio.to_thread(_subgraph_sync, ds)
    except Exception as e:  # noqa: BLE001
        return {"available": False, "reason": f"Neo4j unreachable: {type(e).__name__}", "nodes": [], "edges": []}


def graph_match(g: dict, reqs: list[dict]) -> list[dict]:
    """Which graph entities match each JD requirement, and which source documents contain them."""
    if not g.get("available"):
        return []
    by_id = {n["id"]: n for n in g["nodes"]}
    ents = [n for n in g["nodes"] if n["kind"] == "entity"]
    doc_of_entity: dict[str, set[str]] = {}
    for e in g["edges"]:
        if e["type"] == "contains" and e["source"] in by_id and by_id[e["source"]]["kind"] == "doc":
            doc_of_entity.setdefault(e["target"], set()).add(by_id[e["source"]]["label"])
    out = []
    for r in reqs:
        skill = r["skill"]
        hits = [n for n in ents if _mentions(skill, n["label"]) or _mentions(n["label"], skill)]
        docs = sorted({d for n in hits for d in doc_of_entity.get(n["id"], set())})
        out.append({"requirement": r["requirement"], "skill": skill,
                    "entities": [n["label"] for n in hits][:6], "entity_ids": [n["id"] for n in hits],
                    "documents": docs, "in_graph": bool(hits)})
    return out


_subgraph_cache: dict[str, dict] = {}


async def subgraph_cached(cid: str) -> dict:
    if cid not in _subgraph_cache or not _subgraph_cache[cid].get("available"):
        _subgraph_cache[cid] = await subgraph(cid)
    return _subgraph_cache[cid]


async def match_graph(reqs: list[dict], candidates: list) -> dict:
    """One graph across all candidates: JD requirement nodes ↔ matched entities ↔ candidates.

    Edges are ordered so the UI can reveal them one at a time ("live" matching): requirement by requirement,
    candidate by candidate.
    """
    nodes = [{"id": f"jd:{r['skill']}", "kind": "jd", "label": r["skill"], "requirement": r["requirement"]} for r in reqs]
    edges: list[dict] = []
    stats: dict[str, dict] = {}
    for c in candidates:
        g = await subgraph_cached(c.id)
        nodes.append({"id": f"cand:{c.id}", "kind": "candidate", "label": c.name, "candidate_id": c.id,
                      "in_graph": bool(g.get("available"))})
        stats[c.id] = {"matched_requirements": 0, "entities": 0}
        if not g.get("available"):
            continue
        seen_entities: set[str] = set()
        for m in graph_match(g, reqs):
            if not m["in_graph"]:
                continue
            stats[c.id]["matched_requirements"] += 1
            for eid, label in zip(m["entity_ids"], m["entities"]):
                nid = f"ent:{c.id}:{eid}"
                if nid not in seen_entities:
                    seen_entities.add(nid)
                    nodes.append({"id": nid, "kind": "entity", "label": label, "candidate_id": c.id,
                                  "documents": m["documents"]})
                    edges.append({"source": nid, "target": f"cand:{c.id}", "type": "belongs", "order": len(edges)})
                    stats[c.id]["entities"] += 1
                edges.append({"source": f"jd:{m['skill']}", "target": nid, "type": "matches", "skill": m["skill"],
                              "candidate_id": c.id, "documents": m["documents"], "order": len(edges)})
    # reveal order: requirement-major so the audience watches each JD keyword sweep across candidates
    skill_index = {r["skill"]: i for i, r in enumerate(reqs)}
    edges.sort(key=lambda e: (skill_index.get(e.get("skill", ""), 999) if e["type"] == "matches" else -1, e["order"]))
    for i, e in enumerate(edges):
        e["order"] = i
    return {"available": any(n.get("in_graph") for n in nodes if n["kind"] == "candidate"),
            "nodes": nodes, "edges": edges, "stats": stats}
