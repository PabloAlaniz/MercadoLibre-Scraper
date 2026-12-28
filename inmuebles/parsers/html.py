"""Parser `html`: el marcado de la ficha."""
from __future__ import annotations

import re

from bs4 import BeautifulSoup

from inmuebles import reading
from inmuebles.model import PARSER_HTML, Listing, NoDataError
from inmuebles.parsers._embedded import text_of
from inmuebles.urls import canonical_url, listing_id

_GEO_RE = re.compile(r"center=(-?\d+\.\d+)%2C(-?\d+\.\d+)")


def _text(node) -> str:
    """Texto de un nodo; cada <br> es un salto de línea."""
    if node is None:
        return ""
    for br in node.find_all("br"):
        br.replace_with("\n")
    return node.get_text()


class HtmlParser:
    """Lee título, subtítulo, descripción, tabla de características y
    coordenadas. No lee datos de contacto."""

    name = PARSER_HTML

    def parse_detail(self, body: bytes, page_url: str) -> Listing:
        text = text_of(body)
        soup = BeautifulSoup(text, "html.parser")
        title = reading.clean(_text(soup.find("h1", class_="ui-pdp-title")))
        if not title:
            raise NoDataError("la página no tiene el título de una ficha")
        listing = Listing(title=title, parser=self.name)
        listing.url = canonical_url(page_url)
        listing.id = listing_id(listing.url) or ""
        subtitle = _text(soup.find(class_="ui-pdp-subtitle"))
        listing.property_type, listing.operation = reading.headline(subtitle.split("|")[0])
        listing.description = reading.lines(_text(soup.find(class_="ui-pdp-description__content")))
        specs = []
        for row in soup.find_all("tr"):
            label = "".join(_text(cell) for cell in row.find_all("th"))
            value = "".join(_text(cell) for cell in row.find_all("td"))
            specs.append((label, value))
        reading.apply_specs(listing, specs)
        match = _GEO_RE.search(text)
        if match:
            listing.location.lat, listing.location.lon = float(match.group(1)), float(match.group(2))
        return listing
