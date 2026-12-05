"""Deterministic evidence model (§4). No LLM anywhere in this file.

raw = Σ(weight × recency) over matched signals, bucketed into a label.
The LLM never assigns these numbers; it only narrates them.
"""

import re
from datetime import datetime, timezone

from models import Candidate, Claim, EvidenceCard, EvidenceSignal

SOURCE_WEIGHTS = {
    "github_repo_language": 3,
    "github_repo_mention": 2,        # name / description / topics mention (README not fetched)
    "github_recent_commit": 2,
    "platform_project": 3,
    "interview_feedback_positive": 3,
    "interview_feedback_negative": 0, # shown for transparency, contributes nothing
    "leetcode_activity": 1,
    "linkedin_headline": 1,
}

RECENCY_MULTIPLIER = [  # (max_months, multiplier)
    (6, 1.0),
    (18, 0.7),
    (36, 0.4),
    (10**6, 0.2),
]

BUCKETS = [  # (min_raw, label, filled_blocks)
    (10, "Strong evidence", 10),
    (6, "Good evidence", 7),
    (3, "Some evidence", 5),
    (1, "Limited evidence", 3),
    (0, "No public evidence found", 0),
]

# skill → extra tokens that count as a mention. All matched case-insensitively on word boundaries.
ALIASES: dict[str, list[str]] = {
    "go": ["golang"],
    "javascript": ["js", "es6", "ecmascript"],
    "typescript": ["ts"],
    "node.js": ["node", "nodejs", "express"],
    "react": ["reactjs", "react.js", "next.js", "nextjs"],
    "python": ["py", "django", "flask", "fastapi"],
    "aws": ["amazon web services", "ec2", "s3", "lambda", "dynamodb", "cloudformation", "eks"],
    "gcp": ["google cloud", "gke", "bigquery"],
    "azure": ["microsoft azure"],
    "postgresql": ["postgres", "psql"],
    "mongodb": ["mongo", "mongoose"],
    "kubernetes": ["k8s", "helm"],
    "docker": ["dockerfile", "container"],
    "machine learning": ["ml", "scikit-learn", "sklearn", "pytorch", "tensorflow", "keras"],
    "deep learning": ["pytorch", "tensorflow", "keras", "cnn", "transformer"],
    "distributed systems": ["distributed", "microservices", "kafka", "grpc", "system design"],
    "system design": ["architecture", "scalab", "microservices", "distributed systems", "distributed"],
    "sql": ["mysql", "postgres", "postgresql", "sqlite"],
    "c++": ["cpp"],
    "c#": ["csharp", ".net", "dotnet"],
    "rest": ["rest api", "restful"],
    "ci/cd": ["github actions", "jenkins", "gitlab ci"],
    "data structures": ["dsa", "algorithms"],
    "llm": ["langchain", "openai", "rag", "gpt", "llama"],
    "nlp": ["natural language", "spacy", "transformers", "bert"],
    "rag": ["retrieval-augmented", "retrieval augmented", "vector store", "vector database", "embeddings"],
    "ai agents": ["agentic", "multi-agent", "agent", "tool-calling", "langgraph"],
    "generative ai": ["genai", "gen ai", "llm", "large language model"],
    "message queue": ["kafka", "rabbitmq", "sqs", "pubsub", "message broker", "event-driven"],
    "message queues": ["kafka", "rabbitmq", "sqs", "pubsub", "message broker", "event-driven"],
    "event-driven architecture": ["kafka", "rabbitmq", "event-driven", "event sourcing"],
    "api security": ["spring security", "jwt", "oauth", "authentic", "authoriz"],
    "spring boot": ["springboot", "spring"],
    "java": ["spring boot", "springboot", "jvm"],
    "relational database": ["postgresql", "postgres", "mysql", "sql server", "sql"],
    "database": ["postgresql", "postgres", "mysql", "sql server", "mongodb", "sql"],
    "caching": ["redis", "memcached"],
    "cloud": ["aws", "azure", "gcp", "google cloud"],
    "infrastructure as code": ["terraform", "cloudformation", "pulumi"],
    "kotlin": ["android"],
    "android": ["kotlin", "jetpack"],
    "product management": ["product roadmap", "product owner", "user story"],
    "agile": ["scrum", "jira", "sprint"],
}


PREFIX_TERMS = {"scalab", "container", "authentic", "authoriz"}


def _patterns(skill: str) -> list[re.Pattern]:
    key = skill.lower().strip()
    terms = {key, *ALIASES.get(key, [])}
    pats = []
    for t in terms:
        esc = re.escape(t)
        # whole-word on both sides ("java" must not match "javascript"); PREFIX_TERMS may run on (scalab-ility)
        tail = "" if t in PREFIX_TERMS else r"(?![a-z0-9+#])"
        pats.append(re.compile(rf"(?<![a-z0-9+#]){esc}{tail}", re.I))
    return pats


def _mentions(skill: str, text: str | None) -> bool:
    if not text:
        return False
    return any(p.search(text) for p in _patterns(skill))


def _months_since(iso: str | None) -> float | None:
    if not iso:
        return None
    try:
        dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except ValueError:
        try:
            dt = datetime.strptime(iso[:7], "%Y-%m").replace(tzinfo=timezone.utc)
        except ValueError:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - dt).days / 30.4


def recency_multiplier(iso: str | None) -> float:
    m = _months_since(iso)
    if m is None:
        return 0.7  # undated signal: treat as moderately recent
    for max_m, mult in RECENCY_MULTIPLIER:
        if m < max_m:
            return mult
    return 0.2


def bucket(raw: float) -> tuple[str, str]:
    if raw <= 0:
        return BUCKETS[-1][1], "░" * 10
    for min_raw, label, filled in BUCKETS[:-1]:
        if raw >= min_raw:
            return label, "█" * filled + "░" * (10 - filled)
    label, filled = BUCKETS[-2][1], BUCKETS[-2][2]  # 0 < raw < 1 → Limited
    return label, "█" * filled + "░" * (10 - filled)


POSITIVE = re.compile(r"\b(strong|good|solid|deep|excellent|impressive|great|clear|thorough|confident)\b", re.I)
NEGATIVE = re.compile(r"\b(shallow|weak|surface|lacking|limited|struggled|unclear|poor|gaps?)\b", re.I)


def _feedback_polarity(text: str, skill: str) -> str:
    """Polarity of the clause that mentions the skill, not the whole feedback."""
    for clause in re.split(r"[.;]\s*", text):
        if _mentions(skill, clause):
            if NEGATIVE.search(clause):
                return "negative"
            if POSITIVE.search(clause):
                return "positive"
            return "neutral"
    return "neutral"


def score_claim(claim: Claim, c: Candidate, signals: dict) -> EvidenceCard:
    skill = claim.skill
    found: list[EvidenceSignal] = []

    def add(kind: str, source: str, observation: str, dated: str | None = None, url: str | None = None):
        w = SOURCE_WEIGHTS[kind]
        found.append(EvidenceSignal(source=source, kind=kind, observation=observation,
                                    weight=w, recency=recency_multiplier(dated), dated=dated, url=url))

    # --- GitHub ---
    gh = signals.get("github") or {}
    if gh.get("available"):
        lang_repos = [r for r in gh.get("all_repos", []) if r.get("language") and _mentions(skill, r["language"])]
        if lang_repos:
            newest = max(lang_repos, key=lambda r: r.get("pushed_at") or "")
            add("github_repo_language", "github",
                f"{len(lang_repos)} repo(s) with primary language {newest['language']} "
                f"(e.g. {', '.join(r['name'] for r in lang_repos[:3])})",
                newest.get("pushed_at"), gh.get("profile_url"))
            recent = [r for r in lang_repos if (_months_since(r.get("pushed_at")) or 99) < 6]
            if recent:
                add("github_recent_commit", "github",
                    f"{len(recent)} {newest['language']} repo(s) pushed in the last 6 months "
                    f"(latest: {recent[0]['name']})", recent[0].get("pushed_at"), recent[0].get("url"))
        mention_repos = [r for r in gh.get("all_repos", [])
                         if r not in lang_repos and (_mentions(skill, r["name"]) or _mentions(skill, r["description"])
                                                     or any(_mentions(skill, t) for t in r.get("topics", [])))]
        if mention_repos:
            top = mention_repos[0]
            add("github_repo_mention", "github",
                f"{len(mention_repos)} repo(s) reference {skill} in name/description/topics "
                f"(e.g. {top['name']})", top.get("pushed_at"), top.get("url"))

    # --- Platform projects ---
    for p in c.platform.projects:
        if any(_mentions(skill, s) for s in p.stack) or _mentions(skill, p.title) or _mentions(skill, p.description):
            add("platform_project", "platform_project", f"Submitted project '{p.title}' uses {skill}")

    # --- Interview feedback ---
    for a in c.platform.applications:
        if a.feedback and _mentions(skill, a.feedback):
            pol = _feedback_polarity(a.feedback, skill)
            kind = "interview_feedback_positive" if pol == "positive" else "interview_feedback_negative"
            add(kind, "interview_feedback",
                f"{a.year} {a.role} ({a.stage_reached}): \"{a.feedback}\"", f"{a.year}-06")

    # --- LeetCode ---
    lc = signals.get("leetcode") or {}
    if lc.get("available"):
        for lang, n in (lc.get("languages") or {}).items():
            if _mentions(skill, lang):
                add("leetcode_activity", "leetcode", f"{n} LeetCode problems solved in {lang}",
                    lc.get("last_accepted"), lc.get("profile_url"))

    # --- LinkedIn ---
    li = signals.get("linkedin") or {}
    if li.get("available") and (_mentions(skill, li.get("headline")) or _mentions(skill, li.get("about"))
                                or _mentions(skill, li.get("raw_content"))):
        add("linkedin_headline", "linkedin", f"{skill} appears on LinkedIn profile", li.get("fetched_at"), li.get("url"))

    raw = round(sum(s.weight * s.recency for s in found), 2)
    label, bar = bucket(raw)
    sources = sorted({s.source for s in found if s.weight > 0})
    return EvidenceCard(claim_id=claim.id, skill=skill, assertion=claim.assertion, raw_score=raw,
                        label=label, bar=bar, independent_source_count=len(sources), sources=sources,
                        signals=found)


def score_all(c: Candidate, signals: dict) -> list[EvidenceCard]:
    claims = c.claims or [Claim(id=f"c{i+1}", skill=s, assertion=f"Lists {s} on resume")
                          for i, s in enumerate(c.resume.claimed_skills)]
    cards = [score_claim(cl, c, signals) for cl in claims]
    cards.sort(key=lambda k: -k.raw_score)
    return cards
