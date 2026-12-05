"""Conversational agent over the context layer. Ollama tool-calling loop with two hard rules."""

import json

import store
from agent.llm import chat
from agent.tools import TOOL_SPECS, dumps, run_tool
from context.builder import build_context
from context.render import context_for_prompt
from models import ChatBody

SYSTEM = """You are Mosaic, the Candidate Context assistant for a hiring team. You answer questions about candidates
using ONLY the tools and the context provided. You are concise (under 180 words), factual, and neutral.

TWO NON-NEGOTIABLE RULES:
1. Never assert that a person exists in our database, or describe them, without a resolve_candidate hit
   (status exact or fuzzy) or a candidate context already provided below. If status is not_found, say plainly:
   "<name> is not in our user base." Do not invent a profile. If status is multiple, list the matches and ask
   which one.
2. Never state a skill or claim as verified without naming the source (resume, GitHub, LeetCode, LinkedIn,
   platform project, interview feedback). Where evidence is missing say "no publicly verifiable evidence found"
   — never say or imply the candidate lied, exaggerated, or that their resume "may not be supported". A gap is
   a place for the interviewer to validate, not a doubt about the person. Do not give hire/no-hire verdicts or
   trust scores. Never list a candidate's internal id.

Evidence labels (No public evidence found / Limited / Some / Good / Strong) are computed deterministically
from source weight × recency. Quote them as given; never invent numbers or percentages.
When the user says "this candidate", they mean the candidate whose context is provided below."""

MAX_TURNS = 4


async def run(body: ChatBody) -> dict:
    messages = [{"role": "system", "content": SYSTEM}]
    if body.candidate_id:
        c = store.get(body.candidate_id)
        if c:
            ctx = await build_context(c)
            messages[0]["content"] += (f"\n\nCURRENT CANDIDATE (id={c.id}) — already resolved, you may describe "
                                       f"them:\n{context_for_prompt(ctx, 5000)}")
    if body.jd_text:
        messages[0]["content"] += (f"\n\nCURRENT JOB DESCRIPTION (the recruiter is hiring for this; use match_to_jd with "
                                   f"this exact text when asked about fit/alignment):\n{body.jd_text[:3000]}")
    for m in body.history[-8:]:
        messages.append({"role": m.role, "content": m.content})
    messages.append({"role": "user", "content": body.message})

    tool_log: list[dict] = []
    for _ in range(MAX_TURNS):
        msg = await chat(messages, tools=TOOL_SPECS)
        calls = msg.get("tool_calls") or []
        if not calls:
            content = (msg.get("content") or "").strip()
            if content:
                return {"reply": content, "tool_calls": tool_log}
            break
        messages.append(msg)
        for call in calls:
            fn = call.get("function", {})
            name = fn.get("name", "")
            args = fn.get("arguments") or {}
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    args = {}
            result = await run_tool(name, args)
            tool_log.append({"tool": name, "args": args, "result": result})
            messages.append({"role": "tool", "content": dumps(result), "tool_call_id": call.get("id") or f"call_{len(tool_log)}"})
    # final answer without tools if the loop ran out
    msg = await chat(messages)
    return {"reply": (msg.get("content") or "").strip() or "I couldn't produce an answer.", "tool_calls": tool_log}
