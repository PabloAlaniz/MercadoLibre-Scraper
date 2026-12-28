# mercadolibre-scraper/go

El núcleo de inmuebles de MercadoLibre Argentina, en Go. Hace lo mismo que la
implementación Python de este repo y se prueba contra los mismos archivos
(`spec/inmuebles`). La especificación está en
[docs/especificacion-inmuebles.md](../docs/especificacion-inmuebles.md).

No usa la red: recibe los bytes de una página y devuelve datos. Bajar la
página y esperar entre pedidos queda en tu código; el paquete te dice cuánto
esperar (`Pace`) y cómo reconocer un bloqueo (`IsVerificationURL`).

```bash
go get github.com/pabloalaniz/mercadolibre-scraper/go
```

```go
import (
	"github.com/pabloalaniz/mercadolibre-scraper/go/inmuebles"
	"github.com/pabloalaniz/mercadolibre-scraper/go/inmuebles/parsers"
)

// 1. Armar la URL de una búsqueda.
u, err := inmuebles.SearchURL(inmuebles.Query{
	Operation:    inmuebles.OperationRent,
	PropertyType: "departamentos",
	Location:     "capital-federal/palermo",
	Rooms:        &inmuebles.Count{Exact: 2},
	Sort:         inmuebles.SortPriceAsc,
}, 1)

// 2. Bajar la página con tu propio cliente HTTP (body es []byte).

// 3. Leerla.
reader := parsers.Default()
page, err := reader.ParseListingPage(body, u)
for _, l := range page.Listings {
	fmt.Println(l.ID, l.Title, l.Price)
}

// 4. Leer una ficha.
listing, err := reader.ParseDetail(detailBody, page.Listings[0].URL)
```

## Paquetes

- `inmuebles`: el dominio (`Listing`, `Page`, `Query`…), la gramática de URLs
  (`SearchURL`, `SearchPageURL`, `SearchURLWithSort`, `ListingID`, `DetailURL`,
  `IsVerificationURL`), las ubicaciones conocidas (`Locations`), las interfaces de parser y las
  cadenas con respaldo (`ListingChain`, `DetailChain`). No depende de nada
  fuera de la biblioteca estándar.
- `inmuebles/parsers`: los parsers concretos (`State`, `JSONLD`, `HTML`) y
  `Default()`, que arma la cadena completa.

Cada página se lee por capas: si el JSON embebido (`state`) no está, responde
el JSON-LD y después el HTML. `Page.Fallback` y `Listing.Fallback` avisan
cuando no respondió la primera capa.

El paquete no baja páginas. Si al bajar una el sitio te redirige a una página
de verificación (inicio de sesión desde IPs de datacenter, o captcha después
de muchos pedidos seguidos), `IsVerificationURL` la reconoce por la URL
final: es un bloqueo (`ErrBlocked`), no un cambio de estructura.

## Ritmo de pedidos

`Pace` dice cuánto esperar antes de cada pedido y antes de reintentar una
página bloqueada. Vos bajás la página y dormís:

```go
pace, _ := inmuebles.PaceProfile(inmuebles.DefaultPace) // off, rapido, normal, cauto
blocked := false
for done := 0; ; done++ {
	time.Sleep(pace.Delay(done, blocked, rand.Float64()))
	body, finalURL := fetch(url) // tu código
	for attempt := 1; inmuebles.IsVerificationURL(finalURL); attempt++ {
		blocked = true
		wait, ok := pace.BlockWaitFor(attempt)
		if !ok {
			return inmuebles.ErrBlocked // sin reintentos: quedate con lo leído
		}
		time.Sleep(wait)
		body, finalURL = fetch(url)
	}
	// … leer body, pasar a la página siguiente o terminar
}
```

Los perfiles no están medidos contra el sitio: son un punto de partida
prudente. Los valores están en la especificación.

## Otra manera de leer

Para sumar otra manera de leer, implementá `inmuebles.ListingPageParser` o
`inmuebles.DetailParser` y agregala a tu cadena:

```go
reader := parsers.Default()
reader.Listings = append(reader.Listings, miParser{})
```

## Errores

- `inmuebles.ErrNoData`: la página no tiene datos reconocibles.
- `inmuebles.ErrInvalidQuery`: el sitio no puede expresar esa búsqueda.
- `inmuebles.ErrNotListing`: el id no es de un aviso.

## Tests

```bash
cd go && go test -race ./...
```
