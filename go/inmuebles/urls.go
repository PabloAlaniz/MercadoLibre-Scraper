package inmuebles

import (
	"fmt"
	"net/url"
	"regexp"
	"strings"
)

const (
	siteDomain    = "mercadolibre.com.ar"
	searchBaseURL = "https://inmuebles." + siteDomain
	detailBaseURL = "https://inmueble." + siteDomain
	searchHost    = "inmuebles." + siteDomain
	noIndex       = "_NoIndex_True"
	orderPrefix   = "_OrderId_"
)

// Órdenes de una búsqueda. El sitio no ordena por fecha de publicación.
const (
	SortRelevance = "relevance"
	SortPriceAsc  = "price_asc"
	SortPriceDesc = "price_desc"
)

// Count filtra por una cantidad (ambientes, dormitorios): exactamente Exact,
// o Min o más. Se usa uno solo de los dos.
type Count struct {
	Exact int `json:"exact,omitempty"`
	Min   int `json:"min,omitempty"`
}

// PriceRange filtra por precio. El sitio convierte entre monedas: un rango en
// pesos trae también avisos publicados en dólares.
type PriceRange struct {
	Min      int64  `json:"min"`
	Max      int64  `json:"max"`
	Currency string `json:"currency,omitempty"` // vacío: USD para venta, ARS para alquileres
}

// Query es una búsqueda, con los nombres que usa la URL del sitio.
type Query struct {
	Operation    string      `json:"operation"`               // obligatoria
	PropertyType string      `json:"property_type,omitempty"` // vacío: todos
	Location     string      `json:"location,omitempty"`      // ruta del sitio: capital-federal/palermo
	Rooms        *Count      `json:"rooms,omitempty"`
	Bedrooms     *Count      `json:"bedrooms,omitempty"`
	Price        *PriceRange `json:"price,omitempty"`
	Sort         string      `json:"sort,omitempty"` // vacío: relevance
}

var (
	operations    = map[string]bool{OperationSale: true, OperationRent: true, OperationTempRent: true}
	propertyTypes = map[string]bool{"departamentos": true, "casas": true, "ph": true, "terrenos-lotes": true, "oficinas": true, "quintas": true}
	sorts         = map[string]string{"": "", SortRelevance: "", SortPriceAsc: "_OrderId_PRICE", SortPriceDesc: "_OrderId_PRICE*DESC"}

	locationRe   = regexp.MustCompile(`^[a-z0-9]+(-[a-z0-9]+)*(/[a-z0-9]+(-[a-z0-9]+)*)*$`)
	detailPathRe = regexp.MustCompile(`^/MLA-(\d{6,})-[^/\\\s]*_JM$`)
	idRe         = regexp.MustCompile(`^MLA(\d{6,})$`)
	offsetRe     = regexp.MustCompile(`_Desde_\d+`)

	// verificationPaths son las páginas a las que el sitio manda un pedido
	// que no quiere responder: el inicio de sesión y el captcha.
	verificationPaths = []string{"/gz/account-verification", "/captcha/wall"}
)

func invalid(format string, a ...any) error {
	return fmt.Errorf("%w: %s", ErrInvalidQuery, fmt.Sprintf(format, a...))
}

// PropertyTypes devuelve los tipos de inmueble que admite una búsqueda.
func PropertyTypes() []string {
	return []string{"departamentos", "casas", "ph", "terrenos-lotes", "oficinas", "quintas"}
}

// SearchURL arma la URL de la página `page` (desde 1) de una búsqueda. Si el
// sitio no puede expresar la búsqueda devuelve ErrInvalidQuery.
func SearchURL(q Query, page int) (string, error) {
	if page < 1 {
		return "", invalid("la página empieza en 1 (%d)", page)
	}
	segs, err := pathSegments(q)
	if err != nil {
		return "", err
	}
	filters, err := searchFilters(q, page)
	if err != nil {
		return "", err
	}
	return searchBaseURL + "/" + strings.Join(segs, "/") + "/" + filters, nil
}

// pathSegments arma los segmentos de la ruta: tipo, operación, dormitorios,
// ambientes y ubicación.
func pathSegments(q Query) ([]string, error) {
	if !operations[q.Operation] {
		return nil, invalid("operación %q (venta, alquiler o alquiler-temporario)", q.Operation)
	}
	var segs []string
	if q.PropertyType != "" {
		if !propertyTypes[q.PropertyType] {
			return nil, invalid("tipo %q (opciones: %s)", q.PropertyType, strings.Join(PropertyTypes(), ", "))
		}
		segs = append(segs, q.PropertyType)
	}
	segs = append(segs, q.Operation)
	for _, c := range []struct {
		count     *Count
		one, many string
	}{{q.Bedrooms, "dormitorio", "dormitorios"}, {q.Rooms, "ambiente", "ambientes"}} {
		if c.count == nil {
			continue
		}
		seg, err := countSegment(*c.count, c.one, c.many)
		if err != nil {
			return nil, err
		}
		segs = append(segs, seg)
	}
	if q.Location != "" {
		if !locationRe.MatchString(q.Location) {
			return nil, invalid("ubicación %q (usá la ruta del sitio, p. ej. capital-federal/palermo)", q.Location)
		}
		segs = append(segs, q.Location)
	}
	return segs, nil
}

// searchFilters arma lo que va después de la ruta: página, orden y precio.
func searchFilters(q Query, page int) (string, error) {
	sort, ok := sorts[q.Sort]
	if !ok {
		return "", invalid("orden %q (relevance, price_asc o price_desc)", q.Sort)
	}
	filters := ""
	if page > 1 {
		filters = fmt.Sprintf("_Desde_%d", (page-1)*PageSize+1)
	}
	price, err := priceFilter(q)
	if err != nil {
		return "", err
	}
	if filters += sort + price; filters != "" {
		filters += noIndex
	}
	return filters, nil
}

// priceFilter arma el filtro de precio; sin moneda, dólares para venta y
// pesos para alquiler.
func priceFilter(q Query) (string, error) {
	if q.Price == nil {
		return "", nil
	}
	p := *q.Price
	if p.Min < 0 || p.Max <= 0 || p.Max < p.Min {
		return "", invalid("rango de precio %d-%d", p.Min, p.Max)
	}
	cur := p.Currency
	if cur == "" {
		cur = CurrencyARS
		if q.Operation == OperationSale {
			cur = CurrencyUSD
		}
	}
	if cur != CurrencyARS && cur != CurrencyUSD {
		return "", invalid("moneda %q (ARS o USD)", p.Currency)
	}
	return fmt.Sprintf("_PriceRange_%d%s-%d%s", p.Min, cur, p.Max, cur), nil
}

func countSegment(c Count, one, many string) (string, error) {
	switch {
	case c.Exact == 1 && c.Min == 0:
		return "1-" + one, nil
	case c.Exact > 1 && c.Exact <= 20 && c.Min == 0:
		return fmt.Sprintf("%d-%s", c.Exact, many), nil
	case c.Min >= 1 && c.Min <= 20 && c.Exact == 0:
		return fmt.Sprintf("mas-de-%d-%s", c.Min, many), nil
	}
	return "", invalid("%s: se admite un valor exacto o un mínimo, entre 1 y 20", many)
}

// splitSearchURL separa una URL de búsqueda del sitio en su ruta
// ("departamentos/alquiler/capital-federal") y sus filtros
// ("_OrderId_PRICE_PriceRange_…"), sin página ni _NoIndex_True.
func splitSearchURL(rawURL string) (path, filters string, ok bool) {
	u, err := url.Parse(strings.TrimSpace(rawURL))
	if err != nil || (u.Scheme != "https" && u.Scheme != "http") || strings.ToLower(u.Hostname()) != searchHost {
		return "", "", false
	}
	if strings.Contains(u.EscapedPath(), "%") {
		return "", "", false
	}
	path = strings.Trim(u.Path, "/")
	if i := strings.Index(path, "_"); i >= 0 {
		path, filters = strings.TrimRight(path[:i], "/"), path[i:]
	}
	if path == "" || strings.ContainsAny(path+filters, " \t\n\\") {
		return "", "", false
	}
	// Al quitar una marca puede quedar armada otra: se repite hasta que no cambie.
	for {
		next := strings.ReplaceAll(offsetRe.ReplaceAllString(filters, ""), noIndex, "")
		if next == filters {
			break
		}
		filters = next
	}
	if filters != "" && !strings.HasPrefix(filters, "_") {
		// Lo que queda no es un filtro: la URL no es de una búsqueda.
		return "", "", false
	}
	return path, filters, true
}

// SearchPageURL devuelve la URL de la página `page` (desde 1) de una búsqueda
// a partir de su URL, por ejemplo una pegada del navegador. Conserva los
// filtros y el orden de la URL, y descarta la página que traía, la query y el
// fragmento. Si no es una URL de búsqueda del sitio devuelve ErrInvalidQuery.
func SearchPageURL(searchURL string, page int) (string, error) {
	if page < 1 {
		return "", invalid("la página empieza en 1 (%d)", page)
	}
	path, filters, ok := splitSearchURL(searchURL)
	if !ok {
		return "", invalid("%q no es una URL de búsqueda", searchURL)
	}
	suffix := filters
	if page > 1 {
		suffix = fmt.Sprintf("_Desde_%d", (page-1)*PageSize+1) + filters
	}
	if suffix != "" {
		suffix += noIndex
	}
	return searchBaseURL + "/" + path + "/" + suffix, nil
}

// SearchURLWithSort devuelve la primera página de una búsqueda dada por su
// URL, con el orden pedido. Si la URL ya trae un orden, lo conserva. Un orden
// desconocido, o una URL que no es de búsqueda, devuelve ErrInvalidQuery.
func SearchURLWithSort(searchURL, sort string) (string, error) {
	order, ok := sorts[sort]
	if !ok {
		return "", invalid("orden %q (relevance, price_asc o price_desc)", sort)
	}
	path, filters, ok := splitSearchURL(searchURL)
	if !ok {
		return "", invalid("%q no es una URL de búsqueda", searchURL)
	}
	if !strings.Contains(filters, orderPrefix) {
		filters = order + filters
	}
	if filters != "" {
		filters += noIndex
	}
	return searchBaseURL + "/" + path + "/" + filters, nil
}

// SearchOperation devuelve la operación de una URL de búsqueda ("" si la URL
// no la dice). ok es false si no es una URL de búsqueda del sitio.
func SearchOperation(searchURL string) (operation string, ok bool) {
	path, _, ok := splitSearchURL(searchURL)
	if !ok {
		return "", false
	}
	for seg := range strings.SplitSeq(path, "/") {
		if operations[seg] {
			return seg, true
		}
	}
	return "", true
}

// IsSiteURL indica si rawURL es una URL absoluta del sitio (cualquier
// subdominio de mercadolibre.com.ar).
func IsSiteURL(rawURL string) bool {
	u, err := url.Parse(strings.TrimSpace(rawURL))
	if err != nil || (u.Scheme != "https" && u.Scheme != "http") {
		return false
	}
	h := strings.ToLower(u.Hostname())
	return h == siteDomain || strings.HasSuffix(h, "."+siteDomain)
}

// IsVerificationURL indica si rawURL es una de las páginas a las que el sitio
// manda un pedido que no quiere responder: pide iniciar sesión o resolver un
// captcha en vez de mostrar la búsqueda o la ficha. Quien baja páginas la
// reconoce por la URL final.
func IsVerificationURL(rawURL string) bool {
	if !IsSiteURL(rawURL) {
		return false
	}
	u, err := url.Parse(strings.TrimSpace(rawURL))
	if err != nil {
		return false
	}
	path := strings.TrimRight(u.Path, "/")
	for _, p := range verificationPaths {
		if path == p || strings.HasPrefix(path, p+"/") {
			return true
		}
	}
	return false
}

// ListingID devuelve el id de un aviso ("MLA2293165695") si rawURL es la
// ficha de un aviso: una URL del sitio cuya ruta completa es
// /MLA-<número>-<slug>-_JM. La query y el fragmento no cuentan.
func ListingID(rawURL string) (string, bool) {
	if !IsSiteURL(rawURL) {
		return "", false
	}
	u, err := url.Parse(strings.TrimSpace(rawURL))
	if err != nil || strings.Count(u.EscapedPath(), "/") != 1 {
		return "", false
	}
	m := detailPathRe.FindStringSubmatch(u.Path)
	if m == nil {
		return "", false
	}
	return "MLA" + m[1], true
}

// DetailURL devuelve la URL de la ficha de un aviso a partir de su id. Si el
// id no tiene la forma MLA<número> devuelve ErrNotListing.
func DetailURL(id string) (string, error) {
	m := idRe.FindStringSubmatch(strings.TrimSpace(id))
	if m == nil {
		return "", fmt.Errorf("%w: id %q (se espera MLA y el número)", ErrNotListing, id)
	}
	return detailBaseURL + "/MLA-" + m[1] + "-_JM", nil
}

// CanonicalURL vuelve absoluta una URL del sitio y le quita la query y el
// fragmento. Acepta la forma sin esquema que trae el listado
// ("departamento.mercadolibre.com.ar/MLA-…"). Si no es del sitio devuelve "".
func CanonicalURL(raw string) string {
	raw = strings.TrimSpace(raw)
	if raw == "" {
		return ""
	}
	if !strings.Contains(raw, "://") {
		raw = "https://" + raw
	}
	if !IsSiteURL(raw) {
		return ""
	}
	u, err := url.Parse(raw)
	if err != nil {
		return ""
	}
	return "https://" + strings.ToLower(u.Host) + u.EscapedPath()
}
