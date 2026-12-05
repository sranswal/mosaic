"""LeetCode via the unofficial GraphQL endpoint. Lowest reliability; first to cut."""

from datetime import datetime, timezone

import httpx

from fetchers.cache import cached

Q = """
query userProfile($username: String!) {
  matchedUser(username: $username) {
    username
    profile { ranking reputation }
    submitStatsGlobal { acSubmissionNum { difficulty count } }
    languageProblemCount { languageName problemsSolved }
  }
  recentAcSubmissionList(username: $username, limit: 5) { title timestamp }
}
"""


def _fetch(username: str) -> dict:
    r = httpx.post("https://leetcode.com/graphql", json={"query": Q, "variables": {"username": username}},
                   headers={"Referer": "https://leetcode.com", "User-Agent": "Mozilla/5.0"}, timeout=15)
    r.raise_for_status()
    d = r.json().get("data") or {}
    mu = d.get("matchedUser")
    if not mu:
        return {"available": False, "reason": f"LeetCode user '{username}' not found"}
    by_diff = {x["difficulty"].lower(): x["count"] for x in mu["submitStatsGlobal"]["acSubmissionNum"]}
    recent = d.get("recentAcSubmissionList") or []
    last = max((int(x["timestamp"]) for x in recent), default=None)
    return {
        "available": True,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "username": username,
        "profile_url": f"https://leetcode.com/u/{username}/",
        "solved": by_diff.get("all", 0),
        "by_difficulty": {k: v for k, v in by_diff.items() if k != "all"},
        "ranking": (mu.get("profile") or {}).get("ranking"),
        "languages": {x["languageName"]: x["problemsSolved"] for x in mu.get("languageProblemCount") or []},
        "last_accepted": datetime.fromtimestamp(last, tz=timezone.utc).isoformat() if last else None,
    }


def fetch_leetcode(username: str | None, refresh: bool = False) -> dict:
    if not username:
        return {"available": False, "reason": "No LeetCode handle on record"}
    return cached("leetcode", username, lambda: _fetch(username), refresh)
