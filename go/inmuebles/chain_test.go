package inmuebles_test

import (
	"errors"
	"testing"

	"github.com/pabloalaniz/mercadolibre-scraper/go/inmuebles"
)

type fakeListing struct {
	name string
	page inmuebles.Page
	err  error
}

func (f fakeListing) Name() string { return f.name }
func (f fakeListing) ParseListingPage([]byte, string) (inmuebles.Page, error) {
	return f.page, f.err
}

type fakeDetail struct {
	name string
	li   inmuebles.Listing
	err  error
}

func (f fakeDetail) Name() string { return f.name }
func (f fakeDetail) ParseDetail([]byte, string) (inmuebles.Listing, error) {
	return f.li, f.err
}

func TestListingChain(t *testing.T) {
	one := inmuebles.Page{Listings: []inmuebles.Listing{{ID: "MLA1000001"}}, Parser: "b"}
	chain := inmuebles.ListingChain{
		fakeListing{name: "a", err: inmuebles.ErrNoData},
		fakeListing{name: "b", page: one},
		fakeListing{name: "c", page: inmuebles.Page{Listings: []inmuebles.Listing{{ID: "MLA1000002"}}, Parser: "c"}},
	}
	got, err := chain.ParseListingPage(nil, "")
	if err != nil || got.Parser != "b" || !got.Fallback || len(got.Listings) != 1 {
		t.Errorf("respaldo: %+v, %v", got, err)
	}
	first := inmuebles.ListingChain{fakeListing{name: "b", page: one}, fakeListing{name: "a", err: inmuebles.ErrNoData}}
	if got, err := first.ParseListingPage(nil, ""); err != nil || got.Fallback {
		t.Errorf("el primero no es respaldo: %+v, %v", got, err)
	}
	none := inmuebles.ListingChain{fakeListing{name: "a", err: inmuebles.ErrNoData}, fakeListing{name: "b", err: errors.New("roto")}}
	if _, err := none.ParseListingPage(nil, ""); !errors.Is(err, inmuebles.ErrNoData) {
		t.Errorf("sin datos: %v", err)
	}
	if _, err := (inmuebles.ListingChain{}).ParseListingPage(nil, ""); !errors.Is(err, inmuebles.ErrNoData) {
		t.Errorf("cadena vacía: %v", err)
	}
	// Una búsqueda sin resultados es una respuesta válida del primer parser.
	empty := inmuebles.ListingChain{fakeListing{name: "a", page: inmuebles.Page{Parser: "a"}}, fakeListing{name: "b", page: one}}
	if got, err := empty.ParseListingPage(nil, ""); err != nil || got.Parser != "a" || len(got.Listings) != 0 {
		t.Errorf("sin resultados: %+v, %v", got, err)
	}
}

func TestDetailChain(t *testing.T) {
	rooms, baths := 3, 1
	chain := inmuebles.DetailChain{
		fakeDetail{name: "a", err: inmuebles.ErrNoData},
		fakeDetail{name: "b", li: inmuebles.Listing{
			ID: "MLA1000001", Title: "B", Parser: "b",
			Features: inmuebles.Features{Rooms: &rooms},
			Location: inmuebles.Location{City: "Capital Federal"},
		}},
		fakeDetail{name: "c", li: inmuebles.Listing{
			ID: "MLA9999999", Title: "C", Seller: "Inmobiliaria", Parser: "c",
			Price:    &inmuebles.Price{Amount: 100, Currency: "USD"},
			Features: inmuebles.Features{Rooms: &baths, Bathrooms: &baths, Other: map[string]string{"Disposición": "Frente"}},
			Location: inmuebles.Location{City: "Otra", Neighborhood: "Palermo"},
			Photos:   []string{"https://http2.mlstatic.com/D_NQ_NP_1-MLA1_1-O.webp"},
		}},
	}
	got, err := chain.ParseDetail(nil, "")
	if err != nil {
		t.Fatal(err)
	}
	if got.ID != "MLA1000001" || got.Title != "B" || got.Parser != "b" || !got.Fallback {
		t.Errorf("manda el primero que respondió: %+v", got)
	}
	if got.Seller != "Inmobiliaria" || got.Price == nil || got.Price.Amount != 100 || len(got.Photos) != 1 {
		t.Errorf("lo que falta se completa con el siguiente: %+v", got)
	}
	if *got.Features.Rooms != 3 || *got.Features.Bathrooms != 1 || got.Features.Other["Disposición"] != "Frente" {
		t.Errorf("características: %+v", got.Features)
	}
	if got.Location.City != "Capital Federal" || got.Location.Neighborhood != "Palermo" {
		t.Errorf("ubicación: %+v", got.Location)
	}
	if _, err := (inmuebles.DetailChain{fakeDetail{name: "a", err: inmuebles.ErrNoData}}).ParseDetail(nil, ""); !errors.Is(err, inmuebles.ErrNoData) {
		t.Errorf("sin datos: %v", err)
	}
}
