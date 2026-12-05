"""Dispatch on CONTEXT_ENGINE. Everything downstream sees one shape."""

from config import CONTEXT_ENGINE
from context.direct import build_context_direct
from models import Candidate, ContextObject

_cache: dict[str, ContextObject] = {}


async def build_context(c: Candidate, refresh: bool = False) -> ContextObject:
    if c.id in _cache and not refresh:
        return _cache[c.id]
    if CONTEXT_ENGINE == "cognee":
        from context.cognee_engine import build_context_cognee
        ctx = await build_context_cognee(c, refresh)
    else:
        ctx = build_context_direct(c, refresh)
    _cache[c.id] = ctx
    return ctx


def invalidate() -> None:
    _cache.clear()


def invalidate_all() -> None:
    from agent.apps import _memo
    _cache.clear()
    _memo.clear()
