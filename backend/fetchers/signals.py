"""One call that gathers every external signal for a candidate."""

from fetchers.github import fetch_github
from fetchers.leetcode import fetch_leetcode
from fetchers.tavily_linkedin import fetch_linkedin
from models import Candidate


def fetch_all(c: Candidate, refresh: bool = False) -> dict:
    return {
        "github": fetch_github(c.handles.github, refresh),
        "leetcode": fetch_leetcode(c.handles.leetcode, refresh),
        "linkedin": fetch_linkedin(c.handles.linkedin_url, c.name, refresh),
    }
