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
- El recorrido de páginas, el ritmo y los errores son comunes a inmuebles y
  productos (`mlscraper.shared` y los servicios de aplicación).

### Productos y vehículos

- Núcleo `mlscraper.productos`: gramática de URLs, resultados y fichas, con
  lectura por capas.
- CLI `ml-productos` y dashboard web sobre ese núcleo, con el mismo ritmo de
  pedidos que inmuebles.
- Exportación a CSV y precios en pesos y dólares con DolarAPI.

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

Hechos los pasos 1 a 4. Falta el 5.

## Hecho: endurecer

- Formato obligatorio y todas las reglas del linter, con una lista corta de
  excepciones en `pyproject.toml`.
- Tipos en todo el paquete, verificados en CI con mypy estricto.
- Los casos de uso piden puertos y no lectores concretos; el test de
  arquitectura lo verifica.
- Tope de complejidad por función, una sola cadena de lectura por capas y
  errores que no se pierden.
- golangci-lint para el módulo Go.

## En curso: dashboard nuevo

1. Historial de precios: cada corrida de una búsqueda se puede guardar en la
   máquina del usuario y comparar con la anterior. Hecho.
2. Estadísticas de precio: mediana, rango habitual y publicaciones fuera de
   rango. Hecho.
3. Interfaz nueva, en reemplazo de la anterior. Hecho para productos y
   vehículos; faltan inmuebles y mostrar el historial.

## Pendiente de productos y vehículos

- **Respaldo en HTML para los resultados.** Hoy los resultados llegan en
  datos que la página carga por partes y el HTML del servidor no trae las
  tarjetas, así que la cadena tiene un solo parser. Falta comprobar qué
  recibe quien entra sin sesión y sumar el parser de HTML si corresponde.
- **Sin comprobar en el sitio:** la condición «nuevo», la combinación de
  orden, condición y página en una misma URL, y la búsqueda por texto libre
  en vehículos.
- **Fichas sin ejemplo propio:** las de publicaciones que no son de catálogo
  (por ejemplo, las de usados). Se leen con los mismos parsers, pero no hay
  una página de esas entre los casos de prueba.
- **Go.** El módulo Go solo tiene inmuebles; productos y vehículos están
  solo en Python.
- **Otros países.** Solo Argentina.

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
