# Mosaic — demo runbook (90 seconds)

Pre-flight: backend on :8000 · frontend on :5173 · `curl localhost:8000/health` shows `"llm": "gemini"` and 6 candidates.
Warm the caches before going on stage (instant on replay): open `/?job=JOB-1041`, open Prashant,
click every tab, click both buttons on Brief & questions, and fire one chat chip.

| # | Do | Say |
|---|---|---|
| 1 | Tab **Select a Job ID** → type `java` → click **JOB-1041** | "Recruiter picks an open role; the JD is already in the system. Requirements are extracted once; every candidate on the platform is scored deterministically against verifiable evidence — no LLM touches the numbers." |
| 1b | (optional) **Change** → **Upload or paste** → paste any Java JD → Find candidates | "Or bring your own JD — and it tells you a similar opening already exists: JOB-1041, 55% overlap. One click switches to it." |
| 2a | Click **Live match graph** | "Watch it match: each JD keyword sweeps across every candidate's knowledge graph in Neo4j. A link appears wherever Cognee extracted a matching entity. The number on each candidate is how many requirements the graph found." Let it play ~6s, then **⏭ All**. |
| 2 | Back to **Cards** | "Each card: how long since they last applied, how many times, which sources we verified them across, and which requirements are evidenced vs thin." |
| 3 | Search **Ananya Krishnan** in the box | "Not in our user base. We never invent a profile." Then search **Vaishali** — "two people; we disambiguate." |
| 4 | Open **Prashant Devshali** | "Left: the actual resume. Right: what we know. The chat bubble bottom-right knows which candidate you're on." |
| 5 | Overview → History with us | "Three applications since 2024, two rejections. System design flagged twice — recurring themes across years." |
| 6 | **Evidence** tab → click **Java**, then **Docker** | "Java: strong, 4 independent sources. Docker: resume lists it, no public evidence, and a 2024 interviewer said 'surface-level'. Stated plainly. No accusation, no trust score." |
| 7 | **JD match** tab | "Requirement by requirement. PostgreSQL isn't on his resume but the platform project uses it — 'not on resume' and 'no evidence' are separate facts." |
| 8 | **Knowledge graph** tab | "Cognee extracted 35 entities from 6 source documents into Neo4j. White rings = JD requirements found in the graph. Below: which document each came from, and the graph-completion answer." |
| 9 | Bottom-right chat bubble → chip *How does this candidate align with the JD?* | "Same evidence, conversational. Sources named, gaps reported as gaps." |
| 10 | **Brief & questions** → both buttons | "Executive brief with a source trail; interview questions aimed at exactly the low-evidence areas. Gaps → action." |

Arc: *we don't hallucinate people → we synthesize → we attribute → we're honest about gaps → we turn gaps into action.*

## Other candidates to have open in tabs
- **Damia Kalra** — thin evidence: no GitHub, LinkedIn confirmed, first application. Every claim reads "no public evidence found" — proves we don't manufacture confidence.
- **Vaishali** (7 yrs) — repeat applicant, system design flagged twice, no external handles at all.
- **Sangeeta Pandey** — BA / enterprise-architecture consultant applying to Backend Engineer II. Run the JD match: honest mismatch.

## Judge Q&A
- **How is confidence calculated?** Deterministic: `Σ source_weight × recency_multiplier`, bucketed. Table in `backend/context/evidence.py`. Not LLM-assigned.
- **What if the GitHub / LinkedIn account belongs to someone else?** We only use handles/URLs on the resume, and require the fetched profile's slug to equal it. Tavily actually returned a different "Sangeeta Pandey" (a food-science professor) — the layer rejected it and reports "identity not confirmed".
- **Does this generalise?** Adapters are the only source-specific code (`backend/fetchers/`). Evidence model, context object, agent and UI are source-agnostic.
- **Is the data live?** GitHub and LinkedIn are fetched live and cached to disk; the demo runs from cache if wifi dies.
- **Why no trust score?** A single number is indefensible and dangerous. We give the hiring team an evidence layer, not a verdict.
- **Cognee?** `CONTEXT_ENGINE=cognee` ingests 6 separate docs per candidate into a per-candidate dataset and answers chat via graph completion; `direct` is the deterministic fallback with the same output shape.

## If something breaks
- LLM slow/down → evidence cards, JD bars, company history and search all work with no LLM at all. Only chat/brief/questions need it.
- Wifi down → everything is in `cache/`; nothing is fetched at request time once warmed.
- Reset: `curl -X POST localhost:8000/seed/rebuild`
