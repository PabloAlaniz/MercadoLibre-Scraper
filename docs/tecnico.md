# Guía técnica

Cómo está armado el proyecto y cómo usarlo desde código. Para qué sirve y
cómo se usa está en el [README](../README.md).

- [Estructura](#estructura)
- [Capas](#capas)
- [Lectura por capas](#lectura-por-capas)
- [Inmuebles como librería](#inmuebles-como-librería)
- [Productos y vehículos como librería](#productos-y-vehículos-como-librería)
- [Ritmo de pedidos y bloqueos](#ritmo-de-pedidos-y-bloqueos)
- [Historial de precios](#historial-de-precios)
- [Configuración](#configuración)
- [Desarrollo](#desarrollo)
- [Problemas frecuentes](#problemas-frecuentes)

## Estructura

```
MercadoLibre-Scraper/
├── pyproject.toml            # Paquete, dependencias, comandos y herramientas
├── src/mlscraper/
│   ├── inmuebles/            # Núcleo de inmuebles, sin red: modelo, URLs, parsers
│   ├── productos/            # Núcleo de productos y vehículos, sin red: modelo, URLs, parsers
│   ├── shared/               # Lo común a los dos núcleos: errores, registros, ritmo, datos embebidos
│   ├── application/          # Casos de uso, servicios y puertos
│   ├── infrastructure/
│   │   └── adapters/         # HTTP, CSV, cotización, historial en SQLite
│   ├── interfaces/
│   │   ├── cli/              # ml-inmuebles, ml-productos
│   │   └── dashboard/        # ml-dashboard (Flask, plantillas y CSS propios)
│   ├── bootstrap.py          # Composición: el único lugar que une casos de uso y adaptadores
│   └── config.py             # Constantes
├── tests/                    # Tests unitarios y de integración
├── spec/                     # Fixtures y casos de cada núcleo (los de inmuebles, compartidos con Go)
├── scripts/                  # Programas sueltos, como el que regenera las capturas
├── go/                       # Módulo Go con el núcleo de inmuebles
└── docs/                     # Esta guía, la especificación, el roadmap y las capturas
```

Dependencias: `requests`, `beautifulsoup4` y `pandas`; el dashboard suma
`Flask` (extra `dashboard`).

## Capas

Las dependencias van siempre hacia adentro, y `tests/test_architecture.py`
falla si un módulo importa una capa que no le corresponde:

- `shared` no importa ninguna otra capa ni librerías de red.
- `inmuebles` y `productos` son los núcleos: solo usan `shared`.
- `application` usa solo los núcleos y define los puertos (`application/ports.py`):
  pide un lector, no los parsers concretos.
- `infrastructure` implementa los puertos: de `application` solo conoce
  `ports`, y no conoce los núcleos ni las interfaces.
- `bootstrap` arma los casos de uso con sus adaptadores.
- `interfaces` (CLI y dashboard) habla con `bootstrap` y `application`,
  nunca con `infrastructure`.

## Lectura por capas

Los núcleos no usan la red: reciben los bytes de una página y devuelven
datos, así que sirven con cualquier cliente HTTP. Cada página se lee de más
de una manera (JSON embebido, JSON-LD, HTML); si una falla, responde la
siguiente. Quien consume el resultado no sabe con cuál se leyó.

Si el sitio cambia sus páginas, una capa puede responder sin entenderlas.
Dos reglas evitan que eso pase en silencio:

- Una página con resultados de los que no se puede leer ninguno no es una
  búsqueda vacía: la capa lo informa y responde la siguiente.
- En una página de resultados responde la primera capa que trae precios: si
  de cinco resultados o más casi ninguno lo tiene, se prueba la siguiente.
  Si ninguna los trae, se devuelve lo leído y queda un aviso en el log.

## Inmuebles como librería

El conocimiento de MercadoLibre Inmuebles (URLs de búsqueda, lectura de
listados y fichas) está especificado en
[especificacion-inmuebles.md](especificacion-inmuebles.md) y tiene dos
implementaciones que se prueban contra los mismos archivos de
`spec/inmuebles`:

- **Python**: el paquete `mlscraper.inmuebles`.
- **Go**: el módulo de [go/](../go/README.md), pensado para usarse como
  librería desde otros proyectos.

Las ubicaciones conocidas (`locations()`) cubren las 28 zonas del sitio y
sus ciudades; una búsqueda acepta cualquier ruta del sitio.

```python
from mlscraper.inmuebles import Count, Query
from mlscraper.bootstrap import create_property_services

services = create_property_services()
query = Query(operation="venta", property_type="departamentos", location="capital-federal/palermo", rooms=Count(min=3))
result = services.search_properties.execute(query, max_pages=1)
for listing in result.listings:
    print(listing.id, listing.title, listing.price)
if not result.complete:
    print("quedó incompleta:", result.stopped)  # "blocked" o "page_cap"
```

Para leer páginas que ya bajaste, sin red:

```python
from mlscraper.inmuebles.parsers import default_reader

page = default_reader().parse_listing_page(body, url)
```

## Productos y vehículos como librería

`mlscraper.productos` arma las URLs de búsqueda y lee las páginas de
resultados y las fichas, sin red.

```python
from mlscraper.productos import Query, search_url
from mlscraper.productos.parsers import default_reader

url = search_url(Query("notebook gamer", condition="usado", sort="price_asc"), page=2)
page = default_reader().parse_listing_page(body, url)  # body: la página ya bajada
for product in page.products:
    print(product.title, product.price.amount, product.price.currency)
```

Para vehículos, `Query("toyota corolla", vertical="autos")`: cada resultado
trae además año, kilómetros y ubicación.

En las fichas manda la primera capa que responde y las otras completan lo
que le falta.

```python
from mlscraper.productos.parsers import default_reader

product = default_reader().parse_detail(body, url)
print(product.title, product.brand, product.attributes, product.photos)
```

## Ritmo de pedidos y bloqueos

Los comandos esperan entre pedidos como lo haría una persona (`--pace off |
rapido | normal | cauto`; por defecto `normal`: 4 a 9 segundos, con un
descanso cada 10 páginas). Si MercadoLibre bloquea, esperan 5, 15 y 45
minutos y reintentan la misma página; si sigue bloqueada, imprimen lo que
leyeron y salen con código 3. `--min-delay`, `--max-delay`, `--max-retries`
y `--block-wait` cambian valores sueltos del perfil.

Un 403 o un 429 cuentan como bloqueo, igual que la página de verificación.
Si una página posterior a la primera no se puede bajar o leer, los comandos
imprimen lo que ya leyeron y salen con código 1.

```bash
# Más despacio, y con otra espera si el sitio bloquea
ml-inmuebles --operation venta --location cordoba --pages 5 \
    --pace cauto --block-wait 600 --max-retries 2
```

El dashboard no reintenta: si el sitio bloquea, lo dice y ofrece volver a
intentar. Las búsquedas ya leídas quedan en memoria mientras está abierto:
recargar la página no vuelve a pedirle nada al sitio; para eso está «Volver
a leer».

## Historial de precios

Con `--save`, `ml-productos` y `ml-inmuebles` guardan lo que encontró cada
corrida en un archivo SQLite de tu máquina (`~/.mlscraper/history.db`; la
variable `MLSCRAPER_HOME` cambia la carpeta). El dashboard guarda cada
búsqueda que lee, sin pedirlo. Una búsqueda leída con otra cantidad de
páginas se guarda aparte, para no comparar lecturas de distinto alcance.

```python
from mlscraper.bootstrap import create_price_history

history = create_price_history()
for summary in history.searches():
    comparison = history.latest_changes(summary.search.key)
    bajaron = [c for c in comparison.changes if c.kind == "down"]
```

## Configuración

- `src/mlscraper/config.py`: carpeta y separador de los CSV, y dónde vive el
  historial.
- `src/mlscraper/interfaces/dashboard/settings.py`: dirección y puerto del
  dashboard (`127.0.0.1:5003`).
- El ritmo de pedidos se elige por corrida, con las opciones de cada comando.

## Desarrollo

Las herramientas (pytest, ruff y mypy) se instalan con el extra `dev` y su
configuración está en `pyproject.toml`:

```bash
pip install -e ".[dev,dashboard]"
ruff check .
ruff format --check .
mypy
pytest
```

Los tests no hacen pedidos al sitio: leen las páginas de `spec/`. El CI
corre todo en Python 3.13, 3.14 y 3.15, y las pruebas del módulo Go.

Las pruebas corren en orden aleatorio y cualquier advertencia las hace
fallar. `tests/test_properties.py` prueba con entradas generadas lo que tiene
que valer siempre (paginar dos veces da lo mismo, ninguna página rompe la
lectura). Una vez por semana, y a pedido, el flujo «Semanal» prueba con las
dependencias más nuevas, busca vulnerabilidades conocidas, corre el fuzzing
de Go por más tiempo y compara la API del módulo con la última versión.
También corre pruebas de mutación sobre los núcleos (`mutmut run`): cambia el
código de a un detalle y cuenta cuántos cambios pasan sin que una prueba falle.

Las pruebas de `tests/browser/` recorren el dashboard en un navegador, con
publicaciones de muestra: búsqueda, cambio de moneda, relectura, gráfico,
teclado, accesibilidad y ancho de pantalla. Se saltean si falta el extra:

```bash
pip install -e ".[dev,dashboard,browser]"
playwright install chromium
pytest tests/browser
```

Las capturas de `docs/img/` se regeneran con `python scripts/capturas.py`,
que levanta el dashboard con publicaciones de muestra y lo recorre con un
navegador. Necesita el mismo extra `browser` y ffmpeg.

## Problemas frecuentes

**El dashboard no inicia (`Address already in use`).** Otro programa usa el
puerto 5003. Cerrarlo, o cambiar `PORT` en
`src/mlscraper/interfaces/dashboard/settings.py`.

**Un comando sale con código 3.** El sitio bloqueó la búsqueda. Probar más
tarde con un perfil más lento (`--pace cauto`).

**Un comando sale con 0 y sin resultados.** Puede que el sitio haya cambiado
sus páginas. Los parsers están en `src/mlscraper/*/parsers/`.

**`ModuleNotFoundError: No module named 'flask'`.** Falta el extra del
dashboard: `pip install -e ".[dashboard]"`.
