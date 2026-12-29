"""Regenera las capturas y animaciones de docs/img/.

Levanta el dashboard con publicaciones inventadas (no lee el sitio) y lo
recorre con un navegador. Necesita Playwright con Chromium y ffmpeg:

    pip install -e ".[dashboard,browser]" && playwright install chromium
    python scripts/capturas.py
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from tests.browser.demo import Server  # noqa: E402

if TYPE_CHECKING:
    from collections.abc import Iterator

    from playwright.sync_api import Browser, Page

OUT = REPO / "docs" / "img"
DESKTOP = {"width": 1200, "height": 750}
MOBILE = {"width": 390, "height": 844}
REREAD = "&releer=1"
SEARCH_PAUSE = 0.9  # deja ver el estado «leyendo»

CURSOR = """
addEventListener('DOMContentLoaded', () => {
  const dot = document.createElement('div');
  const css = {position: 'fixed', width: '18px', height: '18px', borderRadius: '50%', zIndex: '9999',
               background: 'rgba(14, 79, 58, .28)', border: '2px solid #0e4f3a', pointerEvents: 'none',
               transform: 'translate(-50%, -50%)', left: '-40px', top: '-40px'};
  Object.assign(dot.style, css);
  document.body.append(dot);
  const at = sessionStorage.getItem('cursor');
  if (at) [dot.style.left, dot.style.top] = at.split(',');
  addEventListener('mousemove', (e) => {
    dot.style.left = e.clientX + 'px';
    dot.style.top = e.clientY + 'px';
    sessionStorage.setItem('cursor', dot.style.left + ',' + dot.style.top);
  });
});
"""


def go(page: Page, selector: str, *, click: bool = True) -> None:
    """Lleva el cursor hasta el elemento y, si hace falta, lo aprieta."""
    target = page.locator(selector).first
    target.scroll_into_view_if_needed()
    box = target.bounding_box()
    if box:
        page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, steps=28)
    page.wait_for_timeout(250)
    if click:
        target.click()


def scroll(page: Page, selector: str) -> None:
    page.locator(selector).first.evaluate("el => el.scrollIntoView({behavior: 'smooth', block: 'center'})")
    page.wait_for_timeout(1500)


def top(page: Page) -> None:
    page.evaluate("scrollTo({top: 0, behavior: 'smooth'})")
    page.wait_for_timeout(1200)


def results(page: Page) -> None:
    page.wait_for_selector("tbody[data-rows] tr")
    page.wait_for_timeout(1600)


def tour_products(page: Page) -> None:
    page.goto("/")
    page.wait_for_timeout(900)
    go(page, "#q")
    page.keyboard.type("notebook gamer", delay=85)
    go(page, "[data-submit]")
    results(page)
    go(page, "[data-set-currency=USD]")
    page.wait_for_timeout(1500)
    go(page, "[data-set-currency=ARS]")
    page.wait_for_timeout(900)
    scroll(page, "tbody[data-rows] tr:nth-child(4)")
    scroll(page, "tbody[data-rows] tr:nth-child(14)")
    top(page)
    go(page, "[data-keeps-currency]")
    page.wait_for_selector(".changes")
    page.wait_for_timeout(2400)


def tour_cars(page: Page) -> None:
    page.goto("/?vertical=autos")
    page.wait_for_timeout(700)
    go(page, "#q")
    page.keyboard.type("toyota corolla", delay=85)
    go(page, "[data-submit]")
    results(page)
    scroll(page, "figure.plot:visible")
    for n in (6, 19, 31):
        go(page, f"figure.plot:visible .plot-point:nth-of-type({n}) .plot-hit", click=False)
        page.wait_for_timeout(1300)


def tour_properties(page: Page) -> None:
    page.goto("/?vertical=inmuebles")
    page.wait_for_timeout(700)
    page.select_option("#tipo", "departamentos")
    go(page, "#donde")
    page.keyboard.type("capital federal", delay=85)
    go(page, "[data-submit]")
    results(page)
    scroll(page, "tbody[data-rows] tr:nth-child(5)")
    scroll(page, "table.areas:visible")
    page.wait_for_timeout(1800)


TOURS = {"productos": tour_products, "autos": tour_cars, "inmuebles": tour_properties}
STILLS = (
    ("inicio", "/", DESKTOP, ""),
    ("cambios", "/?q=notebook+gamer&condicion=nuevo&releer=1", DESKTOP, ""),
    ("barrios", "/?vertical=inmuebles&operacion=venta&tipo=departamentos&donde=capital-federal", DESKTOP, "table.areas:visible"),
    ("movil", "/?q=toyota+corolla&vertical=autos", MOBILE, ""),
)


def gif(video: Path, name: str) -> None:
    look = "fps=10,scale=840:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=48[p];[b][p]paletteuse=dither=none"
    command = ["ffmpeg", "-y", "-loglevel", "error", "-ss", "0.4", "-i", str(video), "-vf", look, str(OUT / f"{name}.gif")]
    subprocess.run(command, check=True)


def record(browser: Browser, url: str, directory: Path) -> Iterator[tuple[str, Path]]:
    for name, tour in TOURS.items():
        context = browser.new_context(base_url=url, viewport=DESKTOP, record_video_dir=str(directory), record_video_size=DESKTOP)
        context.add_init_script(CURSOR)
        page = context.new_page()
        tour(page)
        context.close()
        if page.video:
            yield name, Path(page.video.path())


def shoot(browser: Browser, url: str) -> None:
    for name, path, size, focus in STILLS:
        page = browser.new_page(base_url=url, viewport=size, device_scale_factor=2)
        if REREAD in path:  # los cambios se ven en la segunda lectura
            page.goto(path.replace(REREAD, ""))
        page.goto(path)
        page.wait_for_selector("main")
        if focus:
            page.locator(focus).first.evaluate("el => el.scrollIntoView({block: 'center'})")
        page.screenshot(path=OUT / f"{name}.png")
        page.close()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temporary:
        directory = Path(temporary)
        server = Server(directory, pause=SEARCH_PAUSE)
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            for name, video in record(browser, server.url, directory):
                gif(video, name)
            shoot(browser, server.url)
            browser.close()
        server.stop()
    for made in sorted(OUT.iterdir()):
        print(f"{made.name}: {made.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
