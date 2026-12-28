# Roadmap — MercadoLibre Scraper

> Última actualización: 2026-12-28

## Hecho

### Inmuebles (núcleo nuevo)

- Especificación en [especificacion-inmuebles.md](especificacion-inmuebles.md) y
  pruebas compartidas en `spec/inmuebles`.
- Dos implementaciones a la par: el paquete Python `mlscraper.inmuebles` y el módulo
  Go de `go/`.
- Lectura por capas con respaldo (JSON embebido, JSON-LD, HTML), en listados
  y fichas.
- Gramática de URLs: búsqueda, páginas, orden, precio y ubicaciones de todo
  el país.
- Detección de bloqueos y política de ritmo configurable, con reintentos.
- CLI `ml-inmuebles`.

### Productos y autos (código anterior)

- Scraper de productos generales con paginación, y detalle de autos (año y
  kilómetros).
- Dashboard web con Dash y CLI interactiva.
- Exportación a CSV y conversión USD ↔ ARS con DolarAPI.

## En curso: ordenar el repositorio

El código anterior al núcleo de inmuebles no respeta las capas y la raíz no
tiene estructura. Se ordena en cinco pasos, un PR cada uno:

1. **Limpieza sin tocar comportamiento.** Archivos duplicados y generados
   fuera, configuración de herramientas en `pyproject.toml`, linter
   obligatorio en CI.
2. **Mudanza a un paquete.** Todo a `src/mlscraper/` por capas, instalable y
   con comandos (`ml-inmuebles`, `ml-productos`, `ml-dashboard`).
3. **Dependencias entre capas.** Logging fuera del dominio y la aplicación,
   una sola composición, y un test de arquitectura.
4. **Productos y autos con el patrón de inmuebles.** Núcleo sin red, parsers
   puros con fixtures, entidades tipadas y el mismo fetcher con ritmo.
5. **Dashboard nuevo**, para todo lo que el proyecto soporta.

## Después

- Ubicación de las tarjetas fuera de Capital Federal (hoy `city` queda con la
  zona).
- Total real de una búsqueda grande, separado de lo que el sitio deja
  recorrer.
- Filtros que hoy solo andan pegando la URL: baños, cocheras, superficie,
  antigüedad, apto crédito, varios barrios.
- Medir contra el sitio qué ritmo tolera.

## Ideas

- Exportar a Excel.
- Histórico de precios y alertas (necesita una base de datos).
- API REST.
- Docker.
