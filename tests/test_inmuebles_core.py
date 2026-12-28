"""Reglas de lectura, cadenas y casos de uso de inmuebles (sin red)."""
import pytest

from application.use_cases.get_property_detail import GetPropertyDetailUseCase
from application.use_cases.search_properties import SearchPropertiesUseCase
from inmuebles import (
    BlockedError,
    DetailChain,
    Features,
    Listing,
    ListingChain,
    Location,
    NoDataError,
    NotListingError,
    Page,
    Paging,
    Price,
    Query,
    canonical_url,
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
    chain = ListingChain([FakeListingParser("a", error=NoDataError()), FakeListingParser("b", one_page("b")),
                          FakeListingParser("c", one_page("c"))])
    page = chain.parse_listing_page(b"", "")
    assert (page.parser, page.fallback, len(page.listings)) == ("b", True, 1)


def test_listing_chain_first_is_not_fallback():
    page = ListingChain([FakeListingParser("b", one_page("b")), FakeListingParser("a", error=NoDataError())]).parse_listing_page(b"", "")
    assert not page.fallback and "fallback" not in page.to_dict()


def test_listing_chain_without_data():
    with pytest.raises(NoDataError):
        ListingChain([FakeListingParser("a", error=NoDataError()), FakeListingParser("b", error=RuntimeError("roto"))]).parse_listing_page(b"", "")
    with pytest.raises(NoDataError):
        ListingChain([]).parse_listing_page(b"", "")


def test_listing_chain_empty_search_is_an_answer():
    chain = ListingChain([FakeListingParser("a", Page(parser="a")), FakeListingParser("b", one_page("b"))])
    page = chain.parse_listing_page(b"", "")
    assert (page.parser, page.listings) == ("a", [])


def test_detail_chain_completes_missing_fields():
    chain = DetailChain([
        FakeDetailParser("a", error=NoDataError()),
        FakeDetailParser("b", Listing(id="MLA1000001", title="B", parser="b", features=Features(rooms=3, age_years=0),
                                      location=Location(city="Capital Federal"))),
        FakeDetailParser("c", Listing(id="MLA9999999", title="C", seller="Inmobiliaria", parser="c",
                                      price=Price(100, "USD"), photos=["https://http2.mlstatic.com/x.webp"],
                                      features=Features(rooms=1, bathrooms=1, age_years=30, other={"Disposición": "Frente"}),
                                      location=Location(city="Otra", neighborhood="Palermo"))),
    ])
    got = chain.parse_detail(b"", "")
    assert (got.id, got.title, got.parser, got.fallback) == ("MLA1000001", "B", "b", True)
    assert got.seller == "Inmobiliaria" and got.price == Price(100, "USD") and len(got.photos) == 1
    # Cero es un dato: no lo pisa el parser siguiente.
    assert (got.features.rooms, got.features.bathrooms, got.features.age_years) == (3, 1, 0)
    assert got.features.other == {"Disposición": "Frente"}
    assert (got.location.city, got.location.neighborhood) == ("Capital Federal", "Palermo")
    with pytest.raises(NoDataError):
        DetailChain([FakeDetailParser("a", error=NoDataError())]).parse_detail(b"", "")


@pytest.mark.parametrize("text,want", [("1.200", 1200), ("45,5 m²", 45.5), ("U$S 1.250.000", 1250000), ("0", 0),
                                       ("", None), ("A estrenar", None)])
def test_number(text, want):
    assert reading.number(text) == want


@pytest.mark.parametrize("text,want", [
    ("Departamento en alquiler", ("departamentos", "alquiler")), ("Casa en Venta", ("casas", "venta")),
    ("PH en alquiler temporario", ("ph", "alquiler-temporario")), ("  Terreno   en venta ", ("terrenos-lotes", "venta")),
    ("Galpón en alquiler", ("galpón", "alquiler")), ("Oficina", ("oficinas", "")), ("", ("", "")),
])
def test_headline(text, want):
    assert reading.headline(text) == want


def test_locations_rules():
    assert reading.card_location("Av. Santa Fe 3000, Piso 2, Palermo, Capital Federal").to_dict() == {
        "address": "Av. Santa Fe 3000, Piso 2", "neighborhood": "Palermo", "city": "Capital Federal",
        "text": "Av. Santa Fe 3000, Piso 2, Palermo, Capital Federal"}
    assert reading.card_location("Palermo, Capital Federal").address == ""
    assert reading.card_location("").to_dict() == {}
    tigre = reading.detail_location("Tigre, Bs.As. G.B.A. Norte")
    assert (tigre.city, tigre.state, tigre.neighborhood) == ("Tigre", "Bs.As. G.B.A. Norte", "")


def test_card_attributes_and_specs():
    features = Features()
    for text in ["3 ambs.", "2 dorms.", "1 baño", "1 cochera", "62,5 m² cubiertos", "1.200 m² totales", "Apto crédito"]:
        reading.card_attribute(features, text)
    assert features.to_dict() == {"total_area_m2": 1200, "covered_area_m2": 62.5, "rooms": 3, "bedrooms": 2,
                                  "bathrooms": 1, "parking_spaces": 1}
    listing = Listing()
    reading.apply_specs(listing, [("Superficie total", "80 m²"), ("Antigüedad", "A estrenar"), ("Expensas", "150 USD"),
                                  ("Pileta", "Sí"), ("Ascensor", "Sí"), ("Terraza", "No"), ("Disposición", "Frente"),
                                  ("Baños", "Consultar"), ("", "x"), ("Cocheras", "")])
    assert listing.features.to_dict() == {"total_area_m2": 80, "age_years": 0, "other": {"Disposición": "Frente", "Baños": "Consultar"}}
    assert listing.expenses == Price(150, "USD") and listing.amenities == ["Ascensor", "Pileta"]
    assert reading.lines("  uno \u00a0 dos \n\n tres\n") == "uno dos\ntres"


def test_canonical_url():
    assert canonical_url("departamento.mercadolibre.com.ar/MLA-2293165695-x-_JM#a") == "https://departamento.mercadolibre.com.ar/MLA-2293165695-x-_JM"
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
        return Page(listings=[Listing(id=f"MLA100000{n}"), Listing(id=f"MLA100000{n + 1}")], paging=Paging(total=6, pages=3, page=n))

    def parse_detail(self, body, page_url):
        return Listing(id="MLA2293165695", url=body.decode())


def test_search_properties_walks_pages():
    fetcher, pauses = FakeFetcher(), []
    use_case = SearchPropertiesUseCase(fetcher, FakeReader(), pause=lambda: pauses.append(1))
    query = Query(operation="alquiler", location="capital-federal/palermo")
    assert [l.id for l in use_case.execute(query, max_pages=2)] == ["MLA1000001", "MLA1000002", "MLA1000003"]
    assert len(fetcher.urls) == 2 and "_Desde_49" in fetcher.urls[1] and len(pauses) == 1
    # No pide más páginas que las que tiene la búsqueda, ni espera después de la última.
    fetcher.urls.clear(), pauses.clear()
    assert len(use_case.execute(query, max_pages=10)) == 4 and len(fetcher.urls) == 3 and len(pauses) == 2
    with pytest.raises(ValueError):
        use_case.execute(query, max_pages=0)


def test_get_property_detail_accepts_id_or_url():
    fetcher = FakeFetcher()
    use_case = GetPropertyDetailUseCase(fetcher, FakeReader())
    assert use_case.execute("MLA2293165695").url == "https://inmueble.mercadolibre.com.ar/MLA-2293165695-_JM"
    url = "https://departamento.mercadolibre.com.ar/MLA-2293165695-x-_JM"
    assert use_case.execute(url).url == url
    for bad in ["", "123", "https://inmuebles.mercadolibre.com.ar/alquiler/", "https://ejemplo.test/MLA-2293165695-x-_JM"]:
        with pytest.raises(NotListingError):
            use_case.execute(bad)


class FakeResponse:
    content = b"<html>"

    def __init__(self, status=200, url=""):
        self.status, self.url = status, url

    def raise_for_status(self):
        if self.status >= 400:
            raise RuntimeError(f"HTTP {self.status}")


class FakeSession:
    def __init__(self, status=200, final_url=""):
        self.status, self.final_url, self.calls = status, final_url, []

    def get(self, url, headers=None, timeout=None):
        self.calls.append((url, headers, timeout))
        return FakeResponse(self.status, self.final_url or url)


def test_requests_page_fetcher():
    from infrastructure.adapters.requests_page_fetcher import RequestsPageFetcher

    session = FakeSession()
    assert RequestsPageFetcher(session=session, timeout=5).fetch("https://inmuebles.mercadolibre.com.ar/alquiler/") == b"<html>"
    url, headers, timeout = session.calls[0]
    assert url.endswith("/alquiler/") and timeout == 5 and "User-Agent" in headers
    with pytest.raises(RuntimeError):
        RequestsPageFetcher(session=FakeSession(status=403)).fetch("https://inmuebles.mercadolibre.com.ar/alquiler/")
    # Una redirección a la página de verificación es un bloqueo, no una página sin datos.
    wall = "https://www.mercadolibre.com.ar/captcha/wall/web-risk-verification?go_url=x"
    with pytest.raises(BlockedError):
        RequestsPageFetcher(session=FakeSession(final_url=wall)).fetch("https://inmuebles.mercadolibre.com.ar/alquiler/")


def test_cli_and_composition_root(monkeypatch, capsys):
    import cli_inmuebles
    import properties_container

    services = properties_container.create_property_services()
    assert services.search_properties.reader is services.get_property_detail.reader

    seen = {}

    class Search:
        def execute(self, query, max_pages=1):
            seen["query"], seen["pages"] = query, max_pages
            return [Listing(id="MLA1000001", title="Depto")]

    class Detail:
        def execute(self, id_or_url):
            raise NotListingError("no es un aviso")

    monkeypatch.setattr(cli_inmuebles, "create_property_services",
                        lambda: properties_container.PropertyServices(Search(), Detail()))
    args = ["--operation", "venta", "--rooms", "3+", "--bedrooms", "2", "--price-max", "90000", "--pages", "2"]
    assert cli_inmuebles.main(args) == 0
    assert capsys.readouterr().out.strip() == '{"id": "MLA1000001", "title": "Depto", "development": false}'
    query = seen["query"]
    assert (query.rooms.min, query.bedrooms.exact, query.price.max, seen["pages"]) == (3, 2, 90000, 2)
    assert cli_inmuebles.main(["--detail", "x"]) == 1
    assert "no es un aviso" in capsys.readouterr().err
