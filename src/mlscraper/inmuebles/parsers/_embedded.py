"""Lectura del JSON que la página trae embebido."""
from __future__ import annotations

import json
import re
from collections.abc import Iterator
from typing import Any

_STATE_MARKER = "_n.ctx.r="
_LD_RE = re.compile(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', re.DOTALL)


def text_of(body) -> str:
    if isinstance(body, bytes):
        return body.decode("utf-8", errors="replace")
    return body or ""


def dig(obj: Any, *keys: str) -> Any:
    """obj[k1][k2]…, o None si algún nivel falta o no es un dict."""
    for key in keys:
        if not isinstance(obj, dict):
            return None
        obj = obj.get(key)
    return obj


def as_list(value: Any) -> list:
    return value if isinstance(value, list) else []


def initial_state(body) -> dict | None:
    """El estado de la página (_n.ctx.r → appProps.pageProps.initialState)."""
    text = text_of(body)
    i = text.find(_STATE_MARKER)
    if i < 0:
        return None
    try:
        root, _ = json.JSONDecoder().raw_decode(text[i + len(_STATE_MARKER):])
    except ValueError:
        return None
    state = dig(root, "appProps", "pageProps", "initialState")
    return state if isinstance(state, dict) else None


def ld_documents(body) -> Iterator[dict]:
    """Los bloques application/ld+json que son un objeto."""
    for match in _LD_RE.finditer(text_of(body)):
        try:
            doc = json.loads(match.group(1))
        except ValueError:
            continue
        if isinstance(doc, dict):
            yield doc
