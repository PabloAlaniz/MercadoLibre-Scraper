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

from mlscraper.application.use_cases.search_properties import STOPPED_BLOCKED, STOPPED_PAGE_CAP
from mlscraper.bootstrap import create_property_services
from mlscraper.domain.ports import PageFetchError
from mlscraper.inmuebles import (
    DEFAULT_PACE,
    BlockedError,
    Count,
    InmueblesError,
    PriceRange,
    Query,
    pace_profile,
    pace_profiles,
)

EXIT_BLOCKED = 3


def count(text: str) -> Count:
    """"2" es exactamente 2; "3+" es 3 o más."""
    return Count(min=int(text[:-1])) if text.endswith("+") else Count(exact=int(text))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Avisos de inmuebles de MercadoLibre Argentina.")
    parser.add_argument("--detail", metavar="ID_O_URL", help="leer la ficha de un aviso y terminar")
    parser.add_argument("--operation", default="alquiler", help="venta | alquiler | alquiler-temporario")
    parser.add_argument("--type", default="", dest="property_type", help="departamentos, casas, ph, terrenos-lotes, oficinas")
    parser.add_argument("--location", default="", help="ruta del sitio, p. ej. capital-federal/palermo")
    parser.add_argument("--rooms", type=count, help="ambientes: 2 (exacto) o 3+ (3 o más)")
    parser.add_argument("--bedrooms", type=count, help="dormitorios: 1 (exacto) o 2+ (2 o más)")
    parser.add_argument("--price-min", type=int, default=0)
    parser.add_argument("--price-max", type=int, default=0)
    parser.add_argument("--currency", default="", help="ARS | USD")
    parser.add_argument("--sort", default="price_asc", help="relevance | price_asc | price_desc")
    parser.add_argument("--pages", type=int, default=1, help="páginas a traer (48 avisos cada una)")
    pace = parser.add_argument_group("ritmo", "cuánto esperar entre pedidos y qué hacer si el sitio bloquea")
    pace.add_argument("--pace", default=DEFAULT_PACE, help=f"perfil: {' | '.join(pace_profiles())} (por defecto, {DEFAULT_PACE})")
    pace.add_argument("--min-delay", type=float, metavar="S", help="pausa mínima entre pedidos, en segundos")
    pace.add_argument("--max-delay", type=float, metavar="S", help="pausa máxima entre pedidos, en segundos")
    pace.add_argument("--max-retries", type=int, metavar="N", help="reintentos de una página bloqueada")
    pace.add_argument("--block-wait", type=float, metavar="S", help="espera antes del primer reintento, en segundos")
    pace.add_argument("--no-warm-up", action="store_true", help="no visitar la portada antes del primer pedido")
    return parser


def pace_of(args):
    """El perfil elegido, con los valores sueltos que se hayan pasado."""
    changes = {
        name: value
        for name, value in [
            ("min_delay", args.min_delay), ("max_delay", args.max_delay),
            ("max_retries", args.max_retries), ("block_wait", args.block_wait),
        ]
        if value is not None
    }
    return pace_profile(args.pace, **changes)


def warn(message: str) -> None:
    print(f"aviso: {message}", file=sys.stderr, flush=True)


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    incomplete = False
    try:
        services = create_property_services(pace=pace_of(args), notify=warn, warm_up=not args.no_warm_up)
        if args.detail:
            listings = [services.get_property_detail.execute(args.detail)]
        else:
            price = None
            if args.price_max:
                price = PriceRange(min=args.price_min, max=args.price_max, currency=args.currency)
            query = Query(
                operation=args.operation, property_type=args.property_type, location=args.location,
                rooms=args.rooms, bedrooms=args.bedrooms, price=price, sort=args.sort,
            )
            result = services.search_properties.execute(query, max_pages=args.pages)
            listings = result.listings
            if result.stopped == STOPPED_BLOCKED:
                incomplete = True
                warn(f"el sitio bloqueó la búsqueda: quedó incompleta, con {result.pages} páginas leídas")
            elif result.stopped == STOPPED_PAGE_CAP:
                warn(f"el perfil de ritmo corta en {result.pages} páginas por corrida; quedan más")
    except BlockedError as error:
        print(f"error: {error}", file=sys.stderr)
        return EXIT_BLOCKED
    except (InmueblesError, PageFetchError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    for listing in listings:
        print(json.dumps(listing.to_dict(), ensure_ascii=False))
    return EXIT_BLOCKED if incomplete else 0


if __name__ == "__main__":
    sys.exit(main())
