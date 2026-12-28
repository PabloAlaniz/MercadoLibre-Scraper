# MercadoLibre Scraper 🛒

[![CI](https://github.com/PabloAlaniz/MercadoLibre-Scraper/actions/workflows/ci.yml/badge.svg)](https://github.com/PabloAlaniz/MercadoLibre-Scraper/actions/workflows/ci.yml)
[![Python 3.x](https://img.shields.io/badge/python-3.x-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

Herramienta de web scraping para MercadoLibre con dashboard interactivo (Dash) e interfaz de línea de comandos (CLI). Soporta 18 países de Latinoamérica con scrapers especializados por categoría (productos generales, autos e inmuebles).

## ✨ Características

- **Clean Architecture** — Dominio, aplicación, infraestructura y presentación desacoplados
- **Multi-retailer ready** — Container configurable para agregar nuevos retailers sin modificar el core
- **Soporte multi-país** — 18 países de LATAM (AR, MX, BR, CL, CO, etc.)
- **Interfaz dual:**
  - 🎨 Dashboard web interactivo (Dash + Flask + SocketIO)
  - 💻 Interfaz de línea de comandos (CLI)
- **Scrapers especializados:**
  - Productos generales (`MercadoLibreScraper`)
  - Autos (`CarScraper` → `CarProductDetail`)
  - Inmuebles (`PropertyScraper` → `PropertyProductDetail`)
- **Jerarquía de entidades** — `ProductDetail` base con extensiones `CarProductDetail` y `PropertyProductDetail`
- **Value Objects** — `Money`, `Kilometers`, `SquareMeters` con parsing y conversión
- **Exportación a CSV** con separador configurable
- **Conversión de moneda** — USD ↔ ARS via DolarAPI
- **Tests** — 127 unit + 23 integration
- **CI/CD** — GitHub Actions con ejecución automática de tests

## 📋 Requisitos

- Python 3.11 o superior
- Dependencias (se instalan con el paquete, ver `pyproject.toml`):
  - `requests` — Requests HTTP a MercadoLibre
  - `beautifulsoup4` — Parsing de HTML
  - `pandas` — Creación y manipulación de DataFrames
  - `tqdm` — Barras de progreso
  - `dash` + `Flask` — Interfaz web
  - `flask-socketio` — Notificaciones de progreso en tiempo real
  - `dash-bootstrap-components` — Componentes UI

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

### Dashboard web (Dash)

1. Iniciar el dashboard:
```bash
ml-dashboard
```

2. Abrir el navegador en:
```
http://localhost:5003
```

3. **En la interfaz web:**
   - Seleccionar el país desde el dropdown
   - Ingresar el nombre del producto
   - Configurar la cantidad máxima de productos a escrapear
   - Hacer clic en "Buscar"
   - Ver resultados en gráficos y tablas

<p align="center"><img src="docs/home-v2.png"/></br>Dashboard Home</p>

### Interfaz de línea de comandos (CLI)

```bash
ml-productos
```

**Seguir las indicaciones interactivas:**
```
País (ar/mx/br): ar
Producto: notebook gamer
Límite (default 100): 50
Se encontraron 50 productos.
```

Los resultados se exportan a `data/[nombre_producto].csv`.

## 📁 Arquitectura del proyecto

El proyecto sigue los principios de **Clean Architecture**:

```
MercadoLibre-Scraper/
├── pyproject.toml            # Paquete, dependencias, comandos y herramientas
├── src/mlscraper/
│   ├── inmuebles/            # Núcleo de inmuebles, sin red: modelo, URLs, ritmo, parsers
│   ├── productos/            # Núcleo de productos y vehículos, sin red: modelo, URLs, parsers
│   ├── shared/               # Lo común a los dos núcleos: errores, registros, datos embebidos
│   ├── domain/               # Entidades, value objects y puertos
│   ├── application/          # Casos de uso y servicios
│   ├── infrastructure/
│   │   ├── adapters/         # HTTP, CSV, cotización, notificadores
│   │   └── scrapers/         # Scraper de productos y autos
│   ├── interfaces/
│   │   ├── cli/              # ml-inmuebles, ml-productos
│   │   └── dashboard/        # ml-dashboard (Dash)
│   ├── bootstrap.py          # Composición: el único lugar que une casos de uso y adaptadores
│   └── config.py             # Constantes
├── tests/                    # Tests unitarios y de integración
├── spec/                     # Fixtures y casos de cada núcleo (los de inmuebles, compartidos con Go)
├── go/                       # Módulo Go con el mismo núcleo
└── docs/                     # Especificación, roadmap
```

## 🔧 Configuración

El scraper de productos se configura en `src/mlscraper/config.py`, y el
servidor del dashboard (`SERVER_CONFIG`), en
`src/mlscraper/interfaces/dashboard/settings.py`:

```python
SCRAPER_CONFIG = {
    'base_url': 'https://listado.mercadolibre.com.{domain}/',
    'page_increment': 50,
    'max_pages': 100
}

DATA_DIRECTORY = "data"
CSV_SEPARATOR = ";"
```

## 🌎 Países soportados

El scraper soporta 18 países de Latinoamérica:

| Código | País            | Dominio |
|--------|-----------------|---------|
| AR     | Argentina       | .ar     |
| BO     | Bolivia         | .bo     |
| BR     | Brasil          | .br     |
| CL     | Chile           | .cl     |
| CO     | Colombia        | .co     |
| CR     | Costa Rica      | .cr     |
| DO     | Rep. Dominicana | .do     |
| EC     | Ecuador         | .ec     |
| GT     | Guatemala       | .gt     |
| HN     | Honduras        | .hn     |
| MX     | México          | .mx     |
| NI     | Nicaragua       | .ni     |
| PA     | Panamá          | .pa     |
| PY     | Paraguay        | .py     |
| PE     | Perú            | .pe     |
| SV     | El Salvador     | .sv     |
| UY     | Uruguay         | .uy     |
| VE     | Venezuela       | .ve     |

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
query = Query(operation="venta", property_type="departamentos",
              location="capital-federal/palermo", rooms=Count(min=3))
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

## 📦 Productos y vehículos (núcleo nuevo)

`mlscraper.productos` arma las URLs de búsqueda y lee las páginas de
resultados y las fichas, sin red. Todavía no lo usan la CLI ni el dashboard, que siguen
con el scraper anterior (ver `docs/roadmap.md`).

```python
from mlscraper.productos import Query, search_url
from mlscraper.productos.parsers import default_reader

url = search_url(Query("notebook gamer", condition="usado", sort="price_asc"), page=2)
page = default_reader().parse_listing_page(body, url)   # body: la página ya bajada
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

Las herramientas de desarrollo (pytest y ruff) se instalan aparte y su
configuración está en `pyproject.toml`:

```bash
pip install -e ".[dev]"
ruff check .
```

Ejecutar tests unitarios (excluye integration por defecto):

```bash
pytest tests/ -v
```

Ejecutar tests de integración (realizan requests reales a MercadoLibre):

```bash
pytest tests/ -v -m integration
```

Ejecutar todos los tests:

```bash
pytest tests/ -v -m ""
```

## 🧱 Capas

Las dependencias van siempre hacia adentro, y `tests/test_architecture.py`
falla si un módulo importa una capa que no le corresponde:

- `shared` y `domain` no importan ninguna otra capa ni librerías de red.
- `inmuebles` y `productos` son los núcleos: solo usan `shared`.
- `application` usa solo `domain` y los núcleos.
- `infrastructure` implementa los puertos; no conoce las interfaces.
- `bootstrap` arma los casos de uso con sus adaptadores.
- `interfaces` (CLI y dashboard) habla con `bootstrap` y `application`,
  nunca con `infrastructure`.

## 🗺️ Roadmap

- [x] Sort para el orden de los resultados
- [x] Scraper secundario que trae info extra de cada producto
- [x] Tests unitarios e integración (127 + 23)
- [x] CI/CD pipeline (GitHub Actions)
- [x] Clean Architecture (refactor completo)
- [ ] Input para elegir la cantidad de páginas a escrapear
- [ ] Gráfico de barras con la distribución del precio
- [ ] Export a Excel (xlsx)
- [ ] Docker support
- [ ] API REST para scraping on-demand
- [ ] Scheduled scraping (cron jobs)
- [ ] Base de datos (PostgreSQL/SQLite)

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
SERVER_CONFIG = {"port": 5004}
```

### No se devuelven resultados
**Problema:** El scraper retorna lista vacía o 0 productos

**Posibles causas:**
1. **MercadoLibre cambió su estructura HTML** → Actualizar selectores CSS en `MercadoLibreScraper`
2. **Rate limiting/bloqueo** → Agregar delays entre requests, rotar user agents
3. **Dominio de país inválido** → Verificar que el código de país exista en la tabla de países soportados
4. **Problemas de red** → Verificar conexión a internet

### ModuleNotFoundError
**Problema:** `ModuleNotFoundError: No module named 'dash'` (u otras dependencias)

**Solución:**
```bash
pip install -e . --upgrade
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
