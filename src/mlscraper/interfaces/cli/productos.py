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

from mlscraper.application.ports import PageFetchError
from mlscraper.application.services.product_rows import product_rows
from mlscraper.application.use_cases.search_products import STOPPED_BLOCKED, STOPPED_PAGE_CAP
from mlscraper.bootstrap import create_product_services
from mlscraper.interfaces.cli.pace_args import EXIT_BLOCKED, EXIT_ERROR, add_pace_arguments, fail, pace_of, warn
from mlscraper.productos import BlockedError, Query, ScraperError
from mlscraper.productos.urls import slug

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
    add_pace_arguments(parser)
    return parser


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
            query = Query(text=args.text, vertical=args.vertical, condition=args.condition, sort=args.sort)
            result = services.search_products.execute(query, max_pages=args.pages, max_items=args.limit)
            products = result.products
            if result.stopped == STOPPED_BLOCKED:
                incomplete = True
                warn(f"el sitio bloqueó la búsqueda: quedó incompleta, con {result.pages} páginas leídas")
            elif result.stopped == STOPPED_PAGE_CAP:
                warn(f"el perfil de ritmo corta en {result.pages} páginas por corrida; quedan más")
            if args.csv and products:
                services.exporter.export(product_rows(products), slug(args.text))
    except BlockedError as error:
        fail(error)
        return EXIT_BLOCKED
    except (ScraperError, PageFetchError, ValueError) as error:
        fail(error)
        return EXIT_ERROR
    for product in products:
        print(json.dumps(product.to_dict(), ensure_ascii=False))
    return EXIT_BLOCKED if incomplete else 0


if __name__ == "__main__":
    sys.exit(main())
