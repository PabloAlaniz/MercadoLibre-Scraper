"""CLI de inmuebles: busca avisos y los imprime como JSON, uno por línea.

    ml-inmuebles --operation alquiler --type departamentos \\
        --location capital-federal/palermo --rooms 2 --pages 2
    ml-inmuebles --detail MLA2293165695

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
from mlscraper.application.services.saved_searches import property_search
from mlscraper.bootstrap import PropertyServices, create_property_services
from mlscraper.inmuebles import BlockedError, Count, InmueblesError, Listing, PriceRange, Query
from mlscraper.interfaces.cli.history import add_save_argument, save_run
from mlscraper.interfaces.cli.pace_args import EXIT_BLOCKED, EXIT_ERROR, add_pace_arguments, fail, pace_of, report_stop, warn

if TYPE_CHECKING:
    from collections.abc import Sequence


def count(text: str) -> Count:
    """ "2" es exactamente 2; "3+" es 3 o más."""
    return Count(min=int(text[:-1])) if text.endswith("+") else Count(exact=int(text))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Avisos de inmuebles de MercadoLibre Argentina.")
    parser.add_argument("--detail", metavar="ID_O_URL", help="leer la ficha de un aviso y terminar")
    parser.add_argument("--operation", default="alquiler", help="venta | alquiler | alquiler-temporario")
    types = "departamentos, casas, ph, terrenos-lotes, oficinas, quintas"
    parser.add_argument("--type", default="", dest="property_type", help=types)
    parser.add_argument("--location", default="", help="ruta del sitio, p. ej. capital-federal/palermo")
    parser.add_argument("--rooms", type=count, help="ambientes: 2 (exacto) o 3+ (3 o más)")
    parser.add_argument("--bedrooms", type=count, help="dormitorios: 1 (exacto) o 2+ (2 o más)")
    parser.add_argument("--price-min", type=int, default=0)
    parser.add_argument("--price-max", type=int, default=0)
    parser.add_argument("--currency", default="", help="ARS | USD")
    parser.add_argument("--sort", default="price_asc", help="relevance | price_asc | price_desc")
    parser.add_argument("--pages", type=int, default=1, help="páginas a traer (48 avisos cada una)")
    add_save_argument(parser)
    add_pace_arguments(parser)
    return parser


def _query(args: argparse.Namespace) -> Query:
    price = PriceRange(min=args.price_min, max=args.price_max, currency=args.currency) if args.price_max else None
    return Query(
        operation=args.operation,
        property_type=args.property_type,
        location=args.location,
        rooms=args.rooms,
        bedrooms=args.bedrooms,
        price=price,
        sort=args.sort,
    )


def _search(services: PropertyServices, args: argparse.Namespace) -> tuple[list[Listing], int]:
    """Los avisos de la búsqueda y el código de salida: 0 si está completa."""
    result = services.search_properties.execute(_query(args), max_pages=args.pages)
    return result.listings, report_stop(result.stopped, result.pages)


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.price_min and not args.price_max:
        parser.error("--price-min necesita --price-max: el sitio filtra por rango")
    stopped = 0
    try:
        services = create_property_services(pace=pace_of(args), notify=warn, warm_up=not args.no_warm_up)
        if args.detail:
            listings = [services.get_property_detail.execute(args.detail)]
        else:
            listings, stopped = _search(services, args)
    except BlockedError as error:
        fail(error)
        return EXIT_BLOCKED
    except (InmueblesError, PageFetchError, ValueError) as error:
        fail(error)
        return EXIT_ERROR
    for listing in listings:
        print(json.dumps(listing.to_dict(), ensure_ascii=False))
    if args.save and not args.detail and not save_run(property_search(_query(args), args.pages), listings, complete=not stopped):
        return EXIT_ERROR
    return stopped


if __name__ == "__main__":
    sys.exit(main())
