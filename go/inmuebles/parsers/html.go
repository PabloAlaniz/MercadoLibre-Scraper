package parsers

import (
	"bytes"
	"regexp"
	"strconv"
	"strings"

	"golang.org/x/net/html"
	"golang.org/x/net/html/atom"

	"github.com/pabloalaniz/mercadolibre-scraper/go/inmuebles"
	"github.com/pabloalaniz/mercadolibre-scraper/go/inmuebles/internal/reading"
)

// HTML lee el marcado de la ficha: título, subtítulo, descripción, tabla de
// características y coordenadas. No lee datos de contacto.
type HTML struct{}

// Name implementa inmuebles.DetailParser.
func (HTML) Name() string { return inmuebles.ParserHTML }

var geoRe = regexp.MustCompile(`center=(-?\d+\.\d+)%2C(-?\d+\.\d+)`)

// ParseDetail implementa inmuebles.DetailParser.
func (p HTML) ParseDetail(body []byte, pageURL string) (inmuebles.Listing, error) {
	doc, err := html.Parse(bytes.NewReader(body))
	if err != nil {
		return inmuebles.Listing{}, inmuebles.ErrNoData
	}
	var title, subtitle, description *html.Node
	var specs []reading.Spec
	var walk func(n *html.Node)
	walk = func(n *html.Node) {
		if n.Type == html.ElementNode {
			switch {
			case title == nil && n.DataAtom == atom.H1 && hasClass(n, "ui-pdp-title"):
				title = n
			case subtitle == nil && hasClass(n, "ui-pdp-subtitle"):
				subtitle = n
			case description == nil && hasClass(n, "ui-pdp-description__content"):
				description = n
			case n.DataAtom == atom.Tr:
				specs = append(specs, reading.Spec{Label: cellText(n, atom.Th), Value: cellText(n, atom.Td)})
			}
		}
		for c := n.FirstChild; c != nil; c = c.NextSibling {
			walk(c)
		}
	}
	walk(doc)
	li := inmuebles.Listing{Title: reading.Clean(nodeText(title)), Parser: p.Name()}
	if li.Title == "" {
		return inmuebles.Listing{}, inmuebles.ErrNoData
	}
	li.URL = inmuebles.CanonicalURL(pageURL)
	li.ID, _ = inmuebles.ListingID(li.URL)
	headline, _, _ := strings.Cut(nodeText(subtitle), "|")
	li.PropertyType, li.Operation = reading.Headline(headline)
	li.Description = reading.Lines(nodeText(description))
	reading.ApplySpecs(&li, specs)
	if m := geoRe.FindSubmatch(body); m != nil {
		lat, errLat := strconv.ParseFloat(string(m[1]), 64)
		lon, errLon := strconv.ParseFloat(string(m[2]), 64)
		if errLat == nil && errLon == nil {
			li.Location.Lat, li.Location.Lon = &lat, &lon
		}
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
