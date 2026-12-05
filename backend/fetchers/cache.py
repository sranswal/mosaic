"""Disk cache: cache/{source}/{handle}.json. Read-if-present, write-on-fetch."""

import json
import re
from typing import Callable

from config import CACHE_DIR


def _safe(handle: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]", "_", handle)[:120]


def cached(source: str, handle: str, fetch: Callable[[], dict], refresh: bool = False) -> dict:
    path = CACHE_DIR / source / f"{_safe(handle)}.json"
    if path.exists() and not refresh:
        return json.loads(path.read_text())
    try:
        data = fetch()
    except Exception as e:  # noqa: BLE001 — fetchers never raise; demo runs on conference wifi
        data = {"available": False, "reason": f"{type(e).__name__}: {e}"}
    # only persist successes so a transient failure doesn't poison the cache
    if data.get("available", True):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2))
    return data
