"""build_context_direct(): the deterministic engine. Same output shape as the Cognee engine."""

from collections import Counter

from context.evidence import score_all
from fetchers.signals import fetch_all
from models import Candidate, ContextObject


def _trajectory(c: Candidate) -> str:
    wh = c.resume.work_history
    if not wh:
        return "No work history on resume"
    companies = {w.company for w in wh}
    titles = [w.title for w in sorted(wh, key=lambda w: w.start or "")]
    senior = any(k in (titles[-1] or "").lower() for k in ("senior", "lead", "staff", "principal", "manager", "head"))
    yrs = c.resume.years_experience
    parts = [f"{yrs:g} yrs" if yrs else "Experience unspecified",
             f"{len(companies)} compan{'y' if len(companies) == 1 else 'ies'}",
             "senior/lead scope" if senior else "IC scope"]
    if len(titles) > 1:
        parts.append(f"{titles[0]} → {titles[-1]}")
    return ", ".join(parts)


def _recurring_themes(c: Candidate) -> list[str]:
    """Skill/theme words that show up in ≥2 pieces of interview feedback."""
    counts: Counter = Counter()
    for a in c.platform.applications:
        if not a.feedback:
            continue
        from context.evidence import _feedback_polarity, _mentions
        seen: set[str] = set()
        # claimed skills first; generic themes only if no claimed skill already covers that mention
        for s in c.resume.claimed_skills:
            if _mentions(s, a.feedback) and s.lower() not in seen:
                seen.add(s.lower())
                counts[(s, _feedback_polarity(a.feedback, s))] += 1
        for s in ("system design", "communication", "coding", "architecture"):
            if _mentions(s, a.feedback) and not any(_mentions(k, s) or _mentions(s, k) for k in seen):
                counts[(s, _feedback_polarity(a.feedback, s))] += 1
    themes = [f"{s} flagged {n}× ({pol})" for (s, pol), n in counts.most_common() if n >= 2]
    return themes


def build_context_direct(c: Candidate, refresh: bool = False) -> ContextObject:
    signals = fetch_all(c, refresh)
    cards = score_all(c, signals)

    verified = ["resume"]
    if c.platform.applications or c.platform.projects:
        verified.append("ats")
    for k in ("github", "leetcode", "linkedin"):
        if signals[k].get("available"):
            verified.append(k)

    gh = signals["github"]
    apps = sorted(c.platform.applications, key=lambda a: a.year)
    primary = [k.skill for k in cards[:4] if k.raw_score >= 3] or c.resume.claimed_skills[:3]

    none = [k.skill for k in cards if k.raw_score == 0]
    limited = [k.skill for k in cards if 0 < k.raw_score < 3]
    gaps = []
    if none:
        gaps.append(f"No public evidence for: {', '.join(none[:6])}" + (f" (+{len(none)-6} more)" if len(none) > 6 else ""))
    if limited:
        gaps.append(f"Only limited evidence for: {', '.join(limited[:6])}")
    for k in ("github", "leetcode", "linkedin"):
        if not signals[k].get("available"):
            gaps.append(f"{k.capitalize()} unavailable: {signals[k].get('reason')}")

    return ContextObject(
        candidate_id=c.id,
        identity={"name": c.name, "title": c.current_title, "location": c.location, "email": c.email,
                  "aliases": c.aliases, "handles": c.handles.model_dump(), "sources_verified": verified},
        professional_context={
            "summary": (c.resume.work_history[0].summary if c.resume.work_history else "")[:300],
            "years_experience": c.resume.years_experience,
            "primary_stack": primary,
            "claimed_skills": c.resume.claimed_skills,
            "trajectory": _trajectory(c),
            "work_history": [w.model_dump() for w in c.resume.work_history],
            "education": c.resume.education,
        },
        company_history={
            "application_count": len(apps),
            "first_seen": apps[0].year if apps else None,
            "prior_outcomes": [a.model_dump() for a in apps],
            "recurring_themes": _recurring_themes(c),
            "projects": [p.model_dump() for p in c.platform.projects],
            "recruiter_notes": c.platform.recruiter_notes,
        },
        external_signals={
            "github": ({k: v for k, v in gh.items() if k != "all_repos"} if gh.get("available") else gh),
            "leetcode": signals["leetcode"],
            "linkedin": ({k: v for k, v in signals["linkedin"].items() if k != "raw_content"}
                         if signals["linkedin"].get("available") else signals["linkedin"]),
        },
        claims=cards,
        gaps=gaps,
        engine="direct",
    )
