"""Agent tools (§7.1). Each returns a JSON-serialisable dict."""

import json

import store
from agent.apps import jd_match
from config import CONTEXT_ENGINE
from context.builder import build_context
from context.evidence import _mentions
from context.render import context_for_prompt

TOOL_SPECS = [
    {"type": "function", "function": {
        "name": "resolve_candidate",
        "description": "Existence check. Look up a candidate by name in the platform database. ALWAYS call this "
                       "before saying anything about a named person. Returns status exact/fuzzy/multiple/not_found.",
        "parameters": {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]}}},
    {"type": "function", "function": {
        "name": "get_context",
        "description": "Full synthesized context for a candidate: identity, professional background, company "
                       "history, external signals, evidence per claim, gaps.",
        "parameters": {"type": "object", "properties": {"candidate_id": {"type": "string"}},
                       "required": ["candidate_id"]}}},
    {"type": "function", "function": {
        "name": "get_company_history",
        "description": "Prior applications to our company with stages, outcomes and interview feedback.",
        "parameters": {"type": "object", "properties": {"candidate_id": {"type": "string"}},
                       "required": ["candidate_id"]}}},
    {"type": "function", "function": {
        "name": "get_evidence_for_claim",
        "description": "Evidence cards (source → observation → confidence) for one skill claim.",
        "parameters": {"type": "object", "properties": {"candidate_id": {"type": "string"},
                                                        "skill": {"type": "string"}},
                       "required": ["candidate_id", "skill"]}}},
    {"type": "function", "function": {
        "name": "match_to_jd",
        "description": "Score a candidate against a job description, requirement by requirement.",
        "parameters": {"type": "object", "properties": {"candidate_id": {"type": "string"},
                                                        "jd_text": {"type": "string"}},
                       "required": ["candidate_id", "jd_text"]}}},
]

if CONTEXT_ENGINE == "cognee":
    TOOL_SPECS.append({"type": "function", "function": {
        "name": "graph_search",
        "description": "Ask the candidate's knowledge graph a free-form question (Cognee GRAPH_COMPLETION).",
        "parameters": {"type": "object", "properties": {"candidate_id": {"type": "string"},
                                                        "question": {"type": "string"}},
                       "required": ["candidate_id", "question"]}}})


async def run_tool(name: str, args: dict) -> dict:
    if name == "resolve_candidate":
        return store.resolve(args.get("name", ""))

    cid = args.get("candidate_id", "")
    c = store.get(cid)
    if c is None:
        # the model sometimes passes a name instead of an id — be forgiving
        r = store.resolve(cid)
        if r["status"] in ("exact", "fuzzy") and r["matches"]:
            c = store.get(r["matches"][0]["id"])
        if c is None:
            return {"error": f"No candidate with id '{cid}'. Call resolve_candidate first."}

    if name == "get_context":
        ctx = await build_context(c)
        return {"summary": context_for_prompt(ctx, 4500)}
    if name == "get_company_history":
        ctx = await build_context(c)
        return ctx.company_history
    if name == "get_evidence_for_claim":
        ctx = await build_context(c)
        skill = args.get("skill", "")
        cards = [k for k in ctx.claims if _mentions(skill, k.skill) or _mentions(k.skill, skill)]
        if not cards:
            return {"skill": skill, "result": "No such claim on the resume", "on_resume": False}
        return {"cards": [k.model_dump() for k in cards]}
    if name == "match_to_jd":
        ctx = await build_context(c)
        m = await jd_match(ctx, args.get("jd_text", ""))
        return {"coverage": m["coverage"], "narrative": m["narrative"],
                "requirements": [{k: r[k] for k in ("requirement", "label", "independent_source_count", "sources")}
                                 for r in m["requirements"]]}
    if name == "graph_search":
        from context.cognee_engine import search
        return {"answers": await search(c.id, args.get("question", ""))}
    return {"error": f"unknown tool {name}"}


def dumps(obj) -> str:
    return json.dumps(obj, default=str)[:6000]
