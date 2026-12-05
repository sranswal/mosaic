"""Cognee engine (§5). cognify() runs ONLY from seed.py; the API only ever calls search()."""

import config  # noqa: F401 — must load .env before cognee is imported
from config import require_cognee_env
from context.direct import build_context_direct
from context.render import ingestion_docs
from fetchers.signals import fetch_all
from models import Candidate, ContextObject


def _dataset(cid: str) -> str:
    return f"cand_{cid}"


async def ingest_candidate(c: Candidate, pause_s: float = 5.0) -> None:
    """One doc at a time with a pause: Groq's free tier is 8k tokens/min and cognify fans out ~6 LLM calls per doc."""
    require_cognee_env()
    import asyncio
    import cognee

    signals = fetch_all(c)
    ds = _dataset(c.id)
    docs = ingestion_docs(c, signals)
    for i, (doc_type, text) in enumerate(docs):
        await cognee.add(text, dataset_name=ds)
        await cognee.cognify(datasets=[ds])
        print(f"    [{c.id}] cognified {doc_type} ({i+1}/{len(docs)})", flush=True)
        if i < len(docs) - 1:
            await asyncio.sleep(pause_s)


async def reset_all() -> None:
    require_cognee_env()
    import cognee

    await cognee.prune.prune_data()
    await cognee.prune.prune_system(metadata=True)


async def search(cid: str, question: str) -> list[str]:
    require_cognee_env()
    import cognee
    from cognee import SearchType

    res = await cognee.search(query_text=question, query_type=SearchType.GRAPH_COMPLETION,
                              datasets=[_dataset(cid)])
    return [str(r) for r in res]


async def build_context_cognee(c: Candidate, refresh: bool = False) -> ContextObject:
    """Deterministic parts come from the direct engine; the synthesized summary comes from the graph."""
    ctx = build_context_direct(c, refresh)
    try:
        answers = await search(c.id, f"Summarize {c.name}'s professional background, strongest skills, "
                                     "and history with our company in 3 sentences.")
        if answers:
            ctx.professional_context["summary"] = answers[0][:600]
        ctx.engine = "cognee"
    except Exception as e:  # noqa: BLE001 — never let the graph take the demo down
        ctx.engine = f"direct (cognee failed: {type(e).__name__})"
    return ctx
