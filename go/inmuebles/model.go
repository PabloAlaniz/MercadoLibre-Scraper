// Package inmuebles es el núcleo de los avisos inmobiliarios de MercadoLibre
// Argentina: los datos de un aviso, la gramática de URLs del sitio y la
// lectura de páginas por capas con respaldo.
//
// No usa la red: leer una página recibe bytes y devuelve datos. Bajar la
// página, esperar entre pedidos y detectar bloqueos es trabajo de quien usa
// el paquete. Los parsers concretos están en el subpaquete parsers.
//
// La especificación está en docs/especificacion-inmuebles.md y las pruebas
// compartidas con la implementación Python, en spec/inmuebles.
package inmuebles

import "errors"

// PageSize es la cantidad de avisos por página de resultados.
const PageSize = 48

// MaxPages es la cantidad de páginas que el sitio muestra de una búsqueda,
// tenga los resultados que tenga. Para ver el resto hay que partirla, por
// ejemplo por precio.
const MaxPages = 42

// Operaciones, con el nombre que usa la URL de búsqueda.
const (
	OperationSale     = "venta"
	OperationRent     = "alquiler"
	OperationTempRent = "alquiler-temporario"
)

// Monedas.
const (
	CurrencyARS = "ARS"
	CurrencyUSD = "USD"
)

// Nombres de los parsers.
const (
	ParserState  = "state"
	ParserJSONLD = "jsonld"
	ParserHTML   = "html"
)

var (
	// ErrNoData indica que la página no tiene datos reconocibles.
	ErrNoData = errors.New("mercadolibre: la página no tiene datos reconocibles")
	// ErrInvalidQuery indica una búsqueda que el sitio no puede expresar.
	ErrInvalidQuery = errors.New("mercadolibre: búsqueda inválida")
	// ErrNotListing indica un id o una URL que no es de un aviso.
	ErrNotListing = errors.New("mercadolibre: no es un aviso")
	// ErrInvalidPace indica una política de ritmo que no tiene sentido.
	ErrInvalidPace = errors.New("mercadolibre: ritmo inválido")
	// ErrBlocked indica que el sitio no respondió el pedido: lo mandó a una
	// página de verificación (inicio de sesión o captcha). El paquete no baja
	// páginas; es para quien las baja (ver IsVerificationURL).
	ErrBlocked = errors.New("mercadolibre: el sitio pidió una verificación en vez de responder")
)

// Price es un monto en una moneda.
type Price struct {
	Amount   float64 `json:"amount"`
	Currency string  `json:"currency,omitempty"`
}

// Features son las características de un aviso. Nil es «no informado», que
// no es lo mismo que cero.
type Features struct {
	TotalAreaM2   *float64 `json:"total_area_m2,omitempty"`
	CoveredAreaM2 *float64 `json:"covered_area_m2,omitempty"`
	Rooms         *int     `json:"rooms,omitempty"`
	Bedrooms      *int     `json:"bedrooms,omitempty"`
	Bathrooms     *int     `json:"bathrooms,omitempty"`
	ParkingSpaces *int     `json:"parking_spaces,omitempty"`
	AgeYears      *int     `json:"age_years,omitempty"`
	// Other es el resto de la tabla de características, como la nombra el sitio.
	Other map[string]string `json:"other,omitempty"`
}

// Location es la ubicación de un aviso.
type Location struct {
	Address      string   `json:"address,omitempty"`
	Neighborhood string   `json:"neighborhood,omitempty"`
	City         string   `json:"city,omitempty"`
	State        string   `json:"state,omitempty"`
	Text         string   `json:"text,omitempty"` // el texto original del sitio
	Lat          *float64 `json:"lat,omitempty"`
	Lon          *float64 `json:"lon,omitempty"`
}

// Listing es un aviso inmobiliario.
type Listing struct {
	ID           string   `json:"id,omitempty"` // "MLA" y el número
	URL          string   `json:"url,omitempty"`
	Title        string   `json:"title,omitempty"`
	PropertyType string   `json:"property_type,omitempty"` // el nombre de la URL: departamentos, casas…
	Operation    string   `json:"operation,omitempty"`
	Development  bool     `json:"development"` // un emprendimiento
	Price        *Price   `json:"price,omitempty"`
	Expenses     *Price   `json:"expenses,omitempty"`
	Features     Features `json:"features,omitzero"`
	Amenities    []string `json:"amenities,omitempty"`
	Location     Location `json:"location,omitzero"`
	Seller       string   `json:"seller,omitempty"`
	Photos       []string `json:"photos,omitempty"`
	Description  string   `json:"description,omitempty"`
	// Parser es el parser que leyó el aviso; en una cadena, el primero que
	// respondió.
	Parser string `json:"parser,omitempty"`
	// Fallback indica que no respondió el primer parser de la cadena.
	Fallback bool `json:"fallback,omitempty"`
}

// Paging es la paginación de una búsqueda.
type Paging struct {
	Total int `json:"total"`
	Pages int `json:"pages"`
	Page  int `json:"page"`
}

// Page es una página de resultados.
type Page struct {
	Listings []Listing `json:"listings"`
	Paging   Paging    `json:"paging"`
	Parser   string    `json:"parser,omitempty"`
	// Fallback indica que no respondió el primer parser de la cadena: suele
	// ser la primera señal de que el sitio cambió.
	Fallback bool `json:"fallback,omitempty"`
}

// ListingPageParser lee una página de resultados de una sola manera.
// Sin datos reconocibles devuelve ErrNoData.
type ListingPageParser interface {
	Name() string
	ParseListingPage(body []byte, pageURL string) (Page, error)
}

// DetailParser lee la ficha de un aviso de una sola manera. Sin datos
// reconocibles devuelve ErrNoData.
type DetailParser interface {
	Name() string
	ParseDetail(body []byte, pageURL string) (Listing, error)
}
