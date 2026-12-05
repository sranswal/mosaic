"""Downstream apps (§6 of schedule): JD match, executive brief, interview questions.

Numbers are deterministic (evidence model). The LLM only writes prose.
"""

import hashlib
import re
from typing import Awaitable, Callable

from agent.llm import complete, complete_json
import store
from context.evidence import ALIASES, _mentions, bucket, score_claim
from context.render import context_for_prompt
from fetchers.signals import fetch_all
from models import Claim, ContextObject

_memo: dict[str, dict] = {}


async def memoized(key: str, fn: Callable[[], Awaitable[dict]]) -> dict:
    """LLM calls on local Ollama take ~20s; rehearsed demo paths must hit this."""
    if key not in _memo:
        _memo[key] = await fn()
    return _memo[key]


def _key(*parts: str | None) -> str:
    return hashlib.sha1("|".join(p or "" for p in parts).encode()).hexdigest()


KNOWN_SKILLS = sorted({*ALIASES.keys(), "java", "rust", "kotlin", "swift", "graphql", "redis", "kafka",
                       "terraform", "linux", "git", "html", "css", "vue", "angular", "flutter", "spark",
                       "pandas", "numpy", "tableau", "excel", "figma", "django", "flask", "spring"})


async def parse_jd(jd_text: str) -> list[dict]:
    """JD → [{requirement, skill, must_have}]. LLM first, regex fallback."""
    try:
        data = await complete_json(
            "Extract the technical requirements from a job description. Return JSON: "
            '{"requirements": [{"requirement": "<short phrase from the JD>", "skill": "<single canonical skill '
            'name, e.g. Python, AWS, System Design>", "must_have": true|false}]}. 5 to 10 items. '
            "Only skills/competencies, not soft traits.",
            jd_text[:5000])
        reqs = data.get("requirements") if isinstance(data, dict) else data
        reqs = [r for r in reqs or [] if isinstance(r, dict) and r.get("skill")]
        # one entry per requirement line; the model likes to split "AWS (EC2, S3)" into four
        seen, deduped = set(), []
        for r in reqs:
            k = (r.get("requirement") or r["skill"]).strip().lower()
            if k not in seen:
                seen.add(k)
                deduped.append(r)
        if len(deduped) >= 3:
            return deduped[:10]
    except Exception:  # noqa: BLE001
        pass
    found = [s for s in KNOWN_SKILLS if _mentions(s, jd_text)]
    return [{"requirement": s.title(), "skill": s.title(), "must_have": True} for s in found[:10]]


def score_requirements(ctx: ContextObject, reqs: list[dict]) -> list[dict]:
    """Each requirement takes the best evidence card whose skill matches it. Deterministic.

    A requirement the resume never claims is still scored against GitHub / projects / feedback via a synthetic
    claim, so "not on resume" and "no evidence" stay separate facts.
    """
    out = []
    c = store.get(ctx.candidate_id)
    signals = fetch_all(c) if c else {}
    for r in reqs:
        skill = r["skill"]
        matches = [k for k in ctx.claims if _mentions(skill, k.skill) or _mentions(k.skill, skill)]
        on_resume = bool(matches) or (c is not None and _mentions(skill, c.resume.raw_text))
        if matches:
            best = max(matches, key=lambda k: k.raw_score)
            claim_id = best.claim_id
        elif c is not None:
            best = score_claim(Claim(id="jd", skill=skill, assertion=f"JD requirement: {r['requirement']}"), c, signals)
            claim_id = None
        else:
            best = None
            claim_id = None
        raw = best.raw_score if best else 0.0
        label, bar = bucket(raw)
        if not on_resume:
            label = f"Not on resume · {label.lower()}"
        elif not matches:
            label = f"Mentioned on resume · {label.lower()}"
        out.append({**r, "matched_claim": best.skill if matches else None, "raw_score": raw, "label": label,
                    "bar": bar, "independent_source_count": best.independent_source_count if best else 0,
                    "sources": best.sources if best else [], "on_resume": on_resume, "claim_id": claim_id,
                    "card": best.model_dump() if best and not matches and best.signals else None})
    out.sort(key=lambda x: (-x["raw_score"], not x["on_resume"]))
    return out


async def jd_match(ctx: ContextObject, jd_text: str) -> dict:
    return await memoized(_key("jd", ctx.candidate_id, jd_text), lambda: _jd_match(ctx, jd_text))


async def _jd_match(ctx: ContextObject, jd_text: str) -> dict:
    reqs = await parse_jd(jd_text)
    scored = score_requirements(ctx, reqs)
    strong = [s["skill"] for s in scored if s["raw_score"] >= 6]
    weak = [s["skill"] for s in scored if s["raw_score"] < 3]
    n = len(scored) or 1
    coverage = round(sum(1 for s in scored if s["raw_score"] >= 3) / n, 2)
    try:
        narrative = await complete(
            "You write a two-sentence, neutral alignment note for a hiring team. Never accuse the candidate of "
            "anything; absence of evidence is 'no public evidence found', not dishonesty. Do not invent numbers.",
            f"{context_for_prompt(ctx, 3000)}\n\nJD REQUIREMENTS AND EVIDENCE:\n"
            + "\n".join(f"- {s['requirement']} → {s['label']} ({s['independent_source_count']} sources)" for s in scored)
            + "\n\nWrite the two-sentence alignment note.")
    except Exception as e:  # noqa: BLE001
        narrative = f"(LLM unavailable: {type(e).__name__}) {len(strong)} requirement(s) well evidenced, {len(weak)} thin."
    return {"candidate_id": ctx.candidate_id, "requirements": scored, "coverage": coverage,
            "well_evidenced": strong, "thin": weak, "narrative": narrative}


async def brief(ctx: ContextObject, jd_text: str | None = None) -> dict:
    return await memoized(_key("brief", ctx.candidate_id, jd_text), lambda: _brief(ctx, jd_text))


async def _brief(ctx: ContextObject, jd_text: str | None = None) -> dict:
    jd_part = ""
    if jd_text:
        m = await jd_match(ctx, jd_text)
        jd_part = "\n\nJD ALIGNMENT:\n" + "\n".join(
            f"- {s['requirement']}: {s['label']}" for s in m["requirements"])
    system = (
        "You write executive candidate briefs for a hiring team in Markdown. Rules: (1) Every factual statement "
        "names its source in brackets, e.g. [resume], [github], [interview feedback 2024], [platform project]. "
        "(2) Use the evidence labels exactly as given; never invent scores or percentages. (3) Absence of "
        "evidence is stated as 'no public evidence found' — never as lying or exaggeration. (4) No hire/no-hire "
        "verdict. Structure: **Snapshot** (2 lines), **History with us**, **What the evidence supports**, "
        "**What the evidence does not cover**, **Suggested focus for interview**. Under 250 words.")
    try:
        md = await complete(system, context_for_prompt(ctx) + jd_part + "\n\nWrite the brief.")
    except Exception as e:  # noqa: BLE001
        md = f"_LLM unavailable ({type(e).__name__})._\n\n" + context_for_prompt(ctx)
    trail = sorted({s.source for k in ctx.claims for s in k.signals} | {"resume"})
    return {"candidate_id": ctx.candidate_id, "markdown": md,
            "source_trail": trail, "sources_verified": ctx.identity["sources_verified"]}


async def interview_questions(ctx: ContextObject, jd_text: str | None = None) -> dict:
    return await memoized(_key("iq", ctx.candidate_id, jd_text), lambda: _interview_questions(ctx, jd_text))


async def _interview_questions(ctx: ContextObject, jd_text: str | None = None) -> dict:
    """Gap-driven: target low-evidence claims and recurring negative feedback themes."""
    targets = [k for k in ctx.claims if k.raw_score < 3][:5]
    themes = ctx.company_history["recurring_themes"]
    neg = [s.observation for k in ctx.claims for s in k.signals if s.kind == "interview_feedback_negative"]
    jd_targets: list[str] = []
    if jd_text:
        m = await jd_match(ctx, jd_text)
        jd_targets = [f"{s['requirement']} ({s['label']})" for s in m["requirements"] if s["raw_score"] < 3][:5]
    focus = ("LOW-EVIDENCE CLAIMS: " + "; ".join(f"{k.skill} — {k.assertion} ({k.label})" for k in targets)
             + ("\nRECURRING THEMES: " + "; ".join(themes) if themes else "")
             + ("\nPRIOR NEGATIVE FEEDBACK: " + "; ".join(neg) if neg else "")
             + ("\nJD REQUIREMENTS WITH THIN EVIDENCE: " + "; ".join(jd_targets) if jd_targets else ""))
    try:
        data = await complete_json(
            "You design technical interview questions that validate specific resume claims where public evidence "
            "is thin. Return JSON {\"questions\": [{\"question\": str, \"targets\": \"<skill or theme>\", "
            "\"why\": \"<one line: which gap this closes>\", \"listen_for\": \"<what a strong answer contains>\"}]}. "
            "6 questions. Probing but respectful; never imply the candidate lied.",
            context_for_prompt(ctx, 3000) + "\n\n" + focus)
        qs = data.get("questions") if isinstance(data, dict) else data
        qs = [q for q in qs or [] if isinstance(q, dict) and q.get("question")]
    except Exception as e:  # noqa: BLE001
        qs = [{"question": f"Walk me through your most substantial work with {k.skill}.", "targets": k.skill,
               "why": f"{k.label} — LLM unavailable ({type(e).__name__})", "listen_for": "Specifics and trade-offs"}
              for k in targets]
    return {"candidate_id": ctx.candidate_id, "questions": qs,
            "targets": [{"skill": k.skill, "label": k.label, "raw_score": k.raw_score} for k in targets],
            "recurring_themes": themes}


# ---------- recruiter flow: rank every candidate against one JD ----------

async def rank_candidates(jd_text: str) -> dict:
    """JD → requirements once (LLM, memoized), then deterministic scoring per candidate. No per-candidate LLM."""
    from context.builder import build_context
    reqs = await memoized(_key("reqs", jd_text), lambda: _parse_wrapped(jd_text))
    reqs = reqs["requirements"]
    cards = []
    for c in store.all_candidates():
        ctx = await build_context(c)
        scored = score_requirements(ctx, reqs)
        n = len(scored) or 1
        coverage = round(sum(1 for s in scored if s["raw_score"] >= 3) / n, 2)
        strength = round(sum(min(s["raw_score"], 10) for s in scored) / (10 * n), 2)  # 0..1, external evidence only
        on_resume = sum(1 for s in scored if s["on_resume"])
        resume_fit = round(on_resume / n, 2)
        # rank on both: the resume is a source (base layer); external evidence stacks on top. Otherwise a candidate
        # with no public footprint sinks even when the resume matches every requirement.
        match_score = round(0.5 * resume_fit + 0.5 * strength, 3)
        apps = sorted(c.platform.applications, key=lambda a: a.year)
        last = apps[-1] if apps else None
        cards.append({
            "id": c.id, "name": c.name, "email": c.email, "current_title": c.current_title, "location": c.location,
            "years_experience": c.resume.years_experience,
            "application_count": len(apps), "first_applied": apps[0].year if apps else None,
            "last_applied": {"year": last.year, "role": last.role, "stage": last.stage_reached, "outcome": last.outcome} if last else None,
            "sources_verified": ctx.identity["sources_verified"],
            "match": {"coverage": coverage, "strength": strength, "resume_fit": resume_fit, "on_resume": on_resume,
                      "total": n, "score": match_score,
                      "well_evidenced": [s["skill"] for s in scored if s["raw_score"] >= 6],
                      "some": [s["skill"] for s in scored if 3 <= s["raw_score"] < 6],
                      "thin": [s["skill"] for s in scored if s["raw_score"] < 3],
                      "requirements": [{k: s[k] for k in ("requirement", "skill", "label", "bar", "raw_score", "independent_source_count", "sources", "on_resume")} for s in scored]},
        })
    cards.sort(key=lambda k: (-k["match"]["score"], -k["match"]["strength"], -k["application_count"]))
    for i, k in enumerate(cards, 1):
        k["rank"] = i
    return {"requirements": reqs, "candidates": cards}


async def _parse_wrapped(jd_text: str) -> dict:
    return {"requirements": await parse_jd(jd_text)}


async def graph_evidence(ctx: ContextObject, jd_text: str) -> dict:
    """Graph-side JD match: entity hits per requirement from Neo4j + one Cognee graph-completion narrative."""
    return await memoized(_key("graph", ctx.candidate_id, jd_text), lambda: _graph_evidence(ctx, jd_text))


async def _graph_evidence(ctx: ContextObject, jd_text: str) -> dict:
    from context.graph import graph_match, subgraph
    reqs = (await memoized(_key("reqs", jd_text), lambda: _parse_wrapped(jd_text)))["requirements"]
    g = await subgraph(ctx.candidate_id)
    matches = graph_match(g, reqs)
    narrative, engine = None, None
    if g.get("available"):
        # Preferred: Cognee GRAPH_COMPLETION (needs a local Cognee install + its stores).
        # Fallback (production): Gemini/Groq narrates the exact Neo4j facts shown on screen — grounded, no Cognee.
        try:
            from context.cognee_engine import search
            name = ctx.identity["name"]
            skills = ", ".join(r["skill"] for r in reqs[:8])
            ans = await search(ctx.candidate_id,
                               f"For each of these job requirements — {skills} — what does the knowledge graph about {name} "
                               f"show as evidence, and from which source document (resume, applications, feedback, projects, "
                               f"GitHub, external)? Be brief; say 'no evidence in graph' where nothing is found. Never imply dishonesty.")
            narrative, engine = (ans[0] if ans else None), "cognee"
        except Exception:  # noqa: BLE001 — ModuleNotFoundError on Render, or Cognee stores missing
            narrative, engine = await _narrate_graph(ctx, g, matches), "llm-over-neo4j"
    return {"candidate_id": ctx.candidate_id, "available": g.get("available", False), "reason": g.get("reason"),
            "matches": matches, "narrative": narrative, "narrative_engine": engine,
            "in_graph": sum(1 for m in matches if m["in_graph"]), "total": len(matches)}


async def _narrate_graph(ctx: ContextObject, g: dict, matches: list[dict]) -> str | None:
    """Graph completion without Cognee: the LLM only sees the Neo4j subgraph facts (entities + source docs)."""
    by_id = {n["id"]: n for n in g["nodes"]}
    ents = [n for n in g["nodes"] if n["kind"] == "entity"]
    facts = [f"- entity '{n['label']}' ({', '.join(n.get('types') or []) or 'untyped'})"
             + (f": {n['description']}" if n.get("description") else "") for n in ents[:60]]
    per_req = "\n".join(f"- {m['skill']}: " + (f"matched {', '.join(m['entities'])} in {', '.join(m['documents'])}"
                                                 if m["in_graph"] else "no matching entity in graph") for m in matches)
    try:
        return await complete(
            "You summarise what a knowledge graph shows about a candidate for a hiring team. Use ONLY the graph facts "
            "given. For each requirement write one short line: what the graph shows and which source document it came "
            "from (resume, applications, feedback, projects, github, external). Where the graph has nothing, say "
            "'no evidence in graph'. Never imply dishonesty; never invent scores. Markdown bullet list, under 180 words.",
            f"CANDIDATE: {ctx.identity['name']}\n\nJD REQUIREMENTS → GRAPH MATCHES:\n{per_req}\n\n"
            f"GRAPH ENTITIES ({len(ents)} total, from {len([n for n in g['nodes'] if n['kind']=='doc'])} source docs):\n"
            + "\n".join(facts))
    except Exception as e:  # noqa: BLE001
        return f"(graph narrative unavailable: {type(e).__name__})"


async def jd_match_graph(jd_text: str) -> dict:
    """Recruiter 'live graph': JD requirements → matched Neo4j entities → candidates, across the whole pool."""
    return await memoized(_key("matchgraph", jd_text), lambda: _jd_match_graph(jd_text))


async def _jd_match_graph(jd_text: str) -> dict:
    from context.graph import match_graph
    reqs = (await memoized(_key("reqs", jd_text), lambda: _parse_wrapped(jd_text)))["requirements"]
    g = await match_graph(reqs, store.all_candidates())
    g["requirements"] = reqs
    return g


# ---------- jobs: stored JDs + similarity ----------

async def requirements_for(jd_text: str) -> list[dict]:
    return (await memoized(_key("reqs", jd_text), lambda: _parse_wrapped(jd_text)))["requirements"]


async def similar_jobs(jd_text: str) -> dict:
    import asyncio
    import jobs
    js = jobs.all_jobs()
    mine, *theirs = await asyncio.gather(requirements_for(jd_text), *[requirements_for(j["jd_text"]) for j in js])
    by_id = {j["job_id"]: r for j, r in zip(js, theirs)}
    return {"similar": jobs.similar(jd_text, mine, by_id)}
