package inmuebles_test

import (
	"errors"
	"testing"

	"github.com/pabloalaniz/mercadolibre-scraper/go/inmuebles"
)

// FuzzSearchPageURL: paginar una URL ya paginada da lo mismo, y lo que sale
// es una URL del sitio.
func FuzzSearchPageURL(f *testing.F) {
	for _, u := range []string{
		"https://inmuebles.mercadolibre.com.ar/departamentos/alquiler/capital-federal/palermo/",
		"https://inmuebles.mercadolibre.com.ar/casas/venta/_Desde_97_OrderId_PRICE_NoIndex_True?utm=x#r",
		"https://inmuebles.mercadolibre.com.ar/departamentos/alquiler/_Des_Desde_97de_49_NoIn_NoIndex_Truedex_True",
		"  http://inmuebles.mercadolibre.com.ar/oficinas/capital-federal/_PriceRange_0ARS-900000ARS ",
		"https://example.com/", "", "://",
	} {
		f.Add(u, 2)
	}
	f.Fuzz(func(t *testing.T, raw string, page int) {
		got, err := inmuebles.SearchPageURL(raw, page)
		if err != nil {
			if !errors.Is(err, inmuebles.ErrInvalidQuery) {
				t.Fatalf("error inesperado: %v", err)
			}
			return
		}
		if !inmuebles.IsSiteURL(got) {
			t.Fatalf("%q página %d dio %q, que no es del sitio", raw, page, got)
		}
		again, err := inmuebles.SearchPageURL(got, page)
		if err != nil || again != got {
			t.Fatalf("%q página %d dio %q y, repetido, %q (%v)", raw, page, got, again, err)
		}
	})
}
