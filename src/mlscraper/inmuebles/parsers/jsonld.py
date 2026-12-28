"""Parser `jsonld`: los bloques application/ld+json. Trae menos que `state`."""

from __future__ import annotations

import re

from mlscraper.inmuebles import reading
from mlscraper.inmuebles.model import (
    PAGE_SIZE,
    PARSER_JSONLD,
    Listing,
    Location,
    NoDataError,
    Page,
    Paging,
    Price,
    pages_for,
)
from mlscraper.inmuebles.urls import canonical_url, listing_id
from mlscraper.shared.embedded import as_list, dig, ld_documents, text_of

_TOTAL_RE = re.compile(r"(\d[\d.]*) resultados")
_OFFSET_RE = re.compile(r"_Desde_(\d+)")


def _price(offers: object) -> Price | None:
    value = dig(offers, "price")
    if isinstance(value, (int, float)) and not isinstance(value, bool) and value:
        currency = dig(offers, "priceCurrency")
        return Price(amount=value, currency=currency if isinstance(currency, str) else "")
    return None


def _str(value: object) -> str:
    return value if isinstance(value, str) else ""


class JsonLdParser:
    name = PARSER_JSONLD

    def parse_listing_page(self, body: bytes, page_url: str) -> Page:
        page = Page(parser=self.name)
        seen: set[str] = set()
        for doc in ld_documents(body):
            for item in as_list(doc.get("@graph")):
                offers = dig(item, "offers")
                url = canonical_url(_str(dig(offers, "url")))
                lid = listing_id(url)
                if not lid or lid in seen:
                    continue
                seen.add(lid)
                listing = Listing(id=lid, url=url, title=reading.clean(_str(dig(item, "name"))), parser=self.name)
                listing.price = _price(offers)
                listing.location = Location(
                    city=reading.clean(_str(dig(item, "address", "addressLocality"))),
                    state=reading.clean(_str(dig(item, "address", "addressRegion"))),
                )
                image = _str(dig(item, "image"))
                if image.startswith("http"):
                    listing.photos = [image.replace("http://", "https://", 1)]
                page.listings.append(listing)
        if not page.listings:
            raise NoDataError("la página no trae avisos en JSON-LD")
        total = len(page.listings)
        match = _TOTAL_RE.search(text_of(body))
        if match:
            total = max(total, int(reading.number(match.group(1)) or 0))
        page.paging = Paging(total=total, pages=pages_for(total), page=1)
        match = _OFFSET_RE.search(page_url or "")
        if match and int(match.group(1)) >= 1:
            page.paging.page = (int(match.group(1)) - 1) // PAGE_SIZE + 1
        return page

    def parse_detail(self, body: bytes, page_url: str) -> Listing:
        for doc in ld_documents(body):
            sku = doc.get("sku")
            if doc.get("@type") != "Product" or not isinstance(sku, str) or not sku:
                continue
            offers = dig(doc, "offers")
            listing = Listing(id=sku, title=reading.clean(_str(doc.get("name"))), parser=self.name)
            listing.url = canonical_url(_str(dig(offers, "url"))) or canonical_url(page_url)
            listing.price = _price(offers)
            image = _str(doc.get("image"))
            if image.startswith("https://"):
                listing.photos = [image]
            return listing
        raise NoDataError("la página no trae el aviso en JSON-LD")
