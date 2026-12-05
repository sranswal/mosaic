"""LLM client with a fallback chain: Gemini → Groq → local Ollama.

Groq and Gemini are OpenAI-compatible (tools + JSON mode); Ollama uses its native /api/chat. Every provider
returns the same Ollama-style message shape ({content, tool_calls[].function.{name, arguments: dict}}).
A provider that fails is skipped for a 60s cooldown, then retried.
"""

import json
import re
import time
from typing import Any

import httpx

from config import GEMINI_API_KEY, GEMINI_MODEL, GROQ_API_KEY, GROQ_MODEL, LLM_ENDPOINT, LLM_MODEL, OLLAMA_ENABLED

COOLDOWN_S = 60

PROVIDERS = [  # (name, base_url, api_key, model) — in priority order; Ollama is always last
    ("gemini", "https://generativelanguage.googleapis.com/v1beta/openai", GEMINI_API_KEY, GEMINI_MODEL),
    ("groq", "https://api.groq.com/openai/v1", GROQ_API_KEY, GROQ_MODEL),
]
_down_until: dict[str, float] = {}


def _available() -> list[tuple[str, str, str, str]]:
    now = time.time()
    return [p for p in PROVIDERS if p[2] and now >= _down_until.get(p[0], 0.0)]


def provider() -> str:
    av = _available()
    return av[0][0] if av else ("ollama" if OLLAMA_ENABLED else "none")


def chain() -> list[str]:
    return [p[0] for p in PROVIDERS if p[2]] + (["ollama"] if OLLAMA_ENABLED else [])


async def _ollama(messages, tools, json_mode, temperature, num_ctx) -> dict:
    body: dict[str, Any] = {"model": LLM_MODEL, "messages": messages, "stream": False, "keep_alive": "2h",
                            "options": {"temperature": temperature, "num_ctx": num_ctx}}
    if tools:
        body["tools"] = tools
    if json_mode:
        body["format"] = "json"
    async with httpx.AsyncClient(timeout=180) as client:
        r = await client.post(f"{LLM_ENDPOINT}/api/chat", json=body)
        r.raise_for_status()
        return r.json()["message"]


async def _openai_compat(base_url: str, api_key: str, model: str, messages, tools, json_mode, temperature) -> dict:
    """OpenAI-compatible chat. Normalises the reply to Ollama's message shape (tool_calls[].function.arguments as dict)."""
    msgs = []
    for m in messages:
        if m.get("role") == "tool":
            msgs.append({"role": "tool", "tool_call_id": m.get("tool_call_id", "call_0"), "content": m["content"]})
        elif m.get("tool_calls"):
            msgs.append({"role": "assistant", "content": m.get("content") or None,
                         "tool_calls": [{"id": tc.get("id", f"call_{i}"), "type": "function",
                                         "function": {"name": tc["function"]["name"],
                                                      "arguments": json.dumps(tc["function"]["arguments"])},
                                         # Gemini 3.x rejects a follow-up turn unless its thought_signature comes back
                                         **({"extra_content": tc["extra_content"]} if tc.get("extra_content") else {})}
                                        for i, tc in enumerate(m["tool_calls"])]})
        else:
            msgs.append({"role": m["role"], "content": m["content"]})
    body: dict[str, Any] = {"model": model, "messages": msgs, "temperature": temperature}
    if tools:
        body["tools"] = tools
        body["tool_choice"] = "auto"
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    async with httpx.AsyncClient(timeout=60) as client:
        r = await client.post(f"{base_url}/chat/completions", json=body,
                              headers={"Authorization": f"Bearer {api_key}"})
        r.raise_for_status()
        m = r.json()["choices"][0]["message"]
    out = {"role": "assistant", "content": m.get("content") or ""}
    if m.get("tool_calls"):
        out["tool_calls"] = []
        for tc in m["tool_calls"]:
            try:
                args = json.loads(tc["function"].get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {}
            out["tool_calls"].append({"id": tc.get("id"), "function": {"name": tc["function"]["name"], "arguments": args},
                                      **({"extra_content": tc["extra_content"]} if tc.get("extra_content") else {})})
    return out


async def chat(messages: list[dict], tools: list[dict] | None = None, json_mode: bool = False,
               temperature: float = 0.2, num_ctx: int = 8192) -> dict:
    for name, base_url, key, model in _available():
        try:
            return await _openai_compat(base_url, key, model, messages, tools, json_mode, temperature)
        except Exception as e:  # noqa: BLE001 — next provider in the chain covers for a cooldown window
            print(f"[llm] {name} failed ({type(e).__name__}: {str(e)[:200]}); skipping it for {COOLDOWN_S}s")
            _down_until[name] = time.time() + COOLDOWN_S
    if not OLLAMA_ENABLED:
        raise RuntimeError("No LLM provider available (Gemini/Groq failed or unset; Ollama disabled)")
    return await _ollama(messages, tools, json_mode, temperature, num_ctx)


_PREAMBLE = re.compile(r"^(here('s| is| are)[^\n:]*:\s*)", re.I)


async def complete(system: str, user: str, temperature: float = 0.3) -> str:
    m = await chat([{"role": "system", "content": system}, {"role": "user", "content": user}],
                   temperature=temperature)
    return _PREAMBLE.sub("", m.get("content", "").strip()).strip()


async def complete_json(system: str, user: str, temperature: float = 0.0) -> Any:
    m = await chat([{"role": "system", "content": system}, {"role": "user", "content": user}],
                   json_mode=True, temperature=temperature)
    txt = m.get("content", "")
    try:
        return json.loads(txt)
    except json.JSONDecodeError:
        # llama occasionally wraps JSON in prose; salvage the first {...} or [...]
        m2 = re.search(r"(\{.*\}|\[.*\])", txt, re.S)
        return json.loads(m2.group(1)) if m2 else {}
