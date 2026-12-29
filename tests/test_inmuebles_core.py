"""Reglas de lectura, cadenas y casos de uso de inmuebles (sin red)."""

import pytest

from mlscraper.application.services.paced_fetcher import PacedFetcher
from mlscraper.application.use_cases.get_property_detail import GetPropertyDetailUseCase
from mlscraper.application.use_cases.search_properties import (
    STOPPED_BLOCKED,
    STOPPED_PAGE_CAP,
    SearchPropertiesUseCase,
    SearchResult,
)
from mlscraper.inmuebles import (
    BlockedError,
    DetailChain,
    Features,
    InvalidPaceError,
    Listing,
    ListingChain,
    Location,
    NoDataError,
    NotListingError,
    Pace,
    Page,
    Paging,
    Price,
    Query,
    canonical_url,
    pace_profile,
    reading,
)


class FakeListingParser:
    def __init__(self, name, page=None, error=None):
        self.name, self.page, self.error = name, page, error

    def parse_listing_page(self, body, page_url):
        if self.error:
            raise self.error
        return self.page


class FakeDetailParser:
    def __init__(self, name, listing=None, error=None):
        self.name, self.listing, self.error = name, listing, error

    def parse_detail(self, body, page_url):
        if self.error:
            raise self.error
        return self.listing


def one_page(parser):
    return Page(listings=[Listing(id="MLA1000001")], parser=parser)


def test_listing_chain_falls_back():
    chain = ListingChain(
        [
            FakeListingParser("a", error=NoDataError()),
            FakeListingParser("b", one_page("b")),
            FakeListingParser("c", one_page("c")),
        ]
    )
    page = chain.parse_listing_page(b"", "")
    assert (page.parser, page.fallback, len(page.listings)) == ("b", True, 1)


def test_listing_chain_first_is_not_fallback():
    chain = ListingChain([FakeListingParser("b", one_page("b")), FakeListingParser("a", error=NoDataError())])
    page = chain.parse_listing_page(b"", "")
    assert not page.fallback and "fallback" not in page.to_dict()


def test_listing_chain_without_data():
    chain = ListingChain([FakeListingParser("a", error=NoDataError()), FakeListingParser("b", error=RuntimeError("roto"))])
    with pytest.raises(NoDataError):
        chain.parse_listing_page(b"", "")
    with pytest.raises(NoDataError):
        ListingChain([]).parse_listing_page(b"", "")


def test_listing_chain_empty_search_is_an_answer():
    chain = ListingChain([FakeListingParser("a", Page(parser="a")), FakeListingParser("b", one_page("b"))])
    page = chain.parse_listing_page(b"", "")
    assert (page.parser, page.listings) == ("a", [])


def test_detail_chain_completes_missing_fields():
    chain = DetailChain(
        [
            FakeDetailParser("a", error=NoDataError()),
            FakeDetailParser(
                "b",
                Listing(
                    id="MLA1000001",
                    title="B",
                    parser="b",
                    features=Features(rooms=3, age_years=0),
                    location=Location(city="Capital Federal"),
                ),
            ),
            FakeDetailParser(
                "c",
                Listing(
                    id="MLA9999999",
                    title="C",
                    seller="Inmobiliaria",
                    parser="c",
                    price=Price(100, "USD"),
                    photos=["https://http2.mlstatic.com/x.webp"],
                    features=Features(rooms=1, bathrooms=1, age_years=30, other={"Disposición": "Frente"}),
                    location=Location(city="Otra", neighborhood="Palermo"),
                ),
            ),
        ]
    )
    got = chain.parse_detail(b"", "")
    assert (got.id, got.title, got.parser, got.fallback) == ("MLA1000001", "B", "b", True)
    assert got.seller == "Inmobiliaria" and got.price == Price(100, "USD") and len(got.photos) == 1
    # Cero es un dato: no lo pisa el parser siguiente.
    assert (got.features.rooms, got.features.bathrooms, got.features.age_years) == (3, 1, 0)
    assert got.features.other == {"Disposición": "Frente"}
    assert (got.location.city, got.location.neighborhood) == ("Capital Federal", "Palermo")
    with pytest.raises(NoDataError):
        DetailChain([FakeDetailParser("a", error=NoDataError())]).parse_detail(b"", "")


@pytest.mark.parametrize(
    ("text", "want"), [("1.200", 1200), ("45,5 m²", 45.5), ("U$S 1.250.000", 1250000), ("0", 0), ("", None), ("A estrenar", None)]
)
def test_number(text, want):
    assert reading.number(text) == want


@pytest.mark.parametrize(
    ("text", "want"),
    [
        ("Departamento en alquiler", ("departamentos", "alquiler")),
        ("Casa en Venta", ("casas", "venta")),
        ("PH en alquiler temporario", ("ph", "alquiler-temporario")),
        ("  Terreno   en venta ", ("terrenos-lotes", "venta")),
        ("Galpón en alquiler", ("galpón", "alquiler")),
        ("Oficina", ("oficinas", "")),
        ("Quinta en alquiler temporario", ("quintas", "alquiler-temporario")),
        ("", ("", "")),
    ],
)
def test_headline(text, want):
    assert reading.headline(text) == want


def test_locations_rules():
    assert reading.card_location("Av. Santa Fe 3000, Piso 2, Palermo, Capital Federal").to_dict() == {
        "address": "Av. Santa Fe 3000, Piso 2",
        "neighborhood": "Palermo",
        "city": "Capital Federal",
        "text": "Av. Santa Fe 3000, Piso 2, Palermo, Capital Federal",
    }
    assert reading.card_location("Palermo, Capital Federal").address == ""
    assert reading.card_location("").to_dict() == {}
    tigre = reading.detail_location("Tigre, Bs.As. G.B.A. Norte")
    assert (tigre.city, tigre.state, tigre.neighborhood) == ("Tigre", "Bs.As. G.B.A. Norte", "")


def test_card_attributes_and_specs():
    features = Features()
    for text in ["3 ambs.", "2 dorms.", "1 baño", "1 cochera", "62,5 m² cubiertos", "1.200 m² totales", "Apto crédito"]:
        reading.card_attribute(features, text)
    assert features.to_dict() == {
        "total_area_m2": 1200,
        "covered_area_m2": 62.5,
        "rooms": 3,
        "bedrooms": 2,
        "bathrooms": 1,
        "parking_spaces": 1,
    }
    listing = Listing()
    reading.apply_specs(
        listing,
        [
            ("Superficie total", "80 m²"),
            ("Antigüedad", "A estrenar"),
            ("Expensas", "150 USD"),
            ("Pileta", "Sí"),
            ("Ascensor", "Sí"),
            ("Terraza", "No"),
            ("Disposición", "Frente"),
            ("Baños", "Consultar"),
            ("", "x"),
            ("Cocheras", ""),
        ],
    )
    other = {"Disposición": "Frente", "Baños": "Consultar"}
    assert listing.features.to_dict() == {"total_area_m2": 80, "age_years": 0, "other": other}
    assert listing.expenses == Price(150, "USD") and listing.amenities == ["Ascensor", "Pileta"]
    assert reading.lines("  uno \u00a0 dos \n\n tres\n") == "uno dos\ntres"


def test_canonical_url():
    assert (
        canonical_url("departamento.mercadolibre.com.ar/MLA-2293165695-x-_JM#a")
        == "https://departamento.mercadolibre.com.ar/MLA-2293165695-x-_JM"
    )
    assert canonical_url("https://ejemplo.test/MLA-2293165695-x-_JM") == "" and canonical_url("") == ""


class FakeFetcher:
    def __init__(self):
        self.urls = []

    def fetch(self, url):
        self.urls.append(url)
        return url.encode()


class FakeReader:
    """Tres páginas de dos avisos; el segundo de cada una se repite en la siguiente."""

    def parse_listing_page(self, body, page_url):
        n = 1 if "_Desde_" not in page_url else (int(page_url.split("_Desde_")[1].split("_")[0]) - 1) // 48 + 1
        listings = [Listing(id=f"MLA100000{n}"), Listing(id=f"MLA100000{n + 1}")]
        return Page(listings=listings, paging=Paging(total=6, pages=3, page=n))

    def parse_detail(self, body, page_url):
        return Listing(id="MLA2293165695", url=body.decode())


QUERY = Query(operation="alquiler", location="capital-federal/palermo")


def test_search_properties_walks_pages():
    fetcher = FakeFetcher()
    use_case = SearchPropertiesUseCase(fetcher, FakeReader())
    result = use_case.execute(QUERY, max_pages=2)
    assert [item.id for item in result.listings] == ["MLA1000001", "MLA1000002", "MLA1000003"]
    assert (result.pages, result.complete, result.stopped) == (2, True, "")
    assert len(fetcher.urls) == 2 and "_Desde_49" in fetcher.urls[1]
    # No pide más páginas que las que tiene la búsqueda.
    fetcher.urls.clear()
    result = use_case.execute(QUERY, max_pages=10)
    assert len(result.listings) == 4 and len(fetcher.urls) == 3 and result.complete
    with pytest.raises(ValueError, match="max_pages"):
        use_case.execute(QUERY, max_pages=0)
    with pytest.raises(ValueError, match="page_cap"):
        SearchPropertiesUseCase(fetcher, FakeReader(), page_cap=-1)


def test_search_properties_page_cap():
    """El tope por corrida corta antes de lo pedido y lo dice."""
    fetcher = FakeFetcher()
    result = SearchPropertiesUseCase(fetcher, FakeReader(), page_cap=2).execute(QUERY, max_pages=3)
    assert (len(fetcher.urls), result.pages, result.complete, result.stopped) == (2, 2, False, STOPPED_PAGE_CAP)
    # Si se pidió menos que el tope, no hay nada que avisar.
    result = SearchPropertiesUseCase(FakeFetcher(), FakeReader(), page_cap=2).execute(QUERY, max_pages=1)
    assert (result.pages, result.complete, result.stopped) == (1, True, "")


class BlockingFetcher:
    """Responde, salvo los pedidos cuyo número (desde 1) está en `blocked`."""

    def __init__(self, blocked=()):
        self.blocked, self.urls = set(blocked), []

    def fetch(self, url):
        self.urls.append(url)
        if len(self.urls) in self.blocked:
            raise BlockedError("verificación")
        return url.encode()


def test_search_properties_keeps_what_it_read_when_blocked():
    fetcher = BlockingFetcher(blocked={2})
    result = SearchPropertiesUseCase(fetcher, FakeReader()).execute(QUERY, max_pages=3)
    assert [item.id for item in result.listings] == ["MLA1000001", "MLA1000002"]
    assert (result.pages, result.complete, result.stopped) == (1, False, STOPPED_BLOCKED)


PACE = Pace(
    min_delay=4,
    max_delay=9,
    rest_every=3,
    rest_min=30,
    rest_max=60,
    max_retries=2,
    block_wait=300,
    block_backoff=3,
    max_block_wait=3600,
    slowdown=2,
)


def paced(fetcher, pace=PACE, **kwargs):
    waits, notes = [], []
    return PacedFetcher(fetcher, pace, sleep=waits.append, rnd=lambda: 0.0, notify=notes.append, **kwargs), waits, notes


def test_paced_fetcher_waits_between_requests():
    inner = BlockingFetcher()
    fetcher, waits, notes = paced(inner)
    for n in range(5):
        assert fetcher.fetch(f"u{n}") == f"u{n}".encode()
    # Antes del primero no espera; cada 3 pedidos, un descanso.
    assert waits == [4, 4, 30, 4] and notes == [] and fetcher.requests == 5 and not fetcher.blocked


def test_paced_fetcher_retries_when_blocked():
    inner = BlockingFetcher(blocked={2, 3})
    fetcher, waits, notes = paced(inner)
    assert fetcher.fetch("a") == b"a"
    assert fetcher.fetch("b") == b"b"
    # Pausa normal, y dos esperas crecientes antes de volver a pedir la misma página.
    assert waits == [4, 300, 900] and inner.urls == ["a", "b", "b", "b"]
    assert len(notes) == 2 and "1 de 2" in notes[0] and "300 s" in notes[0]
    # Después de un bloqueo, el resto de la corrida va al doble.
    assert fetcher.fetch("c") == b"c" and waits[-1] == 8 and fetcher.blocked


def test_paced_fetcher_gives_up():
    inner = BlockingFetcher(blocked={1, 2, 3, 4})
    fetcher, waits, _ = paced(inner)
    with pytest.raises(BlockedError):
        fetcher.fetch("a")
    assert waits == [300, 900] and len(inner.urls) == 3
    # Sin reintentos (perfil off) no espera nunca.
    fetcher, waits, _ = paced(BlockingFetcher(blocked={2}), pace=pace_profile("off"))
    assert fetcher.fetch("a") == b"a"
    with pytest.raises(BlockedError):
        fetcher.fetch("b")
    assert waits == []


def test_paced_fetcher_warm_up():
    inner = BlockingFetcher()
    fetcher, waits, _ = paced(inner, warm_up_url="home")
    assert fetcher.fetch("a") == b"a" and fetcher.fetch("b") == b"b"
    # La portada se visita una sola vez y cuenta como un pedido más.
    assert inner.urls == ["home", "a", "b"] and waits == [4, 4]


def test_paced_search_end_to_end():
    """El caso de uso con el envoltorio: un bloqueo se supera y la búsqueda termina completa."""
    fetcher, waits, notes = paced(BlockingFetcher(blocked={2}))
    result = SearchPropertiesUseCase(fetcher, FakeReader()).execute(QUERY, max_pages=3)
    assert (result.pages, result.complete, len(result.listings)) == (3, True, 4)
    # Van tres pedidos (uno bloqueado): toca descanso, y al doble por el bloqueo.
    assert waits == [4, 300, 60] and len(notes) == 1


def test_pace_profiles_and_changes():
    assert pace_profile("normal").min_delay == 4 and pace_profile("off") == Pace()
    assert pace_profile("normal", min_delay=1, max_delay=2).delay(1, blocked=False, rnd=0.5) == 1.5
    bad_paces = [
        lambda: pace_profile("turbo"),
        lambda: pace_profile("normal", max_delay=1),
        lambda: PacedFetcher(None, Pace(max_retries=1)),
    ]
    for bad in bad_paces:
        with pytest.raises(InvalidPaceError):
            bad()


def test_get_property_detail_accepts_id_or_url():
    fetcher = FakeFetcher()
    use_case = GetPropertyDetailUseCase(fetcher, FakeReader())
    assert use_case.execute("MLA2293165695").url == "https://inmueble.mercadolibre.com.ar/MLA-2293165695-_JM"
    url = "https://departamento.mercadolibre.com.ar/MLA-2293165695-x-_JM"
    assert use_case.execute(url).url == url
    for bad in ["", "123", "https://inmuebles.mercadolibre.com.ar/alquiler/", "https://ejemplo.test/MLA-2293165695-x-_JM"]:
        with pytest.raises(NotListingError):
            use_case.execute(bad)


def http_response(status=200, url=""):
    """Una respuesta de requests de verdad, sin red."""
    import requests

    response = requests.Response()
    response.status_code, response.url, response._content = status, url, b"<html>"
    return response


class FakeSession:
    def __init__(self, status=200, final_url=""):
        self.status, self.final_url, self.calls = status, final_url, []

    def get(self, url, headers=None, timeout=None):
        self.calls.append((url, headers, timeout))
        return http_response(self.status, self.final_url or url)


def test_requests_page_fetcher():
    from mlscraper.infrastructure.adapters.requests_page_fetcher import RequestsPageFetcher

    session = FakeSession()
    fetcher = RequestsPageFetcher(session=session, timeout=5)
    assert fetcher.fetch("https://inmuebles.mercadolibre.com.ar/alquiler/") == b"<html>"
    url, headers, timeout = session.calls[0]
    assert url.endswith("/alquiler/") and timeout == 5 and "User-Agent" in headers and "Referer" not in headers
    # El pedido siguiente lleva la página anterior como Referer, en la misma sesión.
    fetcher.fetch("https://inmuebles.mercadolibre.com.ar/alquiler/_Desde_49_NoIndex_True")
    assert session.calls[1][1]["Referer"] == "https://inmuebles.mercadolibre.com.ar/alquiler/"
    # Una redirección a la página de verificación es un bloqueo, no una página sin datos.
    wall = "https://www.mercadolibre.com.ar/captcha/wall/web-risk-verification?go_url=x"
    with pytest.raises(BlockedError):
        RequestsPageFetcher(session=FakeSession(final_url=wall)).fetch("https://inmuebles.mercadolibre.com.ar/alquiler/")


def test_fetch_failure_is_a_page_fetch_error():
    import requests

    from mlscraper.application.ports import PageFetchError
    from mlscraper.infrastructure.adapters.requests_page_fetcher import RequestsPageFetcher

    class BrokenSession:
        def get(self, url, **kwargs):
            raise requests.ConnectionError("sin red")

    with pytest.raises(PageFetchError, match="sin red"):
        RequestsPageFetcher(session=BrokenSession()).fetch("https://inmuebles.mercadolibre.com.ar/alquiler/")


def test_composition_root_shares_reader_and_fetcher():
    from mlscraper import bootstrap as properties_container

    services = properties_container.create_property_services()
    assert services.search_properties.reader is services.get_property_detail.reader
    # Por defecto: perfil normal, y el mismo fetcher para todo.
    fetcher = services.search_properties.fetcher
    assert fetcher is services.get_property_detail.fetcher and fetcher.pace == pace_profile("normal")
    cautious = properties_container.create_property_services(pace=pace_profile("cauto"), warm_up=False)
    assert cautious.search_properties.page_cap == 20


class CliSearch:
    """Una búsqueda de mentira: anota lo que le piden y devuelve un aviso."""

    def __init__(self, seen):
        self.seen, self.stopped = seen, ""

    def execute(self, query, max_pages=1):
        self.seen["query"], self.seen["pages"] = query, max_pages
        return SearchResult(
            listings=[Listing(id="MLA1000001", title="Depto")], pages=1, complete=not self.stopped, stopped=self.stopped
        )


class CliDetail:
    def __init__(self):
        self.error = NotListingError("no es un aviso")

    def execute(self, id_or_url):
        raise self.error


@pytest.fixture
def cli(monkeypatch):
    """El comando de inmuebles con servicios de mentira: (main, lo que vio, búsqueda, ficha)."""
    from mlscraper import bootstrap as properties_container
    from mlscraper.interfaces.cli import inmuebles as cli_inmuebles

    seen = {}
    search, detail = CliSearch(seen), CliDetail()

    def fake_services(pace=None, notify=None, warm_up=True):
        seen["pace"], seen["warm_up"] = pace, warm_up
        return properties_container.PropertyServices(search, detail)

    monkeypatch.setattr(cli_inmuebles, "create_property_services", fake_services)
    return cli_inmuebles.main, seen, search, detail


def test_cli_turns_arguments_into_a_query_and_prints_listings(cli, capsys):
    main, seen, _, _ = cli
    args = ["--operation", "venta", "--rooms", "3+", "--bedrooms", "2", "--price-max", "90000", "--pages", "2"]
    assert main(args) == 0
    assert capsys.readouterr().out.strip() == '{"id": "MLA1000001", "title": "Depto", "development": false}'
    query = seen["query"]
    assert (query.rooms.min, query.bedrooms.exact, query.price.max, seen["pages"]) == (3, 2, 90000, 2)


def test_cli_says_when_the_detail_is_not_a_listing(cli, capsys):
    main, _, _, _ = cli
    assert main(["--detail", "x"]) == 1
    assert "no es un aviso" in capsys.readouterr().err


def test_cli_pace_defaults_to_normal_and_takes_overrides(cli, capsys):
    main, seen, _, _ = cli
    assert main([]) == 0
    assert seen["pace"] == pace_profile("normal") and seen["warm_up"] is True
    assert main(["--pace", "cauto", "--min-delay", "10", "--max-retries", "1", "--no-warm-up"]) == 0
    assert (seen["pace"].min_delay, seen["pace"].max_delay, seen["pace"].max_retries, seen["warm_up"]) == (10, 20, 1, False)
    capsys.readouterr()
    assert main(["--pace", "turbo"]) == 1 and "turbo" in capsys.readouterr().err


def test_cli_blocked_prints_what_it_read_and_exits_with_3(cli, capsys):
    main, _, search, detail = cli
    search.stopped = STOPPED_BLOCKED
    assert main([]) == 3
    captured = capsys.readouterr()
    assert "MLA1000001" in captured.out and "incompleta" in captured.err
    detail.error = BlockedError("verificación")
    assert main(["--detail", "MLA2293165695"]) == 3


def test_cli_page_cap_is_a_notice_not_a_failure(cli, capsys):
    main, _, search, _ = cli
    search.stopped = STOPPED_PAGE_CAP
    assert main([]) == 0 and "corta en 1" in capsys.readouterr().err
