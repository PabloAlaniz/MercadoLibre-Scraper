package parsers

import (
	"bytes"
	"regexp"
	"strconv"
	"strings"

	"github.com/pabloalaniz/mercadolibre-scraper/go/inmuebles"
	"github.com/pabloalaniz/mercadolibre-scraper/go/inmuebles/internal/reading"
)

// JSONLD lee los bloques application/ld+json. Trae menos datos que State: en
// el listado, título, precio, ciudad y una foto; en la ficha, título, precio
// y una foto.
type JSONLD struct{}

// Name implementa los parsers.
func (JSONLD) Name() string { return inmuebles.ParserJSONLD }

var (
	ldRe     = regexp.MustCompile(`(?s)<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>`)
	totalRe  = regexp.MustCompile(`(\d[\d.]*) resultados`)
	offsetRe = regexp.MustCompile(`_Desde_(\d+)`)
)

type ldItem struct {
	Type   string `json:"@type"`
	Name   string `json:"name"`
	Image  string `json:"image"`
	SKU    string `json:"sku"`
	Offers *struct {
		Price    float64 `json:"price"`
		Currency string  `json:"priceCurrency"`
		URL      string  `json:"url"`
	} `json:"offers"`
	Address *struct {
		Locality string `json:"addressLocality"`
		Region   string `json:"addressRegion"`
	} `json:"address"`
	Graph []ldItem `json:"@graph"`
}

// ldDocs devuelve los bloques JSON-LD que son un objeto.
func ldDocs(body []byte) []ldItem {
	var out []ldItem
	for _, m := range ldRe.FindAllSubmatch(body, -1) {
		var it ldItem
		if bytes.HasPrefix(bytes.TrimSpace(m[1]), []byte("{")) && decode(m[1], &it) {
			out = append(out, it)
		}
	}
	return out
}

// ParseListingPage implementa inmuebles.ListingPageParser.
func (p JSONLD) ParseListingPage(body []byte, pageURL string) (inmuebles.Page, error) {
	page := inmuebles.Page{Parser: p.Name()}
	seen := map[string]bool{}
	for _, doc := range ldDocs(body) {
		for _, it := range doc.Graph {
			li, ok := p.listing(it)
			if !ok || seen[li.ID] {
				continue
			}
			seen[li.ID] = true
			page.Listings = append(page.Listings, li)
		}
	}
	if len(page.Listings) == 0 {
		return inmuebles.Page{}, inmuebles.ErrNoData
	}
	total := len(page.Listings)
	if m := totalRe.FindSubmatch(body); m != nil {
		if v, ok := reading.Number(string(m[1])); ok && int(v) > total {
			total = int(v)
		}
	}
	page.Paging = inmuebles.Paging{Total: total, Pages: pagesFor(total), Page: 1}
	if m := offsetRe.FindStringSubmatch(pageURL); m != nil {
		if n, err := strconv.Atoi(m[1]); err == nil && n >= 1 {
			page.Paging.Page = (n-1)/inmuebles.PageSize + 1
		}
	}
	return page, nil
}

// listing lee un aviso del listado; false si el item no es un aviso.
func (p JSONLD) listing(it ldItem) (inmuebles.Listing, bool) {
	if it.Offers == nil {
		return inmuebles.Listing{}, false
	}
	u := inmuebles.CanonicalURL(it.Offers.URL)
	id, ok := inmuebles.ListingID(u)
	if !ok {
		return inmuebles.Listing{}, false
	}
	li := inmuebles.Listing{ID: id, URL: u, Title: reading.Clean(it.Name), Parser: p.Name()}
	if it.Offers.Price != 0 {
		li.Price = &inmuebles.Price{Amount: it.Offers.Price, Currency: it.Offers.Currency}
	}
	if it.Address != nil {
		li.Location = inmuebles.Location{City: reading.Clean(it.Address.Locality), State: reading.Clean(it.Address.Region)}
	}
	if strings.HasPrefix(it.Image, "http") {
		li.Photos = []string{strings.Replace(it.Image, "http://", "https://", 1)}
	}
	return li, true
}

// ParseDetail implementa inmuebles.DetailParser.
func (p JSONLD) ParseDetail(body []byte, pageURL string) (inmuebles.Listing, error) {
	for _, doc := range ldDocs(body) {
		if doc.Type != "Product" || doc.SKU == "" {
			continue
		}
		li := inmuebles.Listing{ID: doc.SKU, Title: reading.Clean(doc.Name), Parser: p.Name()}
		if doc.Offers != nil {
			li.URL = inmuebles.CanonicalURL(doc.Offers.URL)
			if doc.Offers.Price != 0 {
				li.Price = &inmuebles.Price{Amount: doc.Offers.Price, Currency: doc.Offers.Currency}
			}
		}
		if li.URL == "" {
			li.URL = inmuebles.CanonicalURL(pageURL)
		}
		if strings.HasPrefix(doc.Image, "https://") {
			li.Photos = []string{doc.Image}
		}
		return li, nil
	}
	return inmuebles.Listing{}, inmuebles.ErrNoData
}
