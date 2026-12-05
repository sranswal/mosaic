from typing import Optional

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

import store
from agent import agent
import jobs
from agent.apps import brief, graph_evidence, interview_questions, jd_match, jd_match_graph, rank_candidates, similar_jobs
from config import CONTEXT_ENGINE, JDS_DIR, RESUMES_DIR
from context.builder import build_context, invalidate_all
from models import ChatBody, JDMatchBody

router = APIRouter()


class OptionalJD(BaseModel):
    jd_text: Optional[str] = None


def _get(cid: str):
    c = store.get(cid)
    if c is None:
        raise HTTPException(404, f"candidate {cid} not found")
    return c


@router.get("/health")
async def health():
    from agent.llm import chain, provider
    return {"ok": True, "engine": CONTEXT_ENGINE, "llm": provider(), "llm_chain": chain(),
            "candidates": len(store.all_candidates())}


@router.get("/candidates")
async def list_candidates():
    return [{"id": c.id, "name": c.name, "current_title": c.current_title, "location": c.location,
             "applications": len(c.platform.applications), "handles": c.handles.model_dump()}
            for c in store.all_candidates()]


@router.get("/candidates/resolve")
async def resolve(name: str):
    return store.resolve(name)


@router.get("/candidates/{cid}/context")
async def context(cid: str, refresh: bool = False):
    return await build_context(_get(cid), refresh)


@router.post("/candidates/{cid}/jd-match")
async def jd(cid: str, body: JDMatchBody):
    return await jd_match(await build_context(_get(cid)), body.jd_text)


@router.post("/candidates/{cid}/brief")
async def make_brief(cid: str, body: OptionalJD):
    return await brief(await build_context(_get(cid)), body.jd_text)


@router.post("/candidates/{cid}/interview-questions")
async def questions(cid: str, body: OptionalJD):
    return await interview_questions(await build_context(_get(cid)), body.jd_text)


@router.post("/agent/chat")
async def chat_endpoint(body: ChatBody):
    try:
        return await agent.run(body)
    except Exception as e:  # noqa: BLE001 — surface as a reply, not a 500
        return {"reply": f"The assistant is unavailable right now ({type(e).__name__}). Evidence, JD match and history still work without it.",
                "tool_calls": []}


@router.get("/candidates/{cid}/resume")
async def resume_file(cid: str):
    c = _get(cid)
    path = RESUMES_DIR / (c.resume_file or "")
    if not c.resume_file or not path.exists():
        raise HTTPException(404, "resume file not on disk")
    media = {"pdf": "application/pdf", "txt": "text/plain", "md": "text/plain"}.get(path.suffix.lower()[1:], "application/octet-stream")
    return FileResponse(path, media_type=media, headers={"Content-Disposition": "inline"})


@router.get("/candidates/{cid}/graph")
async def graph(cid: str):
    from context.graph import subgraph
    _get(cid)
    return await subgraph(cid)


@router.post("/candidates/{cid}/graph-evidence")
async def graph_ev(cid: str, body: JDMatchBody):
    return await graph_evidence(await build_context(_get(cid)), body.jd_text)


@router.get("/jobs")
async def list_jobs(q: str = ""):
    return jobs.search(q)


@router.get("/jobs/{job_id}")
async def get_job(job_id: str):
    j = jobs.get(job_id)
    if not j:
        raise HTTPException(404, f"job {job_id} not found")
    return j


@router.post("/jd/similar")
async def jd_similar(body: JDMatchBody):
    return await similar_jobs(body.jd_text)


@router.post("/jd/rank")
async def jd_rank(body: JDMatchBody):
    return await rank_candidates(body.jd_text)


@router.post("/jd/graph")
async def jd_graph(body: JDMatchBody):
    return await jd_match_graph(body.jd_text)


@router.post("/jd/extract")
async def jd_extract(file: UploadFile = File(...)):
    """Upload a JD as PDF / DOCX / TXT → plain text."""
    import tempfile
    from pathlib import Path
    from seed import clean, extract_text
    suffix = Path(file.filename or "jd.txt").suffix.lower() or ".txt"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(await file.read())
        tmp_path = Path(tmp.name)
    try:
        text = clean(extract_text(tmp_path))
    finally:
        tmp_path.unlink(missing_ok=True)
    return {"filename": file.filename, "jd_text": text}


@router.get("/jds")
async def list_jds():
    JDS_DIR.mkdir(parents=True, exist_ok=True)
    return [{"name": p.stem.replace("_", " "), "text": p.read_text()} for p in sorted(JDS_DIR.glob("*.txt"))]


@router.post("/seed/rebuild")
async def rebuild():
    """Admin: reload seed JSON and clear the context cache. Cognify is run from seed.py, never here."""
    store.load()
    jobs.load()
    invalidate_all()
    return {"ok": True, "candidates": len(store.all_candidates())}
