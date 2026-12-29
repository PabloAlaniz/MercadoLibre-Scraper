# MercadoLibre Scraper

[![CI](https://github.com/PabloAlaniz/MercadoLibre-Scraper/actions/workflows/ci.yml/badge.svg)](https://github.com/PabloAlaniz/MercadoLibre-Scraper/actions/workflows/ci.yml)
[![Python 3.13+](https://img.shields.io/badge/python-3.13+-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

Cuánto sale algo en MercadoLibre Argentina, antes de ver qué comprar. Busca
productos, autos e inmuebles, calcula el precio habitual y ordena las
publicaciones de la más barata a la más cara. Se usa desde un dashboard web,
por línea de comandos o como librería de Python.

![Una búsqueda de productos en el dashboard: precio de referencia, cambio de moneda y relectura](docs/img/productos.gif)

## Qué hace

- **Dice cuánto sale**: el precio de referencia (la mediana) y el rango
  habitual de cada búsqueda.
- **Ordena y ubica cada precio**: de la más barata a la más cara, marcando
  cuál pide poco, lo habitual o mucho.
- **Pesos y dólares**: toda la página cambia de moneda con la cotización del día.
- **Recuerda**: guarda cada lectura en tu computadora y muestra qué cambió
  desde la anterior.
- **Exporta** cualquier búsqueda a CSV.

Solo cubre MercadoLibre Argentina.

## Empezar

Hace falta Python 3.13 o superior.

```bash
git clone https://github.com/PabloAlaniz/MercadoLibre-Scraper.git
cd MercadoLibre-Scraper
pip install -e ".[dashboard]"
ml-dashboard          # http://localhost:5003
```

Sin el dashboard alcanza con `pip install -e .`, que instala los comandos
`ml-productos` y `ml-inmuebles`.

## El dashboard

Atiende solo en tu computadora. La página de inicio lista las búsquedas que
ya hiciste, para volver a leerlas.

![La página de inicio, con las búsquedas guardadas](docs/img/inicio.png)

### Productos

La primera respuesta es el precio. Debajo, la lista ordenada: cada fila
muestra dónde cae su precio respecto del rango habitual.

### Autos

Suma año y kilómetros a cada publicación, y un gráfico de precio según
kilómetros: los puntos que quedan debajo de la nube piden menos que otros
autos con el mismo uso.

![Una búsqueda de autos: lista con año y kilómetros, y gráfico de precio según kilómetros](docs/img/autos.gif)

### Inmuebles

Busca por operación, tipo, zona y ambientes. Cada aviso muestra su precio
por metro cuadrado y, cuando la búsqueda abarca varios barrios, una tabla
los compara sobre un mismo eje.

![Una búsqueda de departamentos: precio por metro cuadrado y comparación por barrio](docs/img/inmuebles.gif)

![El metro cuadrado de cada barrio, del más barato al más caro](docs/img/barrios.png)

### Historial

Cada lectura se guarda y se compara con la anterior de la misma búsqueda:
qué es nuevo, qué bajó, qué subió y qué ya no aparece. Nada de esto sale de
tu máquina.

![Los cambios desde la lectura anterior, arriba de la lista](docs/img/cambios.png)

### En el teléfono

<img src="docs/img/movil.png" alt="El dashboard en una pantalla angosta" width="320">

## Línea de comandos

Los dos comandos imprimen un JSON por línea.

```bash
# Productos y vehículos
ml-productos "notebook gamer" --condition usado --sort price_asc --pages 2
ml-productos "toyota corolla" --vertical autos --csv

# Inmuebles: 2 ambientes en alquiler en Palermo
ml-inmuebles --operation alquiler --type departamentos \
    --location capital-federal/palermo --rooms 2 --pages 2

# La ficha de una publicación, por id o por URL
ml-inmuebles --detail MLA2293165695
```

- `--csv` guarda además los resultados en `data/<búsqueda>.csv` (productos).
- `--save` guarda la corrida en el historial de precios, el mismo que usa el
  dashboard.
- `--help` lista todas las opciones de cada comando.

## Límites

- MercadoLibre puede bloquear las búsquedas si se le pide mucho en poco
  tiempo. Los comandos esperan entre pedidos como lo haría una persona y, si
  el sitio bloquea, esperan más y reintentan; el dashboard avisa y deja
  volver a intentar.
- Los precios son los publicados al momento de la lectura.

## Para desarrollar

- [Guía técnica](docs/tecnico.md): arquitectura, uso como librería, ritmo de
  pedidos, configuración, tests y problemas frecuentes.
- [Especificación de inmuebles](docs/especificacion-inmuebles.md): URLs de
  búsqueda y lectura de listados y fichas.
- [Módulo Go](go/README.md): el núcleo de inmuebles como librería de Go.
- [Roadmap](docs/roadmap.md): lo hecho y lo que sigue.

## Licencia

MIT. Autor: Pablo Alaniz.
