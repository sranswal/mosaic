"""Markdown renderers: seed record + signals → the 6 ingestion docs (§5.1) and prompt context."""

from models import Candidate, ContextObject


def render_resume_md(c: Candidate) -> str:
    return f"# Resume: {c.name}\n\n{c.resume.raw_text}"


def render_applications_md(c: Candidate) -> str:
    lines = [f"# Application history at our company for {c.name}"]
    if not c.platform.applications:
        lines.append("No prior applications.")
    for a in sorted(c.platform.applications, key=lambda a: a.year):
        lines.append(f"- {a.year}: applied for {a.role}; reached {a.stage_reached}; outcome {a.outcome}.")
    return "\n".join(lines)


def render_feedback_md(c: Candidate) -> str:
    lines = [f"# Interview feedback on {c.name}"]
    fb = [a for a in c.platform.applications if a.feedback]
    if not fb:
        lines.append("No interview feedback recorded.")
    for a in fb:
        lines.append(f"- {a.year} {a.role} ({a.stage_reached}): {a.feedback}")
    if c.platform.recruiter_notes:
        lines.append("\nRecruiter notes:")
        lines += [f"- {n}" for n in c.platform.recruiter_notes]
    return "\n".join(lines)


def render_projects_md(c: Candidate) -> str:
    lines = [f"# Projects submitted to our platform by {c.name}"]
    if not c.platform.projects:
        lines.append("No projects submitted.")
    for p in c.platform.projects:
        lines.append(f"- {p.title} ({', '.join(p.stack)}): {p.description}")
    return "\n".join(lines)


def render_github_md(c: Candidate, gh: dict) -> str:
    if not gh.get("available"):
        return f"# GitHub for {c.name}\nUnavailable: {gh.get('reason')}"
    langs = ", ".join(f"{k} {v:.0%}" for k, v in gh.get("languages", {}).items())
    lines = [f"# GitHub profile of {c.name} (@{gh['username']})",
             f"{gh.get('repos')} original repos, {gh.get('followers')} followers, last push {gh.get('last_commit')}.",
             f"Language mix: {langs}.", "Notable repos:"]
    for r in gh.get("notable_repos", []):
        lines.append(f"- {r['name']} [{r.get('language')}] ★{r['stars']}: {r['description']}")
    return "\n".join(lines)


def render_external_md(c: Candidate, lc: dict, li: dict) -> str:
    lines = [f"# External profiles of {c.name}"]
    if lc.get("available"):
        lines.append(f"LeetCode @{lc['username']}: {lc['solved']} solved "
                     f"({', '.join(f'{k} {v}' for k, v in lc['by_difficulty'].items())}); "
                     f"languages {', '.join(lc.get('languages', {}))}.")
    else:
        lines.append(f"LeetCode unavailable: {lc.get('reason')}")
    if li.get("available"):
        lines.append(f"LinkedIn headline: {li.get('headline')}\nAbout: {li.get('about')}")
    else:
        lines.append(f"LinkedIn unavailable: {li.get('reason')}")
    return "\n".join(lines)


def ingestion_docs(c: Candidate, signals: dict) -> list[tuple[str, str]]:
    return [
        ("resume", render_resume_md(c)),
        ("applications", render_applications_md(c)),
        ("feedback", render_feedback_md(c)),
        ("projects", render_projects_md(c)),
        ("github", render_github_md(c, signals["github"])),
        ("external", render_external_md(c, signals["leetcode"], signals["linkedin"])),
    ]


def context_for_prompt(ctx: ContextObject, max_chars: int = 6000) -> str:
    """Compact, source-labelled view of a context object for LLM prompts."""
    i, p, h, e = ctx.identity, ctx.professional_context, ctx.company_history, ctx.external_signals
    lines = [f"CANDIDATE: {i['name']} — {i['title']} ({i.get('location')})",
             f"Sources verified: {', '.join(i['sources_verified'])}",
             f"Trajectory: {p['trajectory']}",
             f"Claimed skills (resume): {', '.join(p['claimed_skills'])}",
             "Work history (resume):"]
    for w in p["work_history"][:5]:
        lines.append(f"  - {w['title']} @ {w['company']} {w.get('start') or '?'}–{w.get('end') or 'present'}: {w.get('summary','')[:160]}")
    lines.append(f"Company history (ATS): {h['application_count']} application(s)"
                 + (f", first seen {h['first_seen']}" if h["first_seen"] else ""))
    for a in h["prior_outcomes"]:
        lines.append(f"  - {a['year']} {a['role']}: reached {a['stage_reached']}, {a['outcome']}"
                     + (f'; feedback: "{a["feedback"]}"' if a.get("feedback") else ""))
    if h["recurring_themes"]:
        lines.append(f"Recurring feedback themes: {'; '.join(h['recurring_themes'])}")
    for pr in h["projects"]:
        lines.append(f"Platform project: {pr['title']} ({', '.join(pr['stack'])})")
    gh = e["github"]
    if gh.get("available"):
        lines.append(f"GitHub: {gh['repos']} repos, langs {gh['languages']}, last push {gh['last_commit']}")
    else:
        lines.append(f"GitHub: unavailable ({gh.get('reason')})")
    lc = e["leetcode"]
    lines.append(f"LeetCode: {lc['solved']} solved {lc['by_difficulty']}" if lc.get("available")
                 else f"LeetCode: unavailable ({lc.get('reason')})")
    li = e["linkedin"]
    lines.append(f"LinkedIn: {li.get('headline')} (quality: {li.get('source_quality')})" if li.get("available")
                 else f"LinkedIn: unavailable ({li.get('reason')})")
    lines.append("EVIDENCE PER CLAIM (deterministic, do not change these labels):")
    for k in ctx.claims:
        srcs = ", ".join(k.sources) if k.sources else "none"
        lines.append(f"  - {k.skill}: {k.label} (score {k.raw_score}, {k.independent_source_count} independent sources: {srcs})")
    if ctx.gaps:
        lines.append("GAPS: " + "; ".join(ctx.gaps))
    out = "\n".join(lines)
    return out[:max_chars]
