package parsers_test

import (
	"errors"
	"math"
	"testing"

	"github.com/pabloalaniz/mercadolibre-scraper/go/inmuebles"
	"github.com/pabloalaniz/mercadolibre-scraper/go/inmuebles/parsers"
)

// seeds carga como semillas las páginas guardadas y los casos rotos.
func seeds(f *testing.F) {
	f.Helper()
	for _, fx := range fixtures(f) {
		f.Add(body(f, fx.File))
	}
	cases := toleranceCases(f)
	for _, c := range cases.Listing {
		f.Add([]byte(c.Body))
	}
	for _, c := range cases.Detail {
		f.Add([]byte(c.Body))
	}
	for _, g := range cases.Garbage {
		f.Add([]byte(g))
	}
}

// FuzzListingPage: cualquier página da avisos con id y URL, o un error; nunca un pánico.
func FuzzListingPage(f *testing.F) {
	seeds(f)
	f.Fuzz(func(t *testing.T, page []byte) {
		p, err := parsers.Default().ParseListingPage(page, "https://inmuebles.mercadolibre.com.ar/alquiler/")
		if err != nil {
			if !errors.Is(err, inmuebles.ErrNoData) {
				t.Fatalf("error inesperado: %v", err)
			}
			return
		}
		seen := map[string]bool{}
		for _, li := range p.Listings {
			if li.ID == "" || li.URL == "" || seen[li.ID] {
				t.Fatalf("aviso sin id, sin URL o repetido: %+v", li)
			}
			seen[li.ID] = true
		}
	})
}

// FuzzDetail: cualquier ficha da un aviso con id y coordenadas enteras, o un error.
func FuzzDetail(f *testing.F) {
	seeds(f)
	f.Fuzz(func(t *testing.T, page []byte) {
		li, err := parsers.Default().ParseDetail(page, detailURL)
		if err != nil {
			if !errors.Is(err, inmuebles.ErrNoData) {
				t.Fatalf("error inesperado: %v", err)
			}
			return
		}
		if li.ID == "" {
			t.Fatalf("ficha sin id: %+v", li)
		}
		lat, lon := li.Location.Lat, li.Location.Lon
		if (lat == nil) != (lon == nil) {
			t.Fatalf("una sola coordenada: %v, %v", lat, lon)
		}
		if lat != nil && (math.IsNaN(*lat+*lon) || math.IsInf(*lat+*lon, 0)) {
			t.Fatalf("coordenadas que no son números: %v, %v", *lat, *lon)
		}
	})
}
