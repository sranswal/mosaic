"""GitHub REST fetcher. Returns repos, language mix, recency, notable repos."""

from collections import Counter
from datetime import datetime, timezone

import httpx

from config import GITHUB_TOKEN
from fetchers.cache import cached

API = "https://api.github.com"


def _headers() -> dict:
    h = {"Accept": "application/vnd.github+json", "User-Agent": "candidate-context-layer"}
    if GITHUB_TOKEN:
        h["Authorization"] = f"Bearer {GITHUB_TOKEN}"
    return h


def _fetch(username: str) -> dict:
    with httpx.Client(headers=_headers(), timeout=20) as client:
        u = client.get(f"{API}/users/{username}")
        if u.status_code == 404:
            return {"available": False, "reason": f"GitHub user '{username}' not found"}
        u.raise_for_status()
        user = u.json()

        repos: list[dict] = []
        page = 1
        while page <= 3:  # cap at 300 repos
            r = client.get(f"{API}/users/{username}/repos",
                           params={"per_page": 100, "sort": "pushed", "page": page})
            r.raise_for_status()
            batch = r.json()
            repos.extend(batch)
            if len(batch) < 100:
                break
            page += 1

        own = [r for r in repos if not r.get("fork")]
        lang_bytes: Counter = Counter()
        # language breakdown for the 25 most recently pushed own repos (rate-limit friendly)
        for r in own[:25]:
            try:
                lr = client.get(r["languages_url"])
                if lr.status_code == 200:
                    lang_bytes.update(lr.json())
            except httpx.HTTPError:
                pass

    total = sum(lang_bytes.values()) or 1
    languages = {k: round(v / total, 3) for k, v in lang_bytes.most_common(12)}
    last_push = max((r["pushed_at"] for r in own), default=None)

    def repo_view(r: dict) -> dict:
        return {
            "name": r["name"], "url": r["html_url"], "language": r.get("language"),
            "stars": r.get("stargazers_count", 0), "description": r.get("description") or "",
            "pushed_at": r.get("pushed_at"), "topics": r.get("topics", []),
        }

    notable = sorted(own, key=lambda r: (r.get("stargazers_count", 0), r.get("pushed_at") or ""), reverse=True)[:8]
    return {
        "available": True,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "username": username,
        "profile_url": user.get("html_url"),
        "name": user.get("name"), "bio": user.get("bio"), "company": user.get("company"),
        "location": user.get("location"), "followers": user.get("followers", 0),
        "public_repos": user.get("public_repos", 0), "created_at": user.get("created_at"),
        "repos": len(own), "forks": len(repos) - len(own),
        "languages": languages,
        "last_commit": last_push,
        "notable_repos": [repo_view(r) for r in notable],
        "all_repos": [repo_view(r) for r in own],
    }


def fetch_github(username: str | None, refresh: bool = False) -> dict:
    if not username:
        return {"available": False, "reason": "No GitHub handle on record"}
    return cached("github", username, lambda: _fetch(username), refresh)
