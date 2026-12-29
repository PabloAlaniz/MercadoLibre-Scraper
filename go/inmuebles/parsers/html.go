package parsers

import (
	"bytes"
	"regexp"
	"strings"

	"golang.org/x/net/html"
	"golang.org/x/net/html/atom"

	"github.com/pabloalaniz/mercadolibre-scraper/go/inmuebles"
	"github.com/pabloalaniz/mercadolibre-scraper/go/inmuebles/internal/reading"
)

// HTML lee el marcado de la página: en el listado, las tarjetas; en la ficha,
// título, subtítulo, descripción, tabla de características y coordenadas. No
// lee datos de contacto.
type HTML struct{}

// Name implementa los parsers.
func (HTML) Name() string { return inmuebles.ParserHTML }

var (
	geoRe   = regexp.MustCompile(`center=(-?\d+\.\d+)%2C(-?\d+\.\d+)`)
	photoRe = regexp.MustCompile(`/D_NQ_NP_(?:2X_)?([^/]+)-[A-Z]\.\w+$`)
)

// ParseListingPage implementa inmuebles.ListingPageParser.
func (p HTML) ParseListingPage(body []byte, _ string) (inmuebles.Page, error) {
	doc, err := html.Parse(bytes.NewReader(body))
	if err != nil {
		return inmuebles.Page{}, inmuebles.ErrNoData
	}
	page := inmuebles.Page{Parser: p.Name()}
	seen := map[string]bool{}
	for _, card := range findAll(doc, "poly-card") {
		li, ok := p.card(card)
		if !ok || seen[li.ID] {
			continue
		}
		seen[li.ID] = true
		page.Listings = append(page.Listings, li)
	}
	if len(page.Listings) == 0 {
		return inmuebles.Page{}, inmuebles.ErrNoData
	}
	total := len(page.Listings)
	if m := totalRe.FindStringSubmatch(nodeText(find(doc, "ui-search-search-result__quantity-results"))); m != nil {
		if v, ok := reading.Number(m[1]); ok && int(v) > total {
			total = int(v)
		}
	}
	page.Paging = inmuebles.Paging{Total: total, Pages: pagesFor(total), Page: 1}
	if v, ok := reading.Number(nodeText(find(doc, "andes-pagination__button--current"))); ok && v >= 1 {
		page.Paging.Page = int(v)
	}
	return page, nil
}

// card lee una tarjeta del listado; false si no es la de un aviso.
func (p HTML) card(card *html.Node) (inmuebles.Listing, bool) {
	link := find(card, "poly-component__title")
	if link == nil || link.DataAtom != atom.A {
		return inmuebles.Listing{}, false
	}
	u := inmuebles.CanonicalURL(attr(link, "href"))
	id, ok := inmuebles.ListingID(u)
	if !ok {
		return inmuebles.Listing{}, false
	}
	li := inmuebles.Listing{ID: id, URL: u, Title: reading.Clean(nodeText(link)), Parser: p.Name()}
	li.PropertyType, li.Operation = reading.Headline(nodeText(find(card, "poly-component__headline")))
	for _, pill := range findAll(card, "poly-pill__pill") {
		li.Development = li.Development || strings.EqualFold(reading.Clean(nodeText(pill)), "emprendimiento")
	}
	li.Price = cardPrice(card)
	for _, item := range findAll(card, "poly-attributes_list__item") {
		reading.CardAttribute(&li.Features, nodeText(item))
	}
	if loc := find(card, "poly-component__location"); loc != nil {
		li.Location = reading.CardLocation(nodeText(loc))
	}
	if pic := find(card, "poly-component__picture"); pic != nil && pic.DataAtom == atom.Img {
		if m := photoRe.FindStringSubmatch(attr(pic, "src")); m != nil {
			li.Photos = []string{reading.PhotoURL(m[1])}
		}
	}
	return li, true
}

// cardPrice lee el precio vigente de una tarjeta, con «US$» o «$».
func cardPrice(card *html.Node) *inmuebles.Price {
	current := find(card, "poly-price__current")
	if current == nil {
		return nil
	}
	v, ok := reading.Number(nodeText(find(current, "andes-money-amount__fraction")))
	if !ok || v == 0 {
		return nil
	}
	price := &inmuebles.Price{Amount: v}
	switch symbol := strings.ToUpper(reading.Clean(nodeText(find(current, "andes-money-amount__currency-symbol")))); {
	case strings.Contains(symbol, "U"):
		price.Currency = inmuebles.CurrencyUSD
	case strings.Contains(symbol, "$"):
		price.Currency = inmuebles.CurrencyARS
	}
	return price
}

// findAll devuelve, en orden, los elementos con la clase dada.
func findAll(n *html.Node, class string) []*html.Node {
	var out []*html.Node
	var walk func(n *html.Node)
	walk = func(n *html.Node) {
		if n.Type == html.ElementNode && hasClass(n, class) {
			out = append(out, n)
		}
		for c := n.FirstChild; c != nil; c = c.NextSibling {
			walk(c)
		}
	}
	walk(n)
	return out
}

// find devuelve el primer elemento con la clase dada, o nil.
func find(n *html.Node, class string) *html.Node {
	if n == nil {
		return nil
	}
	if n.Type == html.ElementNode && hasClass(n, class) {
		return n
	}
	for c := n.FirstChild; c != nil; c = c.NextSibling {
		if f := find(c, class); f != nil {
			return f
		}
	}
	return nil
}

func attr(n *html.Node, key string) string {
	for _, a := range n.Attr {
		if a.Key == key {
			return a.Val
		}
	}
	return ""
}

// detailNodes son las partes de una ficha que se leen del marcado.
type detailNodes struct {
	title, subtitle, description *html.Node
	specs                        []reading.Spec
}

// collect recorre el documento y se queda con el primer título, subtítulo y
// descripción, y con todas las filas de tablas.
func (d *detailNodes) collect(n *html.Node) {
	if n.Type == html.ElementNode {
		switch {
		case d.title == nil && n.DataAtom == atom.H1 && hasClass(n, "ui-pdp-title"):
			d.title = n
		case d.subtitle == nil && hasClass(n, "ui-pdp-subtitle"):
			d.subtitle = n
		case d.description == nil && hasClass(n, "ui-pdp-description__content"):
			d.description = n
		case n.DataAtom == atom.Tr:
			d.specs = append(d.specs, reading.Spec{Label: cellText(n, atom.Th), Value: cellText(n, atom.Td)})
		}
	}
	for c := n.FirstChild; c != nil; c = c.NextSibling {
		d.collect(c)
	}
}

// ParseDetail implementa inmuebles.DetailParser.
func (p HTML) ParseDetail(body []byte, pageURL string) (inmuebles.Listing, error) {
	doc, err := html.Parse(bytes.NewReader(body))
	if err != nil {
		return inmuebles.Listing{}, inmuebles.ErrNoData
	}
	var nodes detailNodes
	nodes.collect(doc)
	li := inmuebles.Listing{Title: reading.Clean(nodeText(nodes.title)), Parser: p.Name()}
	if li.Title == "" {
		return inmuebles.Listing{}, inmuebles.ErrNoData
	}
	li.URL = inmuebles.CanonicalURL(pageURL)
	if li.ID, _ = inmuebles.ListingID(li.URL); li.ID == "" {
		// El HTML no trae el id: sin la URL de la ficha no hay aviso que devolver.
		return inmuebles.Listing{}, inmuebles.ErrNoData
	}
	headline, _, _ := strings.Cut(nodeText(nodes.subtitle), "|")
	li.PropertyType, li.Operation = reading.Headline(headline)
	li.Description = reading.Lines(nodeText(nodes.description))
	reading.ApplySpecs(&li, nodes.specs)
	if m := geoRe.FindSubmatch(body); m != nil {
		li.Location.Lat, li.Location.Lon = coordinates(string(m[1]), string(m[2]))
	}
	return li, nil
}

func hasClass(n *html.Node, class string) bool {
	for _, a := range n.Attr {
		if a.Key != "class" {
			continue
		}
		for _, c := range strings.Fields(a.Val) {
			if c == class {
				return true
			}
		}
	}
	return false
}

// nodeText devuelve el texto de un nodo; cada <br> es un salto de línea.
func nodeText(n *html.Node) string {
	if n == nil {
		return ""
	}
	var b strings.Builder
	var walk func(n *html.Node)
	walk = func(n *html.Node) {
		switch {
		case n.Type == html.TextNode:
			b.WriteString(n.Data)
		case n.Type == html.ElementNode && n.DataAtom == atom.Br:
			b.WriteByte('\n')
		}
		for c := n.FirstChild; c != nil; c = c.NextSibling {
			walk(c)
		}
	}
	walk(n)
	return b.String()
}

// cellText junta el texto de las celdas `cell` de una fila.
func cellText(tr *html.Node, cell atom.Atom) string {
	var b strings.Builder
	var walk func(n *html.Node)
	walk = func(n *html.Node) {
		if n.Type == html.ElementNode && n.DataAtom == cell {
			b.WriteString(nodeText(n))
			return
		}
		for c := n.FirstChild; c != nil; c = c.NextSibling {
			walk(c)
		}
	}
	walk(tr)
	return b.String()
}
