# Especificación: inmuebles de MercadoLibre

> Estado: **aprobada el 27/12/2026** e implementada en Go y en Python.
> Relevada contra el sitio el 27 y el 28/12/2026 (Argentina,
> `mercadolibre.com.ar`).

Este documento define qué sabe hacer el núcleo de inmuebles y qué resultado
tiene que dar. Hay dos implementaciones del mismo núcleo, una en Go y otra en
Python, y las dos se prueban contra los mismos archivos.

## 1. Alcance

- Avisos de inmuebles de MercadoLibre Argentina: búsquedas y fichas.
- Solo páginas HTML públicas. No se usa la API, ni login, ni cuentas.
- No se leen datos de contacto del anunciante (teléfonos, WhatsApp, emails).
- Queda afuera por ahora: autos, productos generales y otros países. El
  diseño les deja lugar (ver 2.3).

## 2. Arquitectura

Vale igual para Go y para Python.

### 2.1 Capas

Las dependencias apuntan hacia adentro: cada capa conoce solo a las de más
abajo en esta lista.

1. **Dominio**: los datos (`Listing`, `Price`, `Location`, `Features`,
   `Paging`, `Query`) y sus reglas. No importa nada de afuera.
2. **Casos de uso**: funciones puras sobre el dominio.
   - armar la URL de una búsqueda;
   - reconocer la URL de una ficha y sacar su id;
   - leer una página de resultados (bytes → avisos + paginación);
   - leer una ficha (bytes → aviso).
3. **Parsers**: cada uno sabe leer una página de una sola manera y cumple una
   interfaz chica (`ListingPageParser`, `DetailParser`).
4. **Adaptadores** (solo Python, y solo fuera del núcleo): pedidos HTTP,
   exportar a CSV, dashboard, cotización del dólar.

### 2.2 El núcleo no usa la red

Leer una página recibe bytes y devuelve datos. Bajar la página, esperar entre
pedidos y reintentar es trabajo de quien usa el núcleo: en Python, la
aplicación de este repo; en portero, sus propios fetchers. Así el núcleo se
prueba sin red.

El núcleo sí sabe **cuánto** conviene esperar: la política de ritmo
(sección 4.5) es solo datos y cuentas. Quien baja páginas le pregunta cuánto
esperar y duerme él.

### 2.3 Principios

- **Responsabilidad única**: armar URLs, leer listados y leer fichas son
  piezas separadas; cada parser lee un solo formato.
- **Abierto/cerrado**: sumar un parser es agregarlo a la cadena; sumar una
  vertical (autos) es un paquete nuevo al lado de `inmuebles`. Nada de lo
  existente se modifica.
- **Sustitución**: todos los parsers de listado devuelven el mismo tipo y
  cumplen las mismas garantías (sección 6), así la cadena no distingue cuál
  respondió.
- **Interfaces chicas**: quien solo arma URLs no depende de los parsers.
- **Inversión de dependencias**: los casos de uso dependen de las interfaces
  de parser, no de un parser concreto; la cadena se arma en la raíz de
  composición.

### 2.4 Lectura por capas con respaldo

Cada página se lee con una cadena de parsers, del más completo al más simple.
Si uno no encuentra sus datos, se prueba el siguiente. El resultado dice qué
parser respondió y si fue un respaldo: es la primera señal de que el sitio
cambió.

Listado:

1. `state`: el JSON embebido en la página (`_n.ctx.r`). Trae los 48 avisos
   con id, URL, precio, moneda, características, ubicación, foto y la
   paginación. **Verificado.**
2. `jsonld`: el bloque `application/ld+json` con `@graph` de
   `RealEstateListing`. Trae título, precio, moneda, URL, foto y ciudad; no
   trae ambientes ni superficie. **Verificado.**
3. `html`: las tarjetas del HTML (`.poly-card`). Trae lo mismo que `state`:
   encabezado, título, URL, precio, características, ubicación, una foto y
   la paginación. **Verificado**: en seis páginas reales da los mismos 48
   avisos que `state`, campo por campo.

Ficha:

1. `state`: el JSON embebido de la ficha: precio, características, ubicación
   con coordenadas, anunciante, galería y descripción. **Verificado.**
2. `jsonld`: el bloque `Product` (título, precio, moneda, id, foto).
   **Verificado.**
3. `html`: título, subtítulo, descripción, tabla de características y
   coordenadas. **Verificado.**

Los parsers de una ficha se complementan: lo que no trae uno se completa con
el siguiente.

Tres reglas cuidan que un cambio del sitio no pase por un resultado bueno:

- Un dato con un tipo que no es el esperado (un texto donde iba un número,
  una lista donde iba un objeto) se pierde solo: el resto del aviso y de la
  página se lee igual.
- Si la página trae resultados y una capa no puede leer ninguno, esa capa da
  «sin datos» y se prueba la siguiente. Una búsqueda sin resultados es otra
  cosa: una lista vacía.
- En un listado de cinco avisos o más, la capa que responde tiene que traer
  precio en al menos uno de cada cinco. Si no, se prueba la siguiente; si
  ninguna los trae, se devuelve lo que leyó la primera que respondió.

## 3. Organización del repositorio

```text
spec/inmuebles/
  fixtures/        páginas reales guardadas (.html.gz) y una página sin datos
  fixtures.json    qué es cada fixture (listado o ficha) y su URL
  expected/        el resultado esperado de cada fixture, por parser
  urls.json        búsquedas y fichas con la URL o el id que les corresponde
  pace.json        perfiles de ritmo y cuánto se espera en cada caso
  tolerance.json   páginas mínimas con datos rotos y lo que se lee de cada una
  locations.json   ubicaciones conocidas: las zonas del sitio y sus ciudades o barrios
go/                módulo Go `github.com/pabloalaniz/mercadolibre-scraper/go`: el núcleo, sin red
src/mlscraper/     paquete Python: en `inmuebles/`, el mismo núcleo sin red; en las otras
                   capas, los casos de uso, el adaptador HTTP y el comando `ml-inmuebles`
docs/
```

El código y los archivos de `spec/` usan nombres en inglés; la documentación
va en español.

## 4. Gramática de URLs

### 4.1 Hosts

- Búsquedas: `inmuebles.mercadolibre.com.ar`.
- Fichas: el host del tipo de inmueble (`departamento.`, `casa.`, `ph.`…).
  Cualquier subdominio de `mercadolibre.com.ar` es del sitio.

### 4.2 Búsqueda

```text
https://inmuebles.mercadolibre.com.ar/{tipo}/{operación}/{dormitorios}/{ambientes}/{ubicación}/{sufijo}
```

Todos los segmentos menos la operación son opcionales, en ese orden.

- **Tipo**: `departamentos`, `casas`, `ph`, `terrenos-lotes`, `oficinas`,
  `quintas`. Los seis están verificados contra el sitio.
- **Operación**: `venta`, `alquiler`, `alquiler-temporario`.
- **Dormitorios**: `sin-dormitorios`, `1-dormitorio`, `2-dormitorios`,
  `3-dormitorios`, `mas-de-4-dormitorios`.
- **Ambientes**: `1-ambiente`, `2-ambientes`, `3-ambientes`,
  `mas-de-3-ambientes`.
- **Ubicación**: jerárquica, de zona a ciudad o barrio:
  `capital-federal/palermo`, `bsas-gba-norte/tigre`, `cordoba/villa-carlos-paz`.
  Las zonas son las provincias, con Buenos Aires partida en `capital-federal`,
  `bsas-gba-norte`, `bsas-gba-oeste`, `bsas-gba-sur`, `bsas-costa-atlantica`
  y `buenos-aires-interior`. `locations.json` tiene las 28 zonas y las
  ciudades (o, en Capital Federal, los barrios) que el sitio ofrecía como
  filtro en las búsquedas de venta el 28/12/2026. Es una lista de ayuda: una
  búsqueda acepta cualquier ruta del sitio, esté o no en la lista.
- **Sufijo**: filtros pegados, en este orden, cerrados con `_NoIndex_True`:
  - página: `_Desde_{n}`, con n = (página − 1) × 48 + 1;
  - orden: `_OrderId_PRICE` (menor precio) o `_OrderId_PRICE*DESC`;
  - precio: `_PriceRange_{mín}{moneda}-{máx}{moneda}`, moneda `ARS` o `USD`.

Ejemplo:

```text
/departamentos/venta/2-ambientes/capital-federal/palermo/_Desde_49_OrderId_PRICE_PriceRange_100000USD-120000USD_NoIndex_True
```

Hechos verificados:

- Cada página trae 48 avisos.
- El sitio muestra hasta 42 páginas de una búsqueda, tenga los resultados que
  tenga (`MaxPages` / `MAX_PAGES`). Para ver el resto hay que partirla, por
  ejemplo por precio.
- El filtro de precio convierte entre monedas: un rango en pesos trae también
  avisos publicados en dólares.
- No existe orden por fecha de publicación (solo relevancia y precio).

### 4.3 Página de una búsqueda a partir de su URL

Una búsqueda también puede venir como URL, por ejemplo pegada del navegador.
`SearchPageURL` (Go) y `search_page_url` (Python) devuelven la URL de otra
página de esa misma búsqueda:

- la URL tiene que ser del host de búsqueda y tener ruta;
- se conservan la ruta, los filtros y el orden;
- se descartan la página que traía (`_Desde_N`), la query y el fragmento;
- una ruta con espacios o con `%` no es una búsqueda.

`SearchURLWithSort` / `search_url_with_sort` devuelven la primera página de
esa búsqueda con un orden; si la URL ya trae uno, se conserva (casos en
`search_sort` e `invalid_search_sort`).

`SearchOperation` / `search_operation` dicen la operación que nombra la URL
(vacío si no nombra ninguna). Los casos están en `urls.json`: `search_page`,
`not_search` e `invalid_search_page`.

### 4.4 Página de verificación

Cuando el sitio no quiere responder un pedido, redirige a una página de
verificación en `www.mercadolibre.com.ar`. Se vieron dos:

- `/gz/account-verification?go=…`: pide iniciar sesión. Aparece en el primer
  pedido desde IPs de datacenter.
- `/captcha/wall/web-risk-verification?go_url=…`: pide resolver un captcha.
  Apareció el 28/12/2026 después de unas 40 páginas pedidas en pocos minutos
  desde una IP residencial, con 3 segundos entre pedidos.

No son una búsqueda ni una ficha, y tampoco un cambio de estructura: son un
bloqueo. `IsVerificationURL` / `is_verification_url` las reconocen por la URL
final (casos en `verification` y `not_verification`). El núcleo no baja
páginas: quien las baja usa esta función para informar el bloqueo
(`ErrBlocked` / `BlockedError`).

### 4.5 Ritmo de pedidos

`Pace` es la política para no caer en el bloqueo y para salir de él. No baja
páginas ni duerme: responde dos preguntas.

- **Cuánto esperar antes del próximo pedido** (`Delay` / `delay`): una pausa
  sorteada entre un mínimo y un máximo; cada N pedidos, un descanso más
  largo; después de un bloqueo, todo multiplicado por un factor el resto de
  la corrida. Antes del primer pedido no se espera.
- **Cuánto esperar antes de volver a pedir una página bloqueada**
  (`BlockWaitFor` / `block_wait_for`): una espera que crece en cada
  reintento, con tope; cuando se acaban los reintentos, se corta y se
  devuelve lo leído.

El azar entra como un número entre 0 y 1 que pasa quien llama; así las
cuentas son las mismas en los dos lenguajes y se prueban con casos fijos
(`pace.json`).

Perfiles, en segundos:

| Perfil | Pausa | Descanso | Tope de páginas | Reintentos | Espera ante bloqueo |
| --- | --- | --- | --- | --- | --- |
| `off` | 0 | no | no | 0 | no |
| `rapido` | 2 a 4 | 15 a 30 cada 20 pedidos | no | 2 | 5 y 15 min |
| `normal` (por defecto) | 4 a 9 | 30 a 60 cada 10 pedidos | no | 3 | 5, 15 y 45 min |
| `cauto` | 8 a 20 | 60 a 120 cada 5 pedidos | 20 | 3 | 15, 45 y 120 min |

Cada valor se puede cambiar. Una política sin sentido (máximo menor que el
mínimo, reintentos sin espera…) da el error «ritmo inválido».

Lo que se vio el 28/12/2026, desde una IP residencial: unas 40 páginas en
pocos minutos con 3 segundos fijos entre pedidos terminaron en el captcha, y
dos horas después la IP seguía bloqueada. Los perfiles son más lentos que
eso, pero **ninguno está medido contra el sitio**: son un punto de partida
prudente. Las esperas ante un bloqueo sirven para uno corto; de uno como el
de ese día no se sale reintentando en la misma corrida.

La aplicación Python la aplica con `PacedFetcher`, que envuelve al adaptador
HTTP: espera, reintenta y, la primera vez, visita la portada. El adaptador
usa una sola sesión con cookies y manda la página anterior como `Referer`.

### 4.6 Ficha

```text
https://{tipo}.mercadolibre.com.ar/MLA-{número}-{slug}-_JM
```

- El id del aviso es `MLA{número}`.
- Con solo el id alcanza: `https://inmueble.mercadolibre.com.ar/MLA-{número}-_JM`
  devuelve la ficha.
- Una URL es una ficha solo si esa es su ruta completa; el id en la query o
  en otra parte de la ruta no cuenta.

## 5. Modelo de datos

Es el formato de los archivos de `spec/inmuebles/expected/`. Los campos sin
dato no aparecen (salvo `development`, que siempre está).

Aviso:

- `id`: `MLA` y el número.
- `url`: la ficha, sin query ni fragmento.
- `title`.
- `property_type`: el tipo con el nombre que usa la URL de búsqueda
  (`departamentos`, `casas`, `ph`, `terrenos-lotes`, `oficinas`, `quintas`); si no es
  uno conocido, la palabra del sitio en minúsculas.
- `operation`: `venta`, `alquiler` o `alquiler-temporario`.
- `development`: verdadero si es un emprendimiento.
- `price` y `expenses`: `{ "amount": número, "currency": "ARS" | "USD" }`.
- `features`: `total_area_m2`, `covered_area_m2`, `rooms`, `bedrooms`,
  `bathrooms`, `parking_spaces`, `age_years` y `other` (el resto de la tabla,
  tal como lo nombra el sitio).
- `amenities`: las características con valor «Sí», ordenadas alfabéticamente.
  Las que dicen «No» se descartan.
- `location`: `address`, `neighborhood`, `city`, `state`, `text` (el texto
  original), `lat`, `lon`.
- `seller`: nombre del anunciante. Solo sale de la ficha: en la tarjeta del
  listado ese lugar a veces trae una etiqueta («Excelente atención») y no un
  nombre.
- `photos`: URLs `https` de las fotos, en el orden de la galería.
- `description`: texto plano, una línea por párrafo.
- `parser`: `state`, `jsonld` o `html`.

Reglas de lectura:

- **Números**: «1.200» es 1200 y «45,5» es 45.5.
- **Ubicación en la tarjeta** («Gascon Al 1100, Palermo, Capital Federal»):
  la última parte es la ciudad, la anterior el barrio y el resto la dirección.
  Fuera de Capital Federal el sitio arma el texto con otros niveles («Av.
  Maipú Al 3100, Olivos, Vicente López, Bs.As. G.B.A. Norte»): la regla es la
  misma, así que `city` queda con la zona y `neighborhood` con el partido. El
  texto original siempre está en `text`.
- **Precio en la tarjeta HTML**: el monto vigente; «US$» es `USD` y «$», `ARS`.
- **Páginas**: el total que informa la página dividido 48, hasta 42.
- **Ubicación en la ficha** («Libertador Al 2100, Palermo, Capital Federal,
  Capital Federal»): termina en ciudad y provincia.
- **Antigüedad**: «45 años» es 45 y «A estrenar» es 0.
- **Fotos**: `https://http2.mlstatic.com/D_NQ_NP_{id de la foto}-O.webp`.

Página de resultados:

```json
{
  "listings": [],
  "paging": { "total": 1157, "pages": 25, "page": 2 },
  "parser": "state",
  "fallback": false
}
```

Cuando ningún parser encuentra datos, el resultado esperado es
`{ "error": "no_data" }`.

## 6. Garantías

Las cumple cualquier parser y las verifican los tests de los dos lenguajes.

- Cada aviso tiene `id` y `url`, y el id que se saca de la URL es el mismo.
- No hay ids repetidos en una página.
- La paginación informa el total; es 0 solo si la búsqueda no tiene
  resultados.
- Una página sin datos reconocibles da el error «sin datos», nunca una página
  vacía ni un fallo no controlado.
- Una búsqueda que el sitio no puede expresar da el error «búsqueda
  inválida»; no se ignora el filtro en silencio.
- Leer la misma página dos veces da el mismo resultado.
- Las coordenadas vienen las dos o ninguna, y son números finitos.
- Una medida o cantidad mayor que mil millones no se toma como tal.
- Paginar una URL que ya salió de paginar da la misma URL.

## 7. Pruebas compartidas

- `fixtures/`: tres páginas reales del 27/12/2026 (dos listados y una ficha)
  y `sin_datos.html`, escrita a mano.
- Las pruebas también quitan el estado embebido y el JSON-LD de los listados
  para comprobar que la tercera capa (`html`) devuelve los mismos avisos.
- `expected/{fixture}.{parser}.json`: lo que tiene que devolver cada parser
  por separado, y `{fixture}.chain.json`: lo que devuelve la cadena completa.
  En la ficha, la cadena completa cada campo con el primer parser que lo trae.
- `tolerance.json`: páginas mínimas, escritas a mano, con datos rotos o
  inesperados, y cuántos avisos, cuántos precios y qué capa tienen que salir.
- `urls.json`: búsquedas válidas con su URL, búsquedas inválidas con el
  motivo, fichas con su id, ids con su URL y URLs que no son fichas.
- Go y Python recorren esos archivos; un cambio de comportamiento se hace
  primero ahí y después en las dos implementaciones.

Los archivos de `expected/` se escribieron una vez con un script descartable
y se revisaron cruzando parsers: en los dos listados, `state` y `jsonld` dan
los mismos 48 ids, precios y paginación; en la ficha, `state` y `html` dan el
mismo título, descripción, características, comodidades y expensas.

## 8. Repositorio público

- Los fixtures son páginas públicas de terceros: se guardan las mínimas
  necesarias y se les quitan las claves que el sitio embebe (por ejemplo, la
  de mapas).
- Nada de credenciales, tokens ni datos personales en código, fixtures,
  commits o issues.
- A los fixtures se les quitan también los identificadores de sesión y de
  seguimiento que el sitio pone en cada respuesta.

## 9. Decisiones tomadas

1. **Módulo Go**: `github.com/pabloalaniz/mercadolibre-scraper/go`.
2. **Idioma**: código y archivos de `spec/` en inglés; documentación en español.
3. **Python**: el núcleo va en `src/mlscraper/inmuebles/`; los casos de uso y el
   adaptador HTTP, en las capas que ya tenía la aplicación.
4. **Ubicaciones**: las 28 zonas del sitio con sus ciudades; en Capital
   Federal, los barrios. No se guarda un tercer nivel (barrios de otras
   ciudades).
5. **Parser `html` del listado**: tercera capa, después de `state` y `jsonld`.
6. **Licencia**: MIT, en el archivo `LICENSE`.

## 10. Pendiente de relevar

- El ritmo que el sitio tolera: los perfiles de la sección 4.5 no están
  medidos.

- La lectura de la ubicación de una tarjeta fuera de Capital Federal (ver las
  reglas de lectura): hoy `city` y `neighborhood` no siguen la jerarquía del
  sitio.
- El total real de una búsqueda grande: `state` informa 2.000 (lo que el
  sitio deja recorrer) y `jsonld` y `html`, el total que muestra la página.
