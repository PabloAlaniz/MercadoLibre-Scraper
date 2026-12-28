// Package parsers tiene los parsers concretos de MercadoLibre Inmuebles y la
// cadena por defecto. Cada parser lee la página de una sola manera:
//
//   - State: el JSON embebido en la página (el más completo).
//   - JSONLD: los bloques application/ld+json.
//   - HTML: el marcado de la ficha.
//
// Sumar una manera de leer es escribir otro parser y agregarlo a una cadena;
// los existentes no cambian.
package parsers

import "github.com/pabloalaniz/mercadolibre-scraper/go/inmuebles"

// Reader lee listados y fichas con una cadena de parsers para cada uno.
type Reader struct {
	Listings inmuebles.ListingChain
	Details  inmuebles.DetailChain
}

// Default arma el lector con todos los parsers, del más completo al más
// simple.
func Default() Reader {
	return Reader{
		Listings: inmuebles.ListingChain{State{}, JSONLD{}},
		Details:  inmuebles.DetailChain{State{}, JSONLD{}, HTML{}},
	}
}

// ParseListingPage lee una página de resultados.
func (r Reader) ParseListingPage(body []byte, pageURL string) (inmuebles.Page, error) {
	return r.Listings.ParseListingPage(body, pageURL)
}

// ParseDetail lee la ficha de un aviso.
func (r Reader) ParseDetail(body []byte, pageURL string) (inmuebles.Listing, error) {
	return r.Details.ParseDetail(body, pageURL)
}

var (
	_ inmuebles.ListingPageParser = State{}
	_ inmuebles.DetailParser      = State{}
	_ inmuebles.ListingPageParser = JSONLD{}
	_ inmuebles.DetailParser      = JSONLD{}
	_ inmuebles.DetailParser      = HTML{}
)

func pagesFor(total int) int { return (total + inmuebles.PageSize - 1) / inmuebles.PageSize }
