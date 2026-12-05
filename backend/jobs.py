"""Job openings with stored JDs: data/jobs/{JOB-ID}.json. Search + similarity for the recruiter screen."""

import json
import re
from difflib import SequenceMatcher

from config import DATA_DIR

JOBS_DIR = DATA_DIR / "jobs"
_JOBS: dict[str, dict] = {}


def load() -> dict[str, dict]:
    _JOBS.clear()
    JOBS_DIR.mkdir(parents=True, exist_ok=True)
    for p in sorted(JOBS_DIR.glob("*.json")):
        j = json.loads(p.read_text())
        _JOBS[j["job_id"]] = j
    return _JOBS


def all_jobs() -> list[dict]:
    if not _JOBS:
        load()
    return sorted(_JOBS.values(), key=lambda j: j.get("posted", ""), reverse=True)


def get(job_id: str) -> dict | None:
    if not _JOBS:
        load()
    return _JOBS.get(job_id.upper())


def summary(j: dict) -> dict:
    return {k: j.get(k) for k in ("job_id", "title", "department", "location", "status", "posted")}


def search(q: str) -> list[dict]:
    """Match on job id, title, department, location — substring first, then fuzzy."""
    s = q.strip().lower()
    if not s:
        return [summary(j) for j in all_jobs()]
    out = []
    for j in all_jobs():
        hay = " ".join(str(j.get(k, "")) for k in ("job_id", "title", "department", "location")).lower()
        if s in hay:
            out.append((1.0, j))
            continue
        score = max(SequenceMatcher(None, s, tok).ratio() for tok in re.split(r"[\s/()·-]+", hay) if tok)
        if score >= 0.75:
            out.append((score, j))
    out.sort(key=lambda t: -t[0])
    return [{**summary(j), "score": round(sc, 2)} for sc, j in out]


def _skillset(reqs: list[dict]) -> set[str]:
    return {r["skill"].strip().lower() for r in reqs if r.get("skill")}


def similar(jd_text: str, jd_reqs: list[dict], job_reqs: dict[str, list[dict]], top: int = 3) -> list[dict]:
    """Similarity = Jaccard over extracted requirement skills, nudged by title-word overlap with the JD's first line."""
    mine = _skillset(jd_reqs)
    head = set(re.findall(r"[a-z]{3,}", jd_text.strip().split("\n")[0].lower()))
    out = []
    for j in all_jobs():
        theirs = _skillset(job_reqs.get(j["job_id"], []))
        jac = len(mine & theirs) / len(mine | theirs) if (mine | theirs) else 0.0
        title = set(re.findall(r"[a-z]{3,}", j["title"].lower()))
        bonus = 0.15 * (len(head & title) / len(title)) if title else 0.0
        score = round(min(1.0, jac + bonus), 2)
        if score >= 0.2:
            out.append({**summary(j), "score": score, "shared_skills": sorted(mine & theirs),
                        "identical": j["jd_text"].strip() == jd_text.strip()})
    out.sort(key=lambda x: -x["score"])
    return out[:top]
