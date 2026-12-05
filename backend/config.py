"""Loads .env and exposes settings.

Import this module BEFORE `cognee` anywhere in the import chain. Cognee reads
its settings from the environment at import time; if the .env file isn't
loaded yet it silently falls back to its default local Kuzu graph store.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent
ROOT_DIR = BACKEND_DIR.parent
DATA_DIR = ROOT_DIR / "data"
CANDIDATES_DIR = DATA_DIR / "candidates"
RESUMES_DIR = DATA_DIR / "resumes"
JDS_DIR = DATA_DIR / "jds"
CACHE_DIR = ROOT_DIR / "cache"

_ENV_PATH = BACKEND_DIR / ".env"
load_dotenv(_ENV_PATH)

CONTEXT_ENGINE = os.environ.get("CONTEXT_ENGINE", "direct").lower()

# App-side Ollama fallback. (LLM_* vars belong to Cognee.)
LLM_ENDPOINT = os.environ.get("OLLAMA_ENDPOINT", "http://localhost:11434").rstrip("/").removesuffix("/v1")
LLM_MODEL = os.environ.get("OLLAMA_MODEL", "llama3.1:8b")
OLLAMA_ENABLED = os.environ.get("OLLAMA_ENABLED", "true").lower() not in ("0", "false", "no")  # set false on Render

GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
GROQ_MODEL = os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")

TAVILY_API_KEY = os.environ.get("TAVILY_API_KEY", "")
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "")


def require_cognee_env() -> None:
    """Only cognee mode needs the graph DB; the direct engine runs with nothing."""
    missing = [k for k in ("GRAPH_DATABASE_URL", "GRAPH_DATABASE_PASSWORD") if not os.environ.get(k)]
    if missing:
        raise RuntimeError(f"CONTEXT_ENGINE=cognee needs env vars: {', '.join(missing)}")
