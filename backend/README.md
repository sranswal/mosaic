# Mosaic backend — how it works

FastAPI service that turns resumes + platform history + public signals into an evidence-attributed
**candidate context**, ranks candidates against a JD, and exposes a source-citing chat agent.
Everything numeric is deterministic; the LLM only writes prose.

```
backend/
├── main.py                 FastAPI app, CORS, loads the candidate store on startup
├── config.py               .env loading, paths, feature flags (CONTEXT_ENGINE, OLLAMA_ENABLED, keys)
├── models.py               Pydantic shapes: seed record, context object, evidence cards, request bodies
├── store.py                In-memory candidate store + name resolution (existence check)
├── jobs.py                 Job openings with stored JDs: search + similarity
├── api/routes.py           All HTTP endpoints
├── context/
│   ├── evidence.py         Deterministic evidence model (weights × recency → label)
│   ├── direct.py           build_context_direct(): assembles the context object without a graph
│   ├── cognee_engine.py    Cognee ingest (seed time) + graph search (optional at request time)
│   ├── graph.py            Neo4j read side: per-candidate subgraph, JD→graph match
│   ├── builder.py          Dispatch on CONTEXT_ENGINE + per-candidate cache
│   └── render.py           Markdown renderers (ingestion docs, compact prompt context)
├── fetchers/
│   ├── cache.py            Disk cache: cache/{source}/{handle}.json, fail-soft
│   ├── github.py           GitHub REST: repos, language mix, recency
│   ├── tavily_linkedin.py  LinkedIn via Tavily, strict identity check
│   ├── leetcode.py         LeetCode GraphQL (unofficial)
│   └── signals.py          fetch_all(candidate) → {github, leetcode, linkedin}
├── agent/
│   ├── llm.py              Provider chain Gemini → Groq → Ollama (OpenAI-compatible + Ollama native)
│   ├── tools.py            Agent tools (resolve, context, history, evidence, JD match, graph search)
│   ├── agent.py            Tool-calling loop + the two hard rules
│   └── apps.py             JD match, brief, interview questions, ranking, similar jobs, graph evidence
├── seed.py                 Resume parsing → seed JSON; signal cache warm-up; Cognee ingest
├── platform_overlay.py     Fabricated ATS history + data clean-ups (idempotent)
└── cognify_one.py          Ingest a single candidate into Cognee (debugging)
```

Data lives outside the package:

```
data/resumes/*.pdf           original resumes (served to the UI)
data/candidates/{id}.json    seed records (resume extraction + platform block + claims)
data/jobs/JOB-*.json         job openings with jd_text
data/graph_datasets.json     Cognee dataset name → id (lets prod read Neo4j without Cognee)
cache/{github|linkedin|leetcode}/*.json   fetched signals; the demo runs offline from here
```

---

## 1. Request lifecycle

```
GET /candidates/{id}/context
  └─ builder.build_context(c)            (cached per candidate id)
       ├─ CONTEXT_ENGINE=direct  → direct.build_context_direct(c)
       │     ├─ fetchers.signals.fetch_all(c)   reads cache/ (fetches only if missing)
       │     ├─ evidence.score_all(c, signals)  one EvidenceCard per resume claim
       │     └─ assembles identity / professional_context / company_history / external_signals / gaps
       └─ CONTEXT_ENGINE=cognee  → same as above + graph-completion summary from Cognee
```

The **context object** (`models.ContextObject`) is the single shape every downstream feature consumes:
JD match, brief, interview questions, ranking, agent prompt, and the UI.

## 2. Candidate store & existence check (`store.py`)

- Loads every `data/candidates/*.json` into memory at startup (`POST /seed/rebuild` reloads).
- `resolve(name)` is the **existence check** the agent must call before describing anyone:
  - normalises the query, matches against `name` and `aliases`
  - `exact` (one exact hit, no others) · `fuzzy` (SequenceMatcher ≥ 0.8 or token containment) ·
    `multiple` (several hits, e.g. "Vaishali" → Vaishali, Vaishali Verma) · `not_found`
  - never fetches anything external for a name that isn't in the store.

## 3. Evidence model (`context/evidence.py`) — the heart of the product

For each resume claim (a skill), scan every **non-resume** source for a mention and sum
`weight × recency_multiplier`:

| Signal kind | Weight | Where it comes from |
|---|---|---|
| `github_repo_language` | 3 | a repo whose primary language matches |
| `github_repo_mention` | 2 | repo name / description / topics mention |
| `github_recent_commit` | 2 | matching repo pushed in the last 6 months |
| `platform_project` | 3 | submitted project stack/description |
| `interview_feedback_positive` | 3 | feedback clause mentions the skill positively |
| `interview_feedback_negative` | 0 | shown for transparency, contributes nothing |
| `leetcode_activity` | 1 | solved problems in that language |
| `linkedin_headline` | 1 | headline / about mentions |

Recency: `<6 mo ×1.0 · 6–18 ×0.7 · 18–36 ×0.4 · >36 ×0.2` (undated → 0.7).
Buckets: `0 No public evidence · <3 Limited · 3–5 Some · 6–9 Good · 10+ Strong`, plus
`independent_source_count`. Matching is whole-word with an alias table (`Go`↔`golang`, `AWS`↔`EC2/S3/Lambda`,
`Message Queue`↔`Kafka/RabbitMQ`, `RAG`↔`retrieval-augmented/vector store`, …) so JD vocabulary and
resume vocabulary meet. `Java` does **not** match `javascript`.

No LLM is involved anywhere in this file — the same inputs always give the same numbers.

## 4. Signals (`fetchers/`)

- Every fetcher returns `{"available": False, "reason": ...}` instead of raising, and only successful
  results are written to `cache/`. First request warms the cache; the demo then works with wifi off.
- **GitHub**: `/users/{u}`, `/users/{u}/repos` (own repos only), per-repo languages for the 25 most
  recently pushed; needs `GITHUB_TOKEN` to avoid the 60 req/h anonymous limit.
- **LinkedIn**: only if the resume carries a LinkedIn URL. Tavily searches it; the returned profile's
  `/in/<slug>` must equal the resume's slug exactly, otherwise `identity not confirmed`. This is the
  "what if it's a different person with the same name" rule — it rejected two wrong-person hits in our data.
- **LeetCode**: unofficial GraphQL; lowest reliability, first to cut.

## 5. LLM layer (`agent/llm.py`)

One `chat(messages, tools?, json_mode?)` function with a fallback chain:

```
Gemini (gemini-3.5-flash-lite, OpenAI-compatible endpoint)
  → Groq (openai/gpt-oss-120b)
    → local Ollama (llama3.1:8b)   only if OLLAMA_ENABLED=true (off on Render)
```

A provider that errors is skipped for 60 s, then retried. Replies are normalised to one shape
(`content`, `tool_calls[].function.{name, arguments: dict}`); Gemini 3's `thought_signature` is
echoed back on tool turns (it 400s otherwise). If nothing is available, `RuntimeError` — the chat route
turns that into a friendly reply, and JD match / brief / questions fall back to deterministic text.

## 6. Downstream apps (`agent/apps.py`)

All results are **memoized** per (candidate, JD text) so rehearsed demo paths are instant.

- **`parse_jd`** — LLM extracts 5–10 `{requirement, skill, must_have}` (JSON mode); regex over known
  skills as fallback. Deduped per requirement line.
- **`score_requirements`** — each requirement takes the best evidence card whose skill matches. A
  requirement the resume never claims is still scored via a synthetic claim against GitHub / projects /
  feedback, so *"not on resume"* and *"no evidence"* stay separate facts.
- **`jd_match`** — per-requirement rows + `coverage` (share with ≥ Some evidence) + two-sentence
  LLM narrative that may not invent numbers.
- **`brief`** — markdown executive brief; every statement carries a `[source]` tag; no verdicts.
- **`interview_questions`** — targets low-evidence claims, recurring negative themes, thin JD requirements.
- **`rank_candidates`** — JD parsed once, then every candidate scored deterministically.
  `score = 0.5 × resume_fit + 0.5 × evidence_strength` where `resume_fit = requirements on resume / total`
  and `evidence_strength = Σ min(raw,10) / (10 × total)`. The resume is the base layer; external evidence
  stacks on top — otherwise anyone without a public footprint sinks regardless of fit.
- **`similar_jobs`** — Jaccard over extracted requirement skills against every stored job (+ small
  title-word bonus). Identical JDs are excluded.
- **`graph_evidence`** / **`jd_match_graph`** — see §8.

## 7. Agent (`agent/agent.py`, `agent/tools.py`)

Tool-calling loop (max 4 rounds) with five tools: `resolve_candidate`, `get_context`,
`get_company_history`, `get_evidence_for_claim`, `match_to_jd` (+ `graph_search` when
`CONTEXT_ENGINE=cognee`). When the request carries a `candidate_id` the compact context is injected into the
system prompt so most questions need no tool call; with `jd_text` the JD is injected too.

Two non-negotiable rules in the system prompt:
1. Never assert a person exists without a `resolve_candidate` hit (or injected context). `not_found` →
   "X is not in our user base." `multiple` → list and ask.
2. Never state a claim as verified without naming the source. Missing evidence is "no publicly verifiable
   evidence found" — never dishonesty. No hire/no-hire verdicts, no trust scores.

## 8. Knowledge graph (Cognee + Neo4j)

**Write side — seed time only.** `seed.py cognify` renders six separate documents per candidate
(resume, applications, feedback, projects, github, external), adds them to a per-candidate dataset
`cand_{id}` and runs `cognee.cognify()`. Six docs (not one blob) is what makes every entity traceable to a
source; per-candidate datasets prevent cross-candidate bleed. Cognee's own LLM is Gemini (`LLM_*` vars),
embeddings are local `nomic-embed-text`. `cognify --new` ingests only candidates missing from
`data/graph_datasets.json`. `cognify()` is **never** called from a request.

**Read side — request time.** `context/graph.py` talks to Neo4j directly with the `neo4j` driver:
- `subgraph(cid)`: DocumentChunk nodes (labelled by heading → resume/feedback/github/…) → `contains` →
  Entity nodes with their `is_a` types. Scoped by `source_dataset_ids`, resolved via `graph_datasets.json`
  (so production needs no Cognee install and no local Cognee DB).
- `graph_match(subgraph, requirements)`: which entities match each JD skill and which source documents
  contain them.
- `match_graph(requirements, candidates)`: one cross-candidate graph (JD nodes ↔ entities ↔ candidates)
  with edges ordered requirement-major — the UI reveals them one at a time ("live" matching).
- `graph_evidence` adds a per-requirement narrative: Cognee `GRAPH_COMPLETION` when a local Cognee install is
  present, otherwise Gemini/Groq narrate the exact Neo4j facts shown on screen (`narrative_engine` says which).
  Both are grounded on the subgraph; neither invents scores.

## 9. Seeding pipeline (`seed.py`, `platform_overlay.py`)

```
python seed.py parse [--new]   resumes → candidate JSON
python platform_overlay.py     apply fabricated ATS history + clean-ups (safe to re-run)
python seed.py fetch           warm cache/ for every candidate
python seed.py cognify [--new] ingest into Cognee/Neo4j, write data/graph_datasets.json
```

`parse`: PDF/DOCX/TXT text (+ PDF link annotations, where LinkedIn/GitHub URLs usually hide) → LLM
extraction of name/title/skills/work history (JSON mode) → LLM claim extraction (one atomic claim per
skill) → handles from URLs (or `data/resumes/handles.txt` overrides). Idempotent: a resume file already
mapped to a candidate id keeps that id; `--new` skips known files. The `platform` block is preserved
across re-parses.

`platform_overlay.py`: the ATS data (applications, stages, outcomes, feedback, projects, notes) is
fictional and lives here, keyed by candidate id, with a campus-cohort default. It also normalises dates,
strips IDE/editor "skills", merges `SpringBoot`/`Spring Boot`, trims summaries.

## 10. Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | engine, LLM chain, candidate count |
| GET | `/candidates` | list |
| GET | `/candidates/resolve?name=` | existence check |
| GET | `/candidates/{id}/context` | full context object (`?refresh=true` refetches signals) |
| GET | `/candidates/{id}/resume` | original resume file |
| GET | `/candidates/{id}/graph` | Neo4j subgraph |
| POST | `/candidates/{id}/jd-match` | `{jd_text}` |
| POST | `/candidates/{id}/brief` | `{jd_text?}` |
| POST | `/candidates/{id}/interview-questions` | `{jd_text?}` |
| POST | `/candidates/{id}/graph-evidence` | `{jd_text}` |
| POST | `/agent/chat` | `{candidate_id?, jd_text?, message, history[]}` |
| GET | `/jobs?q=` | search stored jobs |
| GET | `/jobs/{job_id}` | job with JD text |
| POST | `/jd/rank` | rank every candidate |
| POST | `/jd/graph` | cross-candidate match graph |
| POST | `/jd/similar` | similar stored openings |
| POST | `/jd/extract` | multipart file → text |
| GET | `/jds` | legacy sample JDs |
| POST | `/seed/rebuild` | reload JSON, clear caches |

## 11. Configuration (`.env`)

| Var | Meaning |
|---|---|
| `CONTEXT_ENGINE` | `direct` (default) or `cognee` |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | primary LLM |
| `GROQ_API_KEY`, `GROQ_MODEL` | fallback LLM |
| `OLLAMA_ENABLED`, `OLLAMA_ENDPOINT`, `OLLAMA_MODEL` | local fallback (off on Render) |
| `LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY` | **Cognee's** extraction LLM (seed time) |
| `EMBEDDING_*` | Cognee embeddings (local Ollama `nomic-embed-text`) |
| `GRAPH_DATABASE_*` | Neo4j Aura |
| `GITHUB_TOKEN`, `TAVILY_API_KEY` | signal fetchers |

## 12. Running

```bash
python -m venv ../venv && source ../venv/bin/activate
pip install -r requirements.txt            # runtime (what Render installs)
pip install -r requirements-cognee.txt     # + Cognee, for seeding locally
uvicorn main:app --port 8000 --reload
```

Production (Render): `requirements.txt` only, `OLLAMA_ENABLED=false`, `CONTEXT_ENGINE=direct`; the graph is
read from Neo4j via `data/graph_datasets.json`. See the root `render.yaml`.
