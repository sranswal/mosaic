"""In-memory candidate store loaded from data/candidates/*.json."""

import json
import re
from difflib import SequenceMatcher

from config import CANDIDATES_DIR
from models import Candidate

_CANDIDATES: dict[str, Candidate] = {}


def load() -> dict[str, Candidate]:
    _CANDIDATES.clear()
    for p in sorted(CANDIDATES_DIR.glob("*.json")):
        c = Candidate.model_validate_json(p.read_text())
        _CANDIDATES[c.id] = c
    return _CANDIDATES


def all_candidates() -> list[Candidate]:
    if not _CANDIDATES:
        load()
    return list(_CANDIDATES.values())


def get(cid: str) -> Candidate | None:
    if not _CANDIDATES:
        load()
    return _CANDIDATES.get(cid)


def _norm(s: str) -> str:
    return re.sub(r"[^a-z ]", "", s.lower()).strip()


def resolve(name: str) -> dict:
    """Existence check. status ∈ exact / fuzzy / multiple / not_found."""
    q = _norm(name)
    if not q:
        return {"status": "not_found", "query": name, "matches": []}

    exact, fuzzy = [], []
    for c in all_candidates():
        names = [c.name] + c.aliases
        if any(_norm(n) == q for n in names):
            exact.append(c)
            continue
        best = max(SequenceMatcher(None, q, _norm(n)).ratio() for n in names)
        # also accept token containment ("rahul" in "rahul sharma")
        tokens = q.split()
        contained = all(t in _norm(c.name).split() for t in tokens)
        if best >= 0.8 or contained:
            fuzzy.append((best if not contained else max(best, 0.85), c))

    def summary(c: Candidate, score: float) -> dict:
        return {"id": c.id, "name": c.name, "current_title": c.current_title,
                "location": c.location, "score": round(score, 2)}

    if len(exact) == 1 and not fuzzy:
        return {"status": "exact", "query": name, "matches": [summary(exact[0], 1.0)]}
    if exact:  # one exact hit but other people also match (e.g. "Vaishali" vs "Vaishali Verma") → disambiguate
        fuzzy.sort(key=lambda t: -t[0])
        return {"status": "multiple", "query": name,
                "matches": [summary(c, 1.0) for c in exact] + [summary(c, s) for s, c in fuzzy]}
    if len(fuzzy) == 1:
        return {"status": "fuzzy", "query": name, "matches": [summary(c, s) for s, c in fuzzy]}
    if len(fuzzy) > 1:
        fuzzy.sort(key=lambda t: -t[0])
        return {"status": "multiple", "query": name, "matches": [summary(c, s) for s, c in fuzzy]}
    return {"status": "not_found", "query": name, "matches": []}
