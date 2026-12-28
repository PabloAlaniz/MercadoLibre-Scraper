package inmuebles_test

import (
	"encoding/json"
	"errors"
	"os"
	"path/filepath"
	"testing"

	"github.com/pabloalaniz/mercadolibre-scraper/go/inmuebles"
)

// specDir es la carpeta de pruebas compartidas con la implementación Python.
const specDir = "../../spec/inmuebles"

type urlVectors struct {
	PageSize int `json:"page_size"`
	Search   []struct {
		Query inmuebles.Query `json:"query"`
		Page  int             `json:"page"`
		URL   string          `json:"url"`
	} `json:"search"`
	InvalidSearch []struct {
		Query  inmuebles.Query `json:"query"`
		Page   *int            `json:"page"`
		Reason string          `json:"reason"`
	} `json:"invalid_search"`
	Detail []struct {
		URL string `json:"url"`
		ID  string `json:"id"`
	} `json:"detail"`
	DetailFromID []struct {
		ID  string `json:"id"`
		URL string `json:"url"`
	} `json:"detail_from_id"`
	NotDetail []string `json:"not_detail"`
}

func loadJSON(t *testing.T, name string, v any) {
	t.Helper()
	raw, err := os.ReadFile(filepath.Join(specDir, name))
	if err != nil {
		t.Fatal(err)
	}
	if err := json.Unmarshal(raw, v); err != nil {
		t.Fatalf("%s: %v", name, err)
	}
}

func TestSearchURL(t *testing.T) {
	var v urlVectors
	loadJSON(t, "urls.json", &v)
	if v.PageSize != inmuebles.PageSize {
		t.Errorf("PageSize = %d, la especificación dice %d", inmuebles.PageSize, v.PageSize)
	}
	if len(v.Search) == 0 || len(v.InvalidSearch) == 0 {
		t.Fatal("urls.json sin casos")
	}
	for _, c := range v.Search {
		got, err := inmuebles.SearchURL(c.Query, c.Page)
		if err != nil || got != c.URL {
			t.Errorf("%+v página %d:\n got %s (%v)\nwant %s", c.Query, c.Page, got, err, c.URL)
		}
		if !inmuebles.IsSiteURL(got) {
			t.Errorf("la URL de búsqueda no es del sitio: %s", got)
		}
		if id, ok := inmuebles.ListingID(got); ok {
			t.Errorf("una búsqueda no es una ficha: %s (%s)", got, id)
		}
	}
	for _, c := range v.InvalidSearch {
		page := 1
		if c.Page != nil {
			page = *c.Page
		}
		if u, err := inmuebles.SearchURL(c.Query, page); !errors.Is(err, inmuebles.ErrInvalidQuery) {
			t.Errorf("%s: quería ErrInvalidQuery, dio %q, %v", c.Reason, u, err)
		}
	}
}

func TestListingID(t *testing.T) {
	var v urlVectors
	loadJSON(t, "urls.json", &v)
	for _, c := range v.Detail {
		if id, ok := inmuebles.ListingID(c.URL); !ok || id != c.ID {
			t.Errorf("ListingID(%s) = %q, %v; quería %q", c.URL, id, ok, c.ID)
		}
	}
	for _, u := range v.NotDetail {
		if id, ok := inmuebles.ListingID(u); ok {
			t.Errorf("ListingID(%s) = %q: no es una ficha", u, id)
		}
	}
	for _, c := range v.DetailFromID {
		u, err := inmuebles.DetailURL(c.ID)
		if err != nil || u != c.URL {
			t.Errorf("DetailURL(%s) = %q, %v; quería %q", c.ID, u, err, c.URL)
		}
		if id, ok := inmuebles.ListingID(u); !ok || id != c.ID {
			t.Errorf("ida y vuelta de %s: %q, %v", c.ID, id, ok)
		}
	}
	for _, bad := range []string{"", "123", "MLA12", "MLB2293165695", "MLA2293165695/x"} {
		if u, err := inmuebles.DetailURL(bad); !errors.Is(err, inmuebles.ErrNotListing) {
			t.Errorf("DetailURL(%q) = %q, %v; quería ErrNotListing", bad, u, err)
		}
	}
}

func TestLocations(t *testing.T) {
	var want struct {
		Locations []string `json:"locations"`
	}
	loadJSON(t, "locations.json", &want)
	got := inmuebles.Locations()
	if len(got) != len(want.Locations) {
		t.Fatalf("%d ubicaciones, la especificación tiene %d", len(got), len(want.Locations))
	}
	for i := range got {
		if got[i] != want.Locations[i] {
			t.Errorf("ubicación %d: %q, quería %q", i, got[i], want.Locations[i])
		}
	}
	got[0] = "x"
	if inmuebles.Locations()[0] == "x" {
		t.Error("Locations tiene que devolver una copia")
	}
}
