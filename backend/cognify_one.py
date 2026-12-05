"""python cognify_one.py <candidate_id>  — ingest a single candidate into Cognee (for testing the graph engine)."""
import asyncio, sys, time
import config  # noqa
import store
from context.cognee_engine import ingest_candidate, search

async def main(cid):
    c = store.get(cid)
    t = time.time()
    await ingest_candidate(c)
    print(f"cognified {c.name} in {time.time()-t:.0f}s")
    print(await search(cid, f"What are {c.name}'s strongest skills and what did our interviewers say?"))

asyncio.run(main(sys.argv[1]))
