"""Lectura del JSON que la página trae embebido."""

from __future__ import annotations

import json
import re
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Iterator

    from mlscraper.shared.typing import Body, JsonObject

_STATE_MARKER = "_n.ctx.r="
_STREAM_MARKER = '_n.ctx.s["nr"].q('
_LINE_ID_RE = re.compile(r"^\d+:")
# Una cadena entera (se deja como está) o una palabra suelta fuera de las cadenas.
_BAREWORD_RE = re.compile(r'"(?:[^"\\]|\\.)*"|(?<![\w.])[A-Za-z_$@][A-Za-z0-9_$@]*')
_LD_RE = re.compile(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', re.DOTALL)


def text_of(body: Body | None) -> str:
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


def as_list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def as_dict(value: Any) -> JsonObject:
    return value if isinstance(value, dict) else {}


def initial_state(body: Body) -> JsonObject | None:
    """El estado de la página (_n.ctx.r → appProps.pageProps.initialState)."""
    text = text_of(body)
    i = text.find(_STATE_MARKER)
    if i < 0:
        return None
    try:
        root, _ = json.JSONDecoder().raw_decode(text[i + len(_STATE_MARKER) :])
    except ValueError:
        return None
    state = dig(root, "appProps", "pageProps", "initialState")
    return state if isinstance(state, dict) else None


def stream_documents(body: Body) -> Iterator[JsonObject]:
    """Los objetos que la página carga por partes, con llamadas
    `_n.ctx.s["nr"].q("…")`. Cada llamada lleva una o más líneas, con o sin un
    número adelante (`0:{…}`), en una serialización que no es JSON puro: usa
    palabras sueltas para lo indefinido (`u`), lo que no es un número (`NaN`)
    y las referencias a otros objetos (`@3`, `$0`). Acá se leen como null."""
    text = text_of(body)
    decoder = json.JSONDecoder()
    i = 0
    while (i := text.find(_STREAM_MARKER, i)) >= 0:
        i += len(_STREAM_MARKER)
        try:
            literal, _ = decoder.raw_decode(text[i:])
        except ValueError:
            continue
        if not isinstance(literal, str):
            continue
        for raw in literal.split("\n"):
            line = _LINE_ID_RE.sub("", raw.strip(), count=1)
            if not line.startswith("{"):
                continue
            try:
                doc = json.loads(_BAREWORD_RE.sub(_as_json_word, line))
            except ValueError:
                continue
            if isinstance(doc, dict):
                yield doc


def _as_json_word(match: re.Match[str]) -> str:
    word = match.group(0)
    return word if word.startswith('"') or word in ("true", "false", "null") else "null"


def ld_documents(body: Body) -> Iterator[JsonObject]:
    """Los bloques application/ld+json que son un objeto."""
    for match in _LD_RE.finditer(text_of(body)):
        try:
            doc = json.loads(match.group(1))
        except ValueError:
            continue
        if isinstance(doc, dict):
            yield doc
