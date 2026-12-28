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
	PageSize        int      `json:"page_size"`
	MaxPages        int      `json:"max_pages"`
	Verification    []string `json:"verification"`
	NotVerification []string `json:"not_verification"`
	Search          []struct {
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
	NotDetail  []string `json:"not_detail"`
	SearchPage []struct {
		URL       string `json:"url"`
		Page      int    `json:"page"`
		Operation string `json:"operation"`
		Want      string `json:"want"`
	} `json:"search_page"`
	NotSearch  []string `json:"not_search"`
	SearchSort []struct {
		URL  string `json:"url"`
		Sort string `json:"sort"`
		Want string `json:"want"`
	} `json:"search_sort"`
	InvalidSearchSort []struct {
		URL  string `json:"url"`
		Sort string `json:"sort"`
	} `json:"invalid_search_sort"`
	InvalidSearchPage []struct {
		URL  string `json:"url"`
		Page int    `json:"page"`
	} `json:"invalid_search_page"`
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
	if v.MaxPages != inmuebles.MaxPages {
		t.Errorf("MaxPages = %d, la especificación dice %d", inmuebles.MaxPages, v.MaxPages)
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

func TestSearchPageURL(t *testing.T) {
	var v urlVectors
	loadJSON(t, "urls.json", &v)
	if len(v.SearchPage) == 0 || len(v.NotSearch) == 0 || len(v.InvalidSearchPage) == 0 {
		t.Fatal("urls.json sin casos de URL pegada")
	}
	for _, c := range v.SearchPage {
		got, err := inmuebles.SearchPageURL(c.URL, c.Page)
		if err != nil || got != c.Want {
			t.Errorf("%s página %d:\n got %s (%v)\nwant %s", c.URL, c.Page, got, err, c.Want)
		}
		if op, ok := inmuebles.SearchOperation(c.URL); !ok || op != c.Operation {
			t.Errorf("SearchOperation(%s) = %q, %v; quería %q", c.URL, op, ok, c.Operation)
		}
		// Pedir otra página de una URL ya paginada da lo mismo que pedirla de la original.
		if again, err := inmuebles.SearchPageURL(got, c.Page); err != nil || again != got {
			t.Errorf("no es estable: %s → %s (%v)", got, again, err)
		}
	}
	for _, u := range append(v.NotSearch, "https://inmuebles.mercadolibre.com.ar/%zz") {
		if got, err := inmuebles.SearchPageURL(u, 1); !errors.Is(err, inmuebles.ErrInvalidQuery) {
			t.Errorf("%q no es una búsqueda: dio %q, %v", u, got, err)
		}
		if op, ok := inmuebles.SearchOperation(u); ok || op != "" {
			t.Errorf("SearchOperation(%q) = %q, %v", u, op, ok)
		}
	}
	for _, c := range v.InvalidSearchPage {
		if got, err := inmuebles.SearchPageURL(c.URL, c.Page); !errors.Is(err, inmuebles.ErrInvalidQuery) {
			t.Errorf("%s página %d: dio %q, %v", c.URL, c.Page, got, err)
		}
	}
	// Las URLs que arma SearchURL también se pueden paginar.
	for _, c := range v.Search {
		want, _ := inmuebles.SearchURL(c.Query, c.Page+1)
		if got, err := inmuebles.SearchPageURL(c.URL, c.Page+1); err != nil || got != want {
			t.Errorf("%s página %d:\n got %s (%v)\nwant %s", c.URL, c.Page+1, got, err, want)
		}
	}
}

func TestSearchURLWithSort(t *testing.T) {
	var v urlVectors
	loadJSON(t, "urls.json", &v)
	if len(v.SearchSort) == 0 || len(v.InvalidSearchSort) == 0 {
		t.Fatal("urls.json sin casos de orden")
	}
	for _, c := range v.SearchSort {
		got, err := inmuebles.SearchURLWithSort(c.URL, c.Sort)
		if err != nil || got != c.Want {
			t.Errorf("%s orden %q:\n got %s (%v)\nwant %s", c.URL, c.Sort, got, err, c.Want)
		}
	}
	for _, c := range v.InvalidSearchSort {
		if got, err := inmuebles.SearchURLWithSort(c.URL, c.Sort); !errors.Is(err, inmuebles.ErrInvalidQuery) {
			t.Errorf("%s orden %q: dio %q, %v", c.URL, c.Sort, got, err)
		}
	}
}

func TestIsVerificationURL(t *testing.T) {
	var v urlVectors
	loadJSON(t, "urls.json", &v)
	if len(v.Verification) == 0 || len(v.NotVerification) == 0 {
		t.Fatal("urls.json sin casos de verificación")
	}
	for _, u := range v.Verification {
		if !inmuebles.IsVerificationURL(u) {
			t.Errorf("IsVerificationURL(%q) = false", u)
		}
		if _, ok := inmuebles.ListingID(u); ok {
			t.Errorf("%q no es una ficha", u)
		}
	}
	for _, u := range append(v.NotVerification, "https://www.mercadolibre.com.ar/%zz") {
		if inmuebles.IsVerificationURL(u) {
			t.Errorf("IsVerificationURL(%q) = true", u)
		}
	}
}
