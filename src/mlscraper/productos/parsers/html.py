"""Parser del HTML de la ficha: el último recurso."""

from __future__ import annotations

from bs4 import BeautifulSoup, Tag

from mlscraper.productos import reading
from mlscraper.productos.model import PARSER_HTML, Product
from mlscraper.productos.urls import canonical_url, ids_from_url
from mlscraper.shared.embedded import text_of
from mlscraper.shared.errors import NoDataError
from mlscraper.shared.records import Price


def _attr(node: Tag | None, name: str) -> str:
    """Valor de un atributo, o "" si falta."""
    value = node.get(name) if node is not None else None
    return value if isinstance(value, str) else ""


class HtmlParser:
    """Lee lo que la ficha muestra: título, precio, condición, descripción y
    la tabla de características. No lee fotos, vendedor ni opiniones."""

    name = PARSER_HTML

    def parse_detail(self, body: bytes, page_url: str) -> Product:
        soup = BeautifulSoup(text_of(body), "html.parser")
        title = soup.select_one("h1.ui-pdp-title")
        if title is None:
            raise NoDataError("la página no muestra una ficha")
        product = Product(parser=self.name, title=reading.clean(title.get_text(" ")))
        product.url = canonical_url(_attr(soup.select_one('link[rel="canonical"]'), "href")) or canonical_url(page_url)
        product.id, product.product_id = ids_from_url(product.url)
        product.id = product.id or product.product_id
        if not product.id:
            raise NoDataError("la ficha no dice de qué producto es")
        amount = soup.select_one('meta[itemprop="price"]')
        symbol = soup.select_one(".ui-pdp-price__second-line .andes-money-amount__currency-symbol")
        try:
            number = float(_attr(amount, "content")) if amount else None
        except ValueError:
            number = None
        if number is not None:
            product.price = Price(
                amount=int(number) if number.is_integer() else number,
                currency=reading.currency(symbol.get_text() if symbol else ""),
            )
        subtitle = soup.select_one(".ui-pdp-subtitle")
        parts = [p for chunk in (subtitle.get_text(" ") if subtitle else "").split("·")[:1] for p in chunk.split("|")]
        product.condition = reading.condition(parts[0]) if parts else ""
        description = soup.select_one(".ui-pdp-description__content")
        product.description = reading.lines(description.get_text("\n")) if description else ""
        attributes: dict[str, str] = {}
        for row in soup.select(".andes-table__row"):
            label, value = row.select_one("th"), row.select_one("td")
            if label and value:
                attributes.setdefault(label.get_text(" "), value.get_text(" "))
        reading.apply_attributes(product, attributes)
        if product.year is None and product.km is None:
            reading.apply_year_km(product, parts)
        return product
