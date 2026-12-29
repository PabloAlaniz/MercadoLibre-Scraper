package inmuebles_test

import (
	"fmt"

	"github.com/pabloalaniz/mercadolibre-scraper/go/inmuebles"
)

func ExampleSearchURL() {
	q := inmuebles.Query{Operation: inmuebles.OperationRent, PropertyType: "departamentos", Location: "capital-federal/palermo"}
	first, _ := inmuebles.SearchURL(q, 1)
	second, _ := inmuebles.SearchURL(q, 2)
	fmt.Println(first)
	fmt.Println(second)
	// Output:
	// https://inmuebles.mercadolibre.com.ar/departamentos/alquiler/capital-federal/palermo/
	// https://inmuebles.mercadolibre.com.ar/departamentos/alquiler/capital-federal/palermo/_Desde_49_NoIndex_True
}

func ExampleSearchPageURL() {
	// Una URL pegada del navegador: se conservan los filtros y se cambia la página.
	pasted := "https://inmuebles.mercadolibre.com.ar/casas/venta/_Desde_97_OrderId_PRICE?utm=x"
	url, _ := inmuebles.SearchPageURL(pasted, 2)
	fmt.Println(url)
	// Output:
	// https://inmuebles.mercadolibre.com.ar/casas/venta/_Desde_49_OrderId_PRICE_NoIndex_True
}

func ExampleListingID() {
	id, ok := inmuebles.ListingID("https://departamento.mercadolibre.com.ar/MLA-2293165695-departamento-en-alquiler-_JM")
	fmt.Println(id, ok)
	// Output:
	// MLA2293165695 true
}

func ExamplePaceProfile() {
	pace, _ := inmuebles.PaceProfile(inmuebles.DefaultPace)
	fmt.Println(pace.Validate(), pace.MaxRetries)
	// Output:
	// <nil> 3
}
