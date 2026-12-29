// Package reading tiene las reglas de lectura que comparten los parsers:
// cómo se interpreta un número, un encabezado, una ubicación o la tabla de
// características. Son las reglas de docs/especificacion-inmuebles.md.
package reading

import (
	"regexp"
	"sort"
	"strconv"
	"strings"

	"github.com/pabloalaniz/mercadolibre-scraper/go/inmuebles"
)

var (
	spacesRe = regexp.MustCompile(`[\s\x{00a0}]+`)
	numberRe = regexp.MustCompile(`\d[\d.]*(?:,\d+)?`)
)

// Clean une los espacios (también los duros) y recorta los extremos.
func Clean(s string) string { return strings.TrimSpace(spacesRe.ReplaceAllString(s, " ")) }

// Lines limpia un texto conservando un párrafo por línea.
func Lines(s string) string {
	var out []string
	for l := range strings.SplitSeq(s, "\n") {
		if l = Clean(l); l != "" {
			out = append(out, l)
		}
	}
	return strings.Join(out, "\n")
}

// Number lee el primer número de un texto: «1.200» es 1200 y «45,5», 45.5.
func Number(s string) (float64, bool) {
	m := numberRe.FindString(s)
	if m == "" {
		return 0, false
	}
	v, err := strconv.ParseFloat(strings.ReplaceAll(strings.ReplaceAll(m, ".", ""), ",", "."), 64)
	return v, err == nil
}

// propertyTypes lleva el tipo del encabezado al nombre de la URL de búsqueda.
var propertyTypes = map[string]string{
	"departamento": "departamentos", "casa": "casas", "ph": "ph",
	"terreno": "terrenos-lotes", "oficina": "oficinas", "quinta": "quintas",
}

// Headline separa «Departamento en alquiler» en tipo y operación.
func Headline(h string) (propertyType, operation string) {
	low := strings.ToLower(Clean(h))
	typ := low
	if before, rest, found := strings.Cut(low, " en "); found {
		typ = before
		switch {
		case strings.Contains(rest, "tempor"):
			operation = inmuebles.OperationTempRent
		case strings.Contains(rest, "alquiler"):
			operation = inmuebles.OperationRent
		case strings.Contains(rest, "venta"):
			operation = inmuebles.OperationSale
		}
	}
	if t, ok := propertyTypes[typ]; ok {
		typ = t
	}
	return typ, operation
}

func parts(text string) []string {
	var out []string
	for p := range strings.SplitSeq(text, ",") {
		if p = Clean(p); p != "" {
			out = append(out, p)
		}
	}
	return out
}

// CardLocation lee la ubicación de una tarjeta del listado: la última parte
// es la ciudad, la anterior el barrio y el resto la dirección.
func CardLocation(text string) inmuebles.Location {
	loc := inmuebles.Location{Text: Clean(text)}
	p := parts(loc.Text)
	switch n := len(p); {
	case n >= 3:
		loc.Address, loc.Neighborhood, loc.City = strings.Join(p[:n-2], ", "), p[n-2], p[n-1]
	case n == 2:
		loc.Neighborhood, loc.City = p[0], p[1]
	case n == 1:
		loc.City = p[0]
	}
	return loc
}

// DetailLocation lee la ubicación de una ficha, que termina en ciudad y
// provincia.
func DetailLocation(text string) inmuebles.Location {
	loc := inmuebles.Location{Text: Clean(text)}
	p := parts(loc.Text)
	switch n := len(p); {
	case n >= 4:
		loc.Address, loc.Neighborhood, loc.City, loc.State = strings.Join(p[:n-3], ", "), p[n-3], p[n-2], p[n-1]
	case n == 3:
		loc.Neighborhood, loc.City, loc.State = p[0], p[1], p[2]
	case n == 2:
		loc.City, loc.State = p[0], p[1]
	}
	return loc
}

// maxCount es lo máximo que se acepta como medida o cantidad: lo que lo
// supera no es un dato de un aviso.
const maxCount = 1e9

// CardAttribute lee una característica de una tarjeta: «5 ambs.», «2 baños»,
// «400 m² totales», «35 m² cubiertos».
func CardAttribute(f *inmuebles.Features, s string) {
	low := strings.ToLower(Clean(s))
	v, ok := Number(low)
	if !ok || v > maxCount {
		return
	}
	n := int(v)
	switch {
	case strings.Contains(low, "m²") && strings.Contains(low, "cubiert"):
		f.CoveredAreaM2 = &v
	case strings.Contains(low, "m²"):
		f.TotalAreaM2 = &v
	case strings.Contains(low, "amb"):
		f.Rooms = &n
	case strings.Contains(low, "dorm"):
		f.Bedrooms = &n
	case strings.Contains(low, "baño"):
		f.Bathrooms = &n
	case strings.Contains(low, "cochera"):
		f.ParkingSpaces = &n
	}
}

// Spec es una fila de la tabla de características de una ficha.
type Spec struct{ Label, Value string }

// ApplySpecs vuelca la tabla de características en el aviso: las medidas van
// a Features, las expensas a Expenses, los «Sí» a Amenities (ordenadas), los
// «No» se descartan y el resto queda en Features.Other.
func ApplySpecs(li *inmuebles.Listing, specs []Spec) {
	for _, s := range specs {
		if label, value := Clean(s.Label), Clean(s.Value); label != "" && value != "" {
			applySpec(li, label, value)
		}
	}
	sort.Strings(li.Amenities)
}

func applySpec(li *inmuebles.Listing, label, value string) {
	f := &li.Features
	low, lowValue := strings.ToLower(label), strings.ToLower(value)
	v, isNum := Number(value)
	switch {
	case isNum && applyMeasure(f, low, v):
	case low == "antigüedad" && strings.Contains(lowValue, "estrenar"):
		zero := 0
		f.AgeYears = &zero
	case low == "expensas" && isNum && v != 0:
		cur := inmuebles.CurrencyARS
		if strings.Contains(value, "USD") || strings.Contains(value, "US$") {
			cur = inmuebles.CurrencyUSD
		}
		li.Expenses = &inmuebles.Price{Amount: v, Currency: cur}
	case lowValue == "sí":
		li.Amenities = append(li.Amenities, label)
	case lowValue == "no":
	default:
		if f.Other == nil {
			f.Other = map[string]string{}
		}
		f.Other[label] = value
	}
}

// applyMeasure guarda una medida o una cantidad de la tabla. Devuelve false
// si la fila no es una de ellas.
func applyMeasure(f *inmuebles.Features, low string, v float64) bool {
	if v > maxCount {
		return false
	}
	n := int(v)
	switch low {
	case "superficie total":
		f.TotalAreaM2 = &v
	case "superficie cubierta":
		f.CoveredAreaM2 = &v
	case "ambientes":
		f.Rooms = &n
	case "dormitorios":
		f.Bedrooms = &n
	case "baños":
		f.Bathrooms = &n
	case "cocheras":
		f.ParkingSpaces = &n
	case "antigüedad":
		f.AgeYears = &n
	default:
		return false
	}
	return true
}

// PhotoURL arma la URL de una foto a partir de su id.
func PhotoURL(id string) string { return "https://http2.mlstatic.com/D_NQ_NP_" + id + "-O.webp" }
