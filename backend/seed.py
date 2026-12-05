"""Seed pipeline.

  python seed.py parse      # data/resumes/* → data/candidates/{id}.json (LLM extraction, preserves platform block)
  python seed.py fetch      # warm cache/ for every candidate (GitHub, LinkedIn, LeetCode)
  python seed.py cognify    # ingest all candidates into Cognee (per-candidate datasets). Slow. Never from the API.
  python seed.py all

Resume handles: data/resumes/handles.txt, one line per file:
  <filename> | <github> | <leetcode> | <linkedin_url>
"""

import asyncio
import json
import re
import sys
from pathlib import Path

import config  # noqa: F401
from config import CANDIDATES_DIR, RESUMES_DIR
from agent.llm import complete_json
from models import Candidate, Claim, Platform, Resume


# ---------- text extraction ----------

def extract_text(path: Path) -> str:
    if path.suffix.lower() == ".pdf":
        from pypdf import PdfReader
        reader = PdfReader(str(path))
        text = "\n".join((p.extract_text() or "") for p in reader.pages)
        # hyperlinks (LinkedIn/GitHub) usually live in link annotations, not the text layer
        urls = set()
        for page in reader.pages:
            for a in page.get("/Annots") or []:
                try:
                    uri = a.get_object().get("/A", {}).get("/URI")
                except Exception:  # noqa: BLE001
                    uri = None
                if uri and "mailto:" not in str(uri):
                    urls.add(str(uri))
        return text + ("\n\nLinks: " + " ".join(sorted(urls)) if urls else "")
    if path.suffix.lower() == ".docx":
        import docx
        d = docx.Document(str(path))
        parts = [p.text for p in d.paragraphs]
        for t in d.tables:
            for row in t.rows:
                parts.append(" | ".join(c.text for c in row.cells))
        return "\n".join(parts)
    return path.read_text(errors="ignore")


def clean(text: str) -> str:
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def handles_from_text(text: str) -> dict:
    h = {}
    if m := re.search(r"github\.com/([A-Za-z0-9-]+)", text, re.I):
        h["github"] = m.group(1)  # first github.com link's owner segment
    if m := re.search(r"leetcode\.com/(?:u/)?([A-Za-z0-9_-]+)", text, re.I):
        h["leetcode"] = m.group(1)
    if m := re.search(r"(https?://)?(www\.)?linkedin\.com/in/[A-Za-z0-9_%-]+/?", text, re.I):
        url = m.group(0).split("?")[0].rstrip("/")
        h["linkedin_url"] = url if url.startswith("http") else f"https://{url}"
    return h


def load_handle_overrides() -> dict[str, dict]:
    f = RESUMES_DIR / "handles.txt"
    out = {}
    if not f.exists():
        return out
    for line in f.read_text().splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split("|")]
        parts += [""] * (4 - len(parts))
        fname, gh, lc, li = parts[:4]
        out[fname] = {k: v for k, v in (("github", gh), ("leetcode", lc), ("linkedin_url", li)) if v}
    return out


# ---------- LLM extraction ----------

EXTRACT_SYS = """You convert a resume into structured JSON. Return exactly:
{
 "name": str, "email": str|null, "current_title": str, "location": str,
 "years_experience": number|null,
 "claimed_skills": [str, ...],          // 8-15 concrete technical skills/tools, canonical names (Python, AWS, React, System Design)
 "work_history": [{"company": str, "title": str, "start": "YYYY-MM"|null, "end": "YYYY-MM"|null, "summary": str}],
 "education": [str, ...]
}
Use only what the resume says. Dates as YYYY-MM or null. Summaries ≤ 200 chars. Do not invent."""

CLAIMS_SYS = """Extract atomic, checkable skill claims from a resume. Return JSON:
{"claims": [{"skill": "<canonical skill, one of the candidate's claimed skills>", "assertion": "<the specific claim, e.g. '3 years building Go microservices at Acme'>"}]}
One claim per distinct skill (8-15 total). The assertion must be traceable to the resume text. Do not invent."""


async def extract_record(text: str) -> dict:
    data = await complete_json(EXTRACT_SYS, text[:9000])
    if not isinstance(data, dict) or not data.get("name"):
        raise ValueError("LLM extraction failed")
    return data


async def extract_claims(text: str, skills: list[str]) -> list[Claim]:
    data = await complete_json(CLAIMS_SYS, f"Claimed skills: {', '.join(skills)}\n\nRESUME:\n{text[:9000]}")
    raw = data.get("claims") if isinstance(data, dict) else data
    claims, seen = [], set()
    for i, c in enumerate(raw or []):
        if not isinstance(c, dict) or not c.get("skill"):
            continue
        key = c["skill"].strip().lower()
        if key in seen:
            continue
        seen.add(key)
        claims.append(Claim(id=f"c{len(claims)+1}", skill=c["skill"].strip(),
                            assertion=(c.get("assertion") or f"Lists {c['skill']} on resume").strip()))
    # guarantee every claimed skill has a claim so the evidence model covers all of them
    for s in skills:
        if s.lower() not in seen:
            seen.add(s.lower())
            claims.append(Claim(id=f"c{len(claims)+1}", skill=s, assertion=f"Lists {s} on resume"))
    return claims


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def existing_ids() -> dict[str, str]:
    """resume filename → candidate id, so re-parsing never renumbers candidates that already exist."""
    out = {}
    for p in CANDIDATES_DIR.glob("*.json"):
        c = json.loads(p.read_text())
        if c.get("resume_file"):
            out[c["resume_file"]] = c["id"]
    return out


def next_index() -> int:
    nums = [int(p.name.split("_")[1]) for p in CANDIDATES_DIR.glob("cand_*.json")]
    return (max(nums) + 1) if nums else 1


async def parse_resume(path: Path, idx: int, overrides: dict) -> Candidate:
    text = clean(extract_text(path))
    print(f"  {path.name}: {len(text)} chars → extracting…")
    rec = await extract_record(text)
    cid = existing_ids().get(path.name) or f"cand_{idx:03d}_{slug(rec['name'])}"
    existing = CANDIDATES_DIR / f"{cid}.json"
    platform, prev_handles = Platform(), {}
    if existing.exists():  # keep hand-written platform history across re-parses
        prev = json.loads(existing.read_text())
        platform = Platform.model_validate(prev.get("platform", {}))
        prev_handles = prev.get("handles", {})
    handles = {**handles_from_text(text), **prev_handles, **overrides.get(path.name, {})}
    skills = [s for s in rec.get("claimed_skills", []) if isinstance(s, str)][:15]
    claims = await extract_claims(text, skills)
    name = rec["name"].strip()
    parts = name.split()
    aliases = list({f"{parts[0]} {parts[-1][0]}.", f"{parts[0][0]}. {parts[-1]}"} - {name}) if len(parts) > 1 else []
    return Candidate(
        id=cid, name=name, resume_file=path.name, aliases=aliases, email=rec.get("email"),
        current_title=rec.get("current_title") or "", location=rec.get("location") or "",
        handles=handles,
        resume=Resume(raw_text=text, years_experience=rec.get("years_experience"), claimed_skills=skills,
                      work_history=[w for w in rec.get("work_history", []) if isinstance(w, dict) and w.get("company")],
                      education=[e for e in rec.get("education", []) if isinstance(e, str)]),
        platform=platform, claims=claims,
    )


async def cmd_parse():
    CANDIDATES_DIR.mkdir(parents=True, exist_ok=True)
    files = sorted(p for p in RESUMES_DIR.glob("*") if p.suffix.lower() in (".pdf", ".docx", ".txt", ".md"))
    if not files:
        print(f"No resumes in {RESUMES_DIR}")
        return
    overrides = load_handle_overrides()
    known = existing_ids()
    only_new = "--new" in sys.argv
    for f in files:
        if only_new and f.name in known:
            continue
        try:
            c = await parse_resume(f, next_index(), overrides)
        except Exception as e:  # noqa: BLE001
            print(f"  FAILED {f.name}: {e}")
            continue
        out = CANDIDATES_DIR / f"{c.id}.json"
        out.write_text(c.model_dump_json(indent=2))
        print(f"  → {out.name}: {c.name}, {len(c.resume.claimed_skills)} skills, {len(c.claims)} claims, handles={c.handles.model_dump(exclude_none=True)}")


def cmd_fetch():
    import store
    from fetchers.signals import fetch_all
    for c in store.all_candidates():
        s = fetch_all(c)
        print(f"  {c.name}: " + ", ".join(f"{k}={'ok' if v.get('available') else 'n/a'}" for k, v in s.items()))


async def cmd_cognify():
    """`cognify` rebuilds everything; `cognify --new` adds only candidates not yet in the graph."""
    import store
    from config import DATA_DIR
    from context.cognee_engine import ingest_candidate, reset_all
    only_new = "--new" in sys.argv
    done: set[str] = set()
    if only_new:
        f = DATA_DIR / "graph_datasets.json"
        if f.exists():
            done = {k.removeprefix("cand_") for k in json.loads(f.read_text())}
    else:
        print("Resetting Cognee stores…")
        await reset_all()
    for c in store.all_candidates():
        if c.id in done:
            continue
        print(f"  cognify {c.name} …", flush=True)
        await ingest_candidate(c)
    # dataset name → id map, so production can read the graph from Neo4j without importing cognee
    from cognee.modules.data.methods import get_datasets
    from cognee.modules.users.methods import get_default_user
    from config import DATA_DIR
    user = await get_default_user()
    (DATA_DIR / "graph_datasets.json").write_text(json.dumps({d.name: str(d.id) for d in await get_datasets(user.id)}, indent=2))
    print("done")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    if cmd in ("parse", "all"):
        asyncio.run(cmd_parse())
    if cmd in ("fetch", "all"):
        cmd_fetch()
    if cmd == "cognify":
        asyncio.run(cmd_cognify())
