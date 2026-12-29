"""Los recorridos que hace una persona: lo que vive en el navegador y no en el servidor."""

import re

import pytest
from playwright.sync_api import expect

VERDICT = ".verdict h1:visible"
ROWS = "tbody[data-rows] tr"
PROPERTIES = "/?vertical=inmuebles&operacion=venta&tipo=departamentos&donde=capital-federal"


def search(page, text, path="/"):
    page.goto(path)
    page.get_by_role("searchbox").fill(text)
    page.get_by_role("button", name="Buscar").click()
    expect(page.locator(VERDICT)).to_contain_text("sale alrededor de")


def currency(page, name):
    return page.get_by_role("group", name="Moneda de toda la página").get_by_role("link", name=name)


def first_prices(page, count=5):
    return [text.split("\n")[0] for text in page.locator(f"{ROWS} .col-price").all_inner_texts()[:count]]


# Anota cómo quedó la página cuando avisó que estaba leyendo. Se mira después,
# en la página siguiente: mientras la respuesta no llega no se le puede preguntar.
WATCH_READING = """addEventListener('DOMContentLoaded', () => {
  const reading = document.querySelector('[data-searching]');
  if (!reading) return;
  new MutationObserver(() => {
    if (reading.hidden) return;
    const button = document.querySelector('[data-submit]');
    const results = document.querySelector('[data-results]');
    sessionStorage.setItem('leyendo', [button.textContent, button.disabled, results.hidden].join());
  }).observe(reading, {attributes: true});
});"""


def test_a_search_says_it_is_reading_and_then_answers(page, server):
    page.add_init_script(WATCH_READING)
    page.goto("/")
    server.demo.open.clear()
    page.get_by_role("searchbox").fill("notebook gamer")
    # La respuesta no llega hasta que la búsqueda se suelta: el clic no la espera.
    page.get_by_role("button", name="Buscar").click(no_wait_after=True)
    server.demo.asked.wait(timeout=10)
    server.demo.open.set()
    expect(page.locator(VERDICT)).to_contain_text("«notebook gamer» sale alrededor de $")
    expect(page.locator(ROWS)).to_have_count(39)
    assert page.evaluate("sessionStorage.getItem('leyendo')") == "Buscando,true,true"
    # Al volver atrás, la página no queda en «leyendo».
    page.go_back()
    expect(page.get_by_role("button", name="Buscar")).to_be_enabled()
    expect(page.locator("[data-searching]")).to_be_hidden()


def test_changing_currency_changes_the_whole_page_and_is_kept(page):
    search(page, "toyota corolla", "/?vertical=autos")
    expect(page.locator(VERDICT)).to_contain_text("US$")
    in_dollars = first_prices(page)
    currency(page, "Pesos").click()
    expect(currency(page, "Pesos")).to_have_attribute("aria-current", "true")
    expect(currency(page, "Dólares")).not_to_have_attribute("aria-current", "true")
    expect(page.locator(VERDICT)).not_to_contain_text("US$")
    expect(page).to_have_url(re.compile("moneda=ARS"))
    in_pesos = first_prices(page)
    assert in_pesos != in_dollars and all(price.startswith("$") for price in in_pesos)
    # Releer y buscar otra cosa conservan la moneda elegida.
    page.get_by_role("link", name="Volver a leer").click()
    expect(page.locator(".changes")).to_be_visible()
    expect(currency(page, "Pesos")).to_have_attribute("aria-current", "true")
    page.get_by_role("searchbox").fill("toyota etios")
    page.get_by_role("button", name="Buscar").click()
    expect(page.locator(VERDICT)).to_contain_text("toyota etios")
    expect(currency(page, "Pesos")).to_have_attribute("aria-current", "true")


def test_rows_stay_ordered_by_price_in_either_currency(page):
    search(page, "notebook gamer")
    for name in ("Dólares", "Pesos"):
        currency(page, name).click()
        expect(currency(page, name)).to_have_attribute("aria-current", "true")
        key = "orderUsd" if name == "Dólares" else "orderArs"
        order = page.locator(ROWS).evaluate_all(f"rows => rows.map(row => Number(row.dataset.{key}))")
        assert order == sorted(order) and len(order) == 39


def test_reading_again_shows_what_changed(page):
    search(page, "notebook gamer")
    expect(page.locator(".changes")).to_contain_text("primera lectura")
    page.get_by_role("link", name="Volver a leer").click()
    changes = page.locator(".changes")
    expect(changes).to_contain_text("2 bajaron")
    expect(changes).to_contain_text("1 subió")
    expect(changes).to_contain_text("3 ya no aparecen")
    page.get_by_text("Ya no aparecen (3)").click()
    expect(page.locator(".gone li")).to_have_count(3)


def test_a_point_of_the_chart_tells_which_car_it_is(page):
    search(page, "toyota corolla", "/?vertical=autos")
    dot = page.locator("figure.plot:visible .plot-dot").nth(10)
    dot.scroll_into_view_if_needed()
    dot.hover()
    tip = page.locator("[data-tip-box]")
    expect(tip).to_be_visible()
    expect(tip).to_contain_text(re.compile(r"Toyota Corolla .* km · US\$"))
    box, width = tip.bounding_box(), page.viewport_size["width"]
    assert box["x"] >= 0 and box["x"] + box["width"] <= width and box["y"] >= 0
    page.mouse.move(5, 5)
    expect(tip).to_be_hidden()


def test_neighbourhoods_are_compared_in_either_currency(page):
    page.goto(PROPERTIES)
    expect(page.locator(VERDICT)).to_contain_text("Departamentos en venta en Capital Federal salen alrededor de US$")
    areas = page.locator("table.areas:visible tbody tr")
    expect(areas).to_have_count(7)
    expect(areas.first).to_contain_text("US$")
    in_dollars = areas.all_inner_texts()
    currency(page, "Pesos").click()
    expect(areas).to_have_count(7)
    expect(areas.first).not_to_contain_text("US$")
    assert [row.split()[0] for row in areas.all_inner_texts()] == [row.split()[0] for row in in_dollars]


def test_the_page_works_from_the_keyboard(page):
    # En el inicio el cursor arranca en el buscador: se escribe y se busca con Enter.
    page.goto("/")
    expect(page.get_by_role("searchbox")).to_be_focused()
    page.keyboard.type("notebook gamer")
    page.keyboard.press("Enter")
    expect(page.locator(VERDICT)).to_contain_text("sale alrededor de $")
    # Con resultados, lo primero que toma el foco es el salto al contenido.
    page.keyboard.press("Tab")
    expect(page.get_by_role("link", name="Ir al contenido")).to_be_focused()
    page.keyboard.press("Enter")
    expect(page).to_have_url(re.compile("#contenido$"))
    currency(page, "Dólares").focus()
    page.keyboard.press("Enter")
    expect(currency(page, "Dólares")).to_have_attribute("aria-current", "true")
    expect(page.locator(VERDICT)).to_contain_text("US$")


PAGES = {
    "inicio": "/",
    "productos": "/?q=notebook+gamer",
    "autos": "/?q=toyota+corolla&vertical=autos",
    "formulario de inmuebles": "/?vertical=inmuebles",
    "inmuebles": PROPERTIES,
    "cambios": "/?q=notebook+gamer&releer=1",
}


@pytest.fixture(params=PAGES, ids=list(PAGES))
def shown(request, page):
    """Cada página del dashboard, ya abierta. La de cambios necesita una lectura previa."""
    path = PAGES[request.param]
    if "releer" in path:
        page.goto(path.replace("&releer=1", ""))
    page.goto(path)
    expect(page.locator("main")).to_be_visible()
    return page


@pytest.mark.parametrize("name", ["Pesos", "Dólares"])
def test_pages_pass_the_accessibility_checks(shown, name):
    from axe_playwright_python.sync_playwright import Axe

    if currency(shown, name).count():
        currency(shown, name).click()
        expect(currency(shown, name)).to_have_attribute("aria-current", "true")
    results = Axe().run(shown)
    assert results.violations_count == 0, results.generate_report()


@pytest.mark.parametrize("width", [320, 390, 1200])
def test_pages_fit_the_screen(shown, width):
    shown.set_viewport_size({"width": width, "height": 800})
    shown.reload()  # el ancho nuevo rige desde que la página se carga
    expect(shown.locator("main")).to_be_visible()
    beyond = shown.evaluate(
        """() => [...document.querySelectorAll('body *')]
            .filter(element => element.getBoundingClientRect().right > innerWidth + 0.5)
            .map(element => element.tagName + '.' + element.className)"""
    )
    assert shown.evaluate("document.documentElement.scrollWidth - innerWidth") <= 0, beyond[:8]
