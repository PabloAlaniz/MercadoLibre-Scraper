# spec/productos

Casos compartidos del núcleo de productos y vehículos.

- `fixtures.json` y `fixtures/`: páginas de resultados y la URL de cada una.
- `expected/`: lo que cada parser tiene que leer de cada página, en
  `<página>.<parser>.json`.
- `urls.json`: búsquedas con la URL que les corresponde.

Las páginas de `fixtures/` son recortes de páginas reales, no las páginas
enteras.

- Resultados: conservan el paginado, el total y los primeros resultados tal
  como los serializa el sitio, sin los datos de seguimiento ni lo que no es
  un resultado.
- Fichas: conservan las partes del estado, el JSON-LD y el HTML que leen los
  parsers, con la descripción acortada. No llevan opiniones ni datos del
  vendedor cuando es un particular.
