"""CLI de productos y vehículos: busca y imprime los resultados como JSON, uno por línea.

    ml-productos "notebook gamer" --condition usado --sort price_asc --pages 2
    ml-productos "toyota corolla" --vertical autos --csv
    ml-productos --detail https://auto.mercadolibre.com.ar/MLA-2446960783-toyota-corolla-_JM

Entre pedidos espera como lo haría una persona y, si el sitio bloquea, espera
más y reintenta (--pace, --min-delay, --max-delay, --max-retries,
--block-wait). Sale con 0 si leyó todo, 1 ante un error y 3 si el sitio
bloqueó y la búsqueda quedó incompleta (imprime lo que llegó a leer).
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import TYPE_CHECKING

from mlscraper.application.ports import ExportError, PageFetchError
from mlscraper.application.services.product_rows import product_rows
from mlscraper.bootstrap import ProductServices, create_product_services
from mlscraper.interfaces.cli.history import add_save_argument, save_run
from mlscraper.interfaces.cli.pace_args import EXIT_BLOCKED, EXIT_ERROR, add_pace_arguments, fail, pace_of, report_stop, warn
from mlscraper.productos import BlockedError, Product, Query, ScraperError
from mlscraper.productos.urls import search_url, slug
from mlscraper.shared.history import SavedSearch

if TYPE_CHECKING:
    from collections.abc import Sequence


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Productos y vehículos de MercadoLibre Argentina.")
    parser.add_argument("text", nargs="?", default="", help='lo que se busca, p. ej. "notebook gamer"')
    parser.add_argument("--detail", metavar="ID_O_URL", help="leer la ficha de un producto y terminar")
    parser.add_argument("--vertical", default="productos", help="productos | autos")
    parser.add_argument("--condition", default="", help="nuevo | usado")
    parser.add_argument("--sort", default="", help="relevance | price_asc | price_desc")
    parser.add_argument("--pages", type=int, default=1, help="páginas a traer (48 resultados cada una)")
    parser.add_argument("--limit", type=int, default=0, help="cortar al llegar a esta cantidad de resultados")
    parser.add_argument("--csv", action="store_true", help="además, guardar los resultados en data/<búsqueda>.csv")
    add_save_argument(parser)
    add_pace_arguments(parser)
    return parser


def _query(args: argparse.Namespace) -> Query:
    return Query(text=args.text, vertical=args.vertical, condition=args.condition, sort=args.sort)


def _search(services: ProductServices, args: argparse.Namespace) -> tuple[list[Product], bool]:
    """Los productos de la búsqueda y si quedó incompleta por un bloqueo."""
    result = services.search_products.execute(_query(args), max_pages=args.pages, max_items=args.limit)
    return result.products, report_stop(result.stopped, result.pages)


def _saved_search(args: argparse.Namespace) -> SavedSearch:
    query = _query(args)
    label = " ".join(part for part in (query.text.strip(), query.condition) if part)
    return SavedSearch(key=search_url(query, 1), vertical=query.vertical, label=label)


def _keep(services: ProductServices, args: argparse.Namespace, products: list[Product], *, complete: bool) -> bool:
    """Exporta y guarda lo que se haya pedido. Devuelve False si algo falló."""
    ok = True
    if args.csv and products:
        ok = _export(services, products, slug(args.text))
    if args.save:
        ok = save_run(_saved_search(args), products, complete=complete) and ok
    return ok


def _export(services: ProductServices, products: list[Product], name: str) -> bool:
    try:
        services.exporter.export(product_rows(products), name)
    except ExportError as error:
        fail(error)
        return False
    return True


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not args.detail and not args.text.strip():
        fail(ValueError("falta el texto de la búsqueda (o --detail)"))
        return EXIT_ERROR
    incomplete = False
    try:
        services = create_product_services(pace=pace_of(args), notify=warn, warm_up=not args.no_warm_up)
        if args.detail:
            products = [services.get_product_detail.execute(args.detail)]
        else:
            products, incomplete = _search(services, args)
    except BlockedError as error:
        fail(error)
        return EXIT_BLOCKED
    except (ScraperError, PageFetchError, ValueError) as error:
        fail(error)
        return EXIT_ERROR
    for product in products:
        print(json.dumps(product.to_dict(), ensure_ascii=False))
    if not args.detail and not _keep(services, args, products, complete=not incomplete):
        return EXIT_ERROR
    return EXIT_BLOCKED if incomplete else 0


if __name__ == "__main__":
    sys.exit(main())
