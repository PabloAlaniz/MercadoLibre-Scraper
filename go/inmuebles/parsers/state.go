package parsers

import (
	"bytes"
	"encoding/json"
	"errors"
	"math"
	"regexp"
	"strconv"
	"strings"

	"github.com/pabloalaniz/mercadolibre-scraper/go/inmuebles"
	"github.com/pabloalaniz/mercadolibre-scraper/go/inmuebles/internal/reading"
)

// State lee el estado embebido en la página (_n.ctx.r), tanto en el listado
// como en la ficha.
type State struct{}

// Name implementa los parsers.
func (State) Name() string { return inmuebles.ParserState }

var (
	stateMarker   = []byte("_n.ctx.r=")
	placeholderRe = regexp.MustCompile(`\{[a-z_]+\}`)
)

type text struct {
	Text string `json:"text"`
}

// decode decodifica un JSON en v y dice si sirvió. Un dato con un tipo que no
// es el esperado (un texto donde iba un número, una lista donde iba un
// objeto) no invalida el resto: ese dato queda vacío y lo demás se lee.
func decode(raw []byte, v any) bool {
	err := json.Unmarshal(raw, v)
	var mismatch *json.UnmarshalTypeError
	return err == nil || errors.As(err, &mismatch)
}

// numText es un número que el sitio manda como texto o como número.
type numText string

var coordinateRe = regexp.MustCompile(`^-?\d+(\.\d+)?$`)

// UnmarshalJSON acepta las dos formas; cualquier otra cosa queda vacía.
func (n *numText) UnmarshalJSON(raw []byte) error {
	var s string
	if json.Unmarshal(raw, &s) == nil {
		if coordinateRe.MatchString(s) {
			*n = numText(s)
		}
		return nil
	}
	var f json.Number
	if json.Unmarshal(raw, &f) == nil {
		*n = numText(f.String())
	}
	return nil
}

// initialState decodifica el estado de la página en v.
func initialState(body []byte, v any) bool {
	i := bytes.Index(body, stateMarker)
	if i < 0 {
		return false
	}
	var root struct {
		AppProps struct {
			PageProps struct {
				InitialState json.RawMessage `json:"initialState"`
			} `json:"pageProps"`
		} `json:"appProps"`
	}
	if json.NewDecoder(bytes.NewReader(body[i+len(stateMarker):])).Decode(&root) != nil {
		return false
	}
	raw := root.AppProps.PageProps.InitialState
	if len(raw) == 0 || raw[0] != '{' {
		return false
	}
	return decode(raw, v)
}

type listingState struct {
	Pagination struct {
		PageCount    int `json:"page_count"`
		SelectedPage int `json:"selected_page"`
		ResultsLimit int `json:"results_limit"`
	} `json:"pagination"`
	Results *[]struct {
		Polycard *polycard `json:"polycard"`
	} `json:"results"`
}

type polycard struct {
	Metadata struct {
		URL string `json:"url"`
	} `json:"metadata"`
	Pictures struct {
		Pictures []picture `json:"pictures"`
	} `json:"pictures"`
	Components []cardComponent `json:"components"`
}

type cardComponent struct {
	Type     string `json:"type"`
	Headline *text  `json:"headline"`
	Title    *text  `json:"title"`
	Location *text  `json:"location"`
	Pill     *text  `json:"pill"`
	Price    *struct {
		Current struct {
			Value    float64 `json:"value"`
			Currency string  `json:"currency"`
		} `json:"current_price"`
	} `json:"price"`
	Attributes *struct {
		Texts []string `json:"texts"`
	} `json:"attributes_list"`
}

// cardReaders dice cómo leer cada tipo de componente de una tarjeta.
var cardReaders = map[string]func(cardComponent, *inmuebles.Listing){
	"headline": func(c cardComponent, li *inmuebles.Listing) {
		if c.Headline != nil {
			li.PropertyType, li.Operation = reading.Headline(c.Headline.Text)
		}
	},
	"title": func(c cardComponent, li *inmuebles.Listing) {
		if c.Title != nil {
			li.Title = reading.Clean(c.Title.Text)
		}
	},
	"location": func(c cardComponent, li *inmuebles.Listing) {
		if c.Location != nil {
			li.Location = reading.CardLocation(c.Location.Text)
		}
	},
	"pill": func(c cardComponent, li *inmuebles.Listing) {
		if c.Pill != nil {
			li.Development = li.Development || strings.EqualFold(reading.Clean(c.Pill.Text), "emprendimiento")
		}
	},
	"price": func(c cardComponent, li *inmuebles.Listing) {
		if c.Price != nil && c.Price.Current.Value != 0 {
			li.Price = &inmuebles.Price{Amount: c.Price.Current.Value, Currency: c.Price.Current.Currency}
		}
	},
	"attributes_list": func(c cardComponent, li *inmuebles.Listing) {
		if c.Attributes != nil {
			for _, a := range c.Attributes.Texts {
				reading.CardAttribute(&li.Features, a)
			}
		}
	},
}

// ParseListingPage implementa inmuebles.ListingPageParser.
func (p State) ParseListingPage(body []byte, _ string) (inmuebles.Page, error) {
	var st listingState
	if !initialState(body, &st) || st.Results == nil {
		return inmuebles.Page{}, inmuebles.ErrNoData
	}
	page := inmuebles.Page{Listings: []inmuebles.Listing{}, Parser: p.Name()}
	seen := map[string]bool{}
	for _, r := range *st.Results {
		pc := r.Polycard
		if pc == nil {
			continue
		}
		u := inmuebles.CanonicalURL(pc.Metadata.URL)
		id, ok := inmuebles.ListingID(u)
		if !ok || seen[id] {
			continue
		}
		seen[id] = true
		li := inmuebles.Listing{ID: id, URL: u, Parser: p.Name(), Photos: photoURLs(pc.Pictures.Pictures)}
		for _, c := range pc.Components {
			if read := cardReaders[c.Type]; read != nil {
				read(c, &li)
			}
		}
		page.Listings = append(page.Listings, li)
	}
	if len(*st.Results) > 0 && len(page.Listings) == 0 {
		// Hay resultados y no se pudo leer ninguno: no es una búsqueda vacía.
		return inmuebles.Page{}, inmuebles.ErrNoData
	}
	total := max(st.Pagination.ResultsLimit, len(page.Listings))
	page.Paging = inmuebles.Paging{
		Total: total,
		Pages: max(st.Pagination.PageCount, pagesFor(total)),
		Page:  max(st.Pagination.SelectedPage, 1),
	}
	return page, nil
}

type picture struct {
	ID string `json:"id"`
}

// photoURLs arma las URLs de las fotos que traen id.
func photoURLs(pictures []picture) []string {
	var out []string
	for _, pic := range pictures {
		if pic.ID != "" {
			out = append(out, reading.PhotoURL(pic.ID))
		}
	}
	return out
}

// coordinates lee latitud y longitud; las dos o ninguna.
func coordinates(latitude, longitude string) (lat, lon *float64) {
	la, errLat := strconv.ParseFloat(latitude, 64)
	lo, errLon := strconv.ParseFloat(longitude, 64)
	if errLat != nil || errLon != nil || !finite(la) || !finite(lo) {
		return nil, nil
	}
	return &la, &lo
}

func finite(v float64) bool { return !math.IsNaN(v) && !math.IsInf(v, 0) }

type detailState struct {
	ID       string `json:"id"`
	Metadata struct {
		URLCanonical string `json:"url_canonical"`
	} `json:"metadata"`
	Components *struct {
		Header struct {
			Title    string `json:"title"`
			Subtitle string `json:"subtitle"`
		} `json:"header"`
		Price struct {
			Price struct {
				Value    float64 `json:"value"`
				Currency string  `json:"currency_id"`
			} `json:"price"`
		} `json:"price"`
		Description struct {
			Content string `json:"content"`
		} `json:"description"`
		Specs struct {
			Components []struct {
				Type  string `json:"type"`
				Specs []struct {
					Attributes []struct {
						ID   string `json:"id"`
						Text string `json:"text"`
					} `json:"attributes"`
				} `json:"specs"`
			} `json:"components"`
		} `json:"highlighted_specs_attrs"`
		Location struct {
			Rows []struct {
				Icon struct {
					ID string `json:"id"`
				} `json:"icon"`
				Title text `json:"title"`
			} `json:"content_rows"`
			Map struct {
				Location struct {
					Latitude  numText `json:"latitude"`
					Longitude numText `json:"longitude"`
				} `json:"location"`
			} `json:"map_info"`
		} `json:"location_and_points"`
		Seller struct {
			Name struct {
				Title text `json:"title"`
			} `json:"seller_name"`
		} `json:"seller_profile"`
		Gallery struct {
			Primary   picture   `json:"primary"`
			Secondary []picture `json:"secondary"`
		} `json:"gallery_mosaic"`
	} `json:"components"`
}

// ParseDetail implementa inmuebles.DetailParser. No lee datos de contacto.
func (p State) ParseDetail(body []byte, pageURL string) (inmuebles.Listing, error) {
	var st detailState
	if !initialState(body, &st) || st.ID == "" || st.Components == nil {
		return inmuebles.Listing{}, inmuebles.ErrNoData
	}
	c := st.Components
	li := inmuebles.Listing{ID: st.ID, Parser: p.Name()}
	if li.URL = inmuebles.CanonicalURL(st.Metadata.URLCanonical); li.URL == "" {
		li.URL = inmuebles.CanonicalURL(pageURL)
	}
	li.Title = reading.Clean(c.Header.Title)
	headline, _, _ := strings.Cut(c.Header.Subtitle, "|")
	li.PropertyType, li.Operation = reading.Headline(headline)
	if c.Price.Price.Value != 0 {
		li.Price = &inmuebles.Price{Amount: c.Price.Price.Value, Currency: c.Price.Price.Currency}
	}
	li.Description = reading.Lines(c.Description.Content)
	var specs []reading.Spec
	for _, comp := range c.Specs.Components {
		if comp.Type != "technical_specifications" {
			continue
		}
		for _, group := range comp.Specs {
			for _, a := range group.Attributes {
				specs = append(specs, reading.Spec{Label: a.ID, Value: a.Text})
			}
		}
	}
	reading.ApplySpecs(&li, specs)
	for _, row := range c.Location.Rows {
		if row.Icon.ID == "LOCATION_RE" {
			li.Location = reading.DetailLocation(row.Title.Text)
		}
	}
	li.Location.Lat, li.Location.Lon = coordinates(string(c.Location.Map.Location.Latitude), string(c.Location.Map.Location.Longitude))
	li.Seller = reading.Clean(placeholderRe.ReplaceAllString(c.Seller.Name.Title.Text, ""))
	li.Photos = photoURLs(append([]picture{c.Gallery.Primary}, c.Gallery.Secondary...))
	return li, nil
}
