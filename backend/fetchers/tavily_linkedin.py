"""LinkedIn via Tavily web search. Returns headline/about when found; partial by design."""

from datetime import datetime, timezone

from config import TAVILY_API_KEY
from fetchers.cache import cached


def _fetch(linkedin_url: str, name: str) -> dict:
    if not TAVILY_API_KEY:
        return {"available": False, "reason": "TAVILY_API_KEY not set"}
    from tavily import TavilyClient

    client = TavilyClient(api_key=TAVILY_API_KEY)
    query = f"{name} linkedin" if not linkedin_url else linkedin_url
    res = client.search(query, search_depth="advanced", include_raw_content=True,
                        max_results=5, include_domains=["linkedin.com"])
    hits = res.get("results", [])
    slug = linkedin_url.rstrip("/").split("/")[-1].lower()

    def hit_slug(h: dict) -> str:
        return h.get("url", "").split("?")[0].rstrip("/").split("/")[-1].lower()

    # Identity rule: the returned profile's slug must equal the one on the resume. "sangeeta-pandey" must not
    # accept "sangeeta-pandey-872a4824" — that is a different person with the same name.
    hits = [h for h in hits if hit_slug(h) == slug]
    if not hits:
        return {"available": False,
                "reason": f"LinkedIn search did not return the profile on the resume (/in/{slug}); identity not confirmed"}
    top = hits[0]
    raw = (top.get("raw_content") or top.get("content") or "")[:6000]
    return {
        "available": True,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "url": top.get("url"),
        "headline": top.get("title", "").replace(" | LinkedIn", "").strip(),
        "about": top.get("content", "")[:1500],
        "raw_content": raw,
        "source_quality": "partial" if len(raw) < 2000 else "good",
    }


def fetch_linkedin(linkedin_url: str | None, name: str, refresh: bool = False) -> dict:
    # Identity rule: no auto-merge across sources without a handle on the resume. Name-only search
    # would happily return a different person with the same name.
    if not linkedin_url:
        return {"available": False, "reason": "No LinkedIn URL on resume (name-only lookup not trusted)"}
    return cached("linkedin", linkedin_url, lambda: _fetch(linkedin_url, name), refresh)
