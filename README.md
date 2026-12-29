# MercadoLibre Scraper 🛒

[![CI](https://github.com/PabloAlaniz/MercadoLibre-Scraper/actions/workflows/ci.yml/badge.svg)](https://github.com/PabloAlaniz/MercadoLibre-Scraper/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

Scraper de MercadoLibre Argentina: inmuebles, productos y vehículos. Se usa como librería de Python, por línea de comandos o desde un dashboard web. El núcleo de inmuebles también está como módulo Go.

## ✨ Características

- **Tres búsquedas**: inmuebles, productos y vehículos, con resultados y fichas tipados.
- **Lectura por capas con respaldo**: cada página se lee de más de una manera (datos embebidos, JSON-LD, HTML); si una falla, responde la siguiente.
- **Núcleos sin red**: armar URLs y leer páginas no baja nada; se puede usar con cualquier cliente HTTP.
- **Ritmo de pedidos configurable**: espera entre pedidos como lo haría una persona y, si el sitio bloquea, espera más y reintenta.
- **Tres interfaces**: `ml-inmuebles`, `ml-productos` y `ml-dashboard`.
- **Exportación a CSV** y precios en pesos y en dólares (DolarAPI).
- **Capas con reglas verificadas por un test** (ver [Capas](#-capas)).

## 📋 Requisitos

- Python 3.11 o superior
- Dependencias (se instalan con el paquete, ver `pyproject.toml`):
  - `requests`, `beautifulsoup4` y `pandas`
  - Para el dashboard (extra `dashboard`): `Flask`

## 🚀 Instalación

1. **Clonar el repositorio:**
```bash
git clone https://github.com/PabloAlaniz/MercadoLibre-Scraper.git
cd MercadoLibre-Scraper
```

2. **Instalar dependencias:**
```bash
pip install -e .                 # CLIs de inmuebles y productos
pip install -e ".[dashboard]"    # además, el dashboard web
```

3. **Ejecutar la aplicación:**
```bash
# Dashboard (interfaz web)
ml-dashboard

# CLI de productos
ml-productos

# CLI de inmuebles
ml-inmuebles --help
```

## 💡 Uso

### Productos y vehículos

```bash
ml-productos "notebook gamer" --condition usado --sort price_asc --pages 2
ml-productos "toyota corolla" --vertical autos --csv
ml-productos --detail https://auto.mercadolibre.com.ar/MLA-2446960783-toyota-corolla-_JM
```

Imprime un JSON por línea. Con `--csv` guarda además los resultados en
`data/<búsqueda>.csv`. Las opciones de ritmo (`--pace`, `--min-delay`, …) y
los códigos de salida son los mismos que en [inmuebles](#-inmuebles).

### Historial de precios

Con `--save`, `ml-productos` y `ml-inmuebles` guardan lo que encontró cada
corrida en un archivo SQLite de tu máquina (`~/.mlscraper/history.db`; la
variable `MLSCRAPER_HOME` cambia la carpeta). Repetir la misma búsqueda otro
día permite comparar: qué publicaciones son nuevas, cuáles ya no aparecen y
cuáles cambiaron de precio. Una búsqueda leída con otra cantidad de páginas
se guarda aparte, para no comparar lecturas de distinto alcance. El dashboard
guarda cada búsqueda que lee, sin pedirlo.

```python
from mlscraper.bootstrap import create_price_history

history = create_price_history()
for summary in history.searches():
    comparison = history.latest_changes(summary.search.key)
    bajaron = [c for c in comparison.changes if c.kind == "down"]
```

Nada de esto sale de tu máquina.

### Dashboard web

```bash
pip install -e ".[dashboard]"
ml-dashboard          # http://localhost:5003
```

Busca productos, autos o inmuebles y responde primero cuánto sale: el precio
de referencia (la mediana) y el rango habitual. Debajo lista las
publicaciones de la más barata a la más cara y marca dónde cae cada precio y
cuáles están fuera de rango. Toda la página se puede ver en pesos o en
dólares, y cualquier búsqueda se exporta a CSV.

- **Autos**: gráfico de precio según kilómetros y año.
- **Inmuebles**: precio por m² de cada aviso y, cuando la búsqueda abarca
  varios barrios, el metro cuadrado de cada uno sobre un mismo eje.
- **Historial**: cada lectura se guarda y se compara con la anterior de la
  misma búsqueda: qué es nuevo, qué bajó, qué subió y qué ya no aparece. La
  página de inicio lista las búsquedas guardadas para volver a leerlas.

Solo atiende en esta computadora (`127.0.0.1`). Las búsquedas ya leídas
quedan en memoria mientras el dashboard está abierto: recargar la página no
vuelve a pedirle nada al sitio; para eso está «Volver a leer».

## 📁 Arquitectura del proyecto

El proyecto sigue los principios de **Clean Architecture**:

```
MercadoLibre-Scraper/
├── pyproject.toml            # Paquete, dependencias, comandos y herramientas
├── src/mlscraper/
│   ├── inmuebles/            # Núcleo de inmuebles, sin red: modelo, URLs, parsers
│   ├── productos/            # Núcleo de productos y vehículos, sin red: modelo, URLs, parsers
│   ├── shared/               # Lo común a los dos núcleos: errores, registros, ritmo, datos embebidos
│   ├── application/          # Casos de uso, servicios y puertos
│   ├── infrastructure/
│   │   └── adapters/         # HTTP, CSV, cotización
│   ├── interfaces/
│   │   ├── cli/              # ml-inmuebles, ml-productos
│   │   └── dashboard/        # ml-dashboard (Flask, plantillas y CSS propios)
│   ├── bootstrap.py          # Composición: el único lugar que une casos de uso y adaptadores
│   └── config.py             # Constantes
├── tests/                    # Tests unitarios y de integración
├── spec/                     # Fixtures y casos de cada núcleo (los de inmuebles, compartidos con Go)
├── go/                       # Módulo Go con el mismo núcleo
└── docs/                     # Especificación, roadmap
```

## 🔧 Configuración

- `src/mlscraper/config.py`: carpeta y separador de los CSV.
- `src/mlscraper/interfaces/dashboard/settings.py`: puerto del dashboard.
- El ritmo de pedidos se elige por corrida, con las opciones de cada comando.

Solo se cubre MercadoLibre Argentina.

## 🏠 Inmuebles

El conocimiento de MercadoLibre Inmuebles (URLs de búsqueda, lectura de
listados y fichas) está especificado en
[docs/especificacion-inmuebles.md](docs/especificacion-inmuebles.md) y tiene
dos implementaciones que se prueban contra los mismos archivos de
`spec/inmuebles`:

- **Python**: el paquete `inmuebles/`.
- **Go**: el módulo de [go/](go/README.md), pensado para usarse como librería
  desde otros proyectos.

El núcleo no usa la red: recibe los bytes de una página y devuelve datos.
Cada página se lee por capas: primero el JSON embebido, si falta el JSON-LD y
después el HTML. Las ubicaciones conocidas (`locations()`) cubren las 28
zonas del sitio y sus ciudades; una búsqueda acepta cualquier ruta del sitio.

```bash
# 2 ambientes en alquiler en Palermo, dos páginas, un aviso JSON por línea
ml-inmuebles --operation alquiler --type departamentos \
    --location capital-federal/palermo --rooms 2 --pages 2

# La ficha de un aviso, por id o por URL
ml-inmuebles --detail MLA2293165695

# Más despacio, y con otra espera si el sitio bloquea
ml-inmuebles --operation venta --location cordoba --pages 5 \
    --pace cauto --block-wait 600 --max-retries 2
```

La CLI espera entre pedidos como lo haría una persona (`--pace off | rapido |
normal | cauto`; por defecto `normal`: 4 a 9 segundos, con un descanso cada 10
páginas). Si MercadoLibre bloquea, espera 5, 15 y 45 minutos y reintenta la
misma página; si sigue bloqueada, imprime lo que leyó y sale con código 3.
`--min-delay`, `--max-delay`, `--max-retries` y `--block-wait` cambian valores
sueltos del perfil.

Desde código:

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

## 📦 Productos y vehículos como librería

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

Las fichas se leen por capas (estado embebido, JSON-LD y HTML): manda la
primera que responde y las otras completan lo que le falta.

```python
from mlscraper.productos.parsers import default_reader

product = default_reader().parse_detail(body, url)
print(product.title, product.brand, product.attributes, product.photos)
```

## 🧪 Tests

Las herramientas de desarrollo (pytest, ruff y mypy) se instalan aparte y su
configuración está en `pyproject.toml`:

```bash
pip install -e ".[dev]"
ruff check .
ruff format --check .
mypy
```

Ejecutar los tests (no hacen pedidos al sitio: leen las páginas de `spec/`):

```bash
pytest
```

## 🧱 Capas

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

## 🗺️ Roadmap

Lo hecho, lo que sigue y lo pendiente están en [docs/roadmap.md](docs/roadmap.md).

## 📝 Notas

- **Rate limiting:** Ser respetuoso con los servidores de MercadoLibre. Usar límites razonables.
- **Robots.txt:** Este scraper es para fines educativos. Revisar los términos de servicio de MercadoLibre antes de hacer scraping a gran escala.

## 🔧 Troubleshooting

### El dashboard no inicia
**Problema:** Error `Address already in use` al ejecutar `ml-dashboard`

**Solución:**
```bash
# Encontrar y matar el proceso usando el puerto 5003
lsof -ti:5003 | xargs kill -9

# O cambiar el puerto en interfaces/dashboard/settings.py
PORT = 5004
```

### No se devuelven resultados

- **El comando sale con código 3**: el sitio bloqueó la búsqueda. Probar más tarde con un perfil más lento (`--pace cauto`).
- **Sale con 0 y sin resultados**: puede que el sitio haya cambiado sus páginas. Los parsers están en `src/mlscraper/*/parsers/`.

### ModuleNotFoundError
**Problema:** `ModuleNotFoundError: No module named 'flask'` (u otras dependencias)

**Solución:**
```bash
pip install -e ".[dashboard]" --upgrade
```

### Error al exportar CSV
**Problema:** `PermissionError` o `FileNotFoundError` al exportar

**Solución:**
```bash
mkdir -p data
chmod 755 data/
```

## 📄 Licencia

Este proyecto está licenciado bajo la Licencia MIT.

---

**Autor:** Pablo Alaniz
