package reading_test

import (
	"reflect"
	"testing"

	"github.com/pabloalaniz/mercadolibre-scraper/go/inmuebles"
	"github.com/pabloalaniz/mercadolibre-scraper/go/inmuebles/internal/reading"
)

func TestNumber(t *testing.T) {
	for in, want := range map[string]float64{"1.200": 1200, "45,5 m²": 45.5, "400 m² totales": 400, "U$S 1.250.000": 1250000, "0": 0} {
		if got, ok := reading.Number(in); !ok || got != want {
			t.Errorf("Number(%q) = %v, %v; quería %v", in, got, ok, want)
		}
	}
	for _, in := range []string{"", "sin número", "A estrenar"} {
		if got, ok := reading.Number(in); ok {
			t.Errorf("Number(%q) = %v: no hay número", in, got)
		}
	}
}

func TestHeadline(t *testing.T) {
	cases := []struct{ in, typ, op string }{
		{"Departamento en alquiler", "departamentos", "alquiler"},
		{"Casa en Venta", "casas", "venta"},
		{"PH en alquiler temporario", "ph", "alquiler-temporario"},
		{"  Terreno   en venta ", "terrenos-lotes", "venta"},
		{"Galpón en alquiler", "galpón", "alquiler"},
		{"Oficina", "oficinas", ""},
		{"Quinta en alquiler temporario", "quintas", "alquiler-temporario"},
		{"", "", ""},
	}
	for _, c := range cases {
		if typ, op := reading.Headline(c.in); typ != c.typ || op != c.op {
			t.Errorf("Headline(%q) = %q, %q; quería %q, %q", c.in, typ, op, c.typ, c.op)
		}
	}
}

func TestLocations(t *testing.T) {
	card := map[string]inmuebles.Location{
		"Gascon  Al 1100, Palermo, Capital Federal":           {Address: "Gascon Al 1100", Neighborhood: "Palermo", City: "Capital Federal", Text: "Gascon Al 1100, Palermo, Capital Federal"},
		"Av. Santa Fe 3000, Piso 2, Palermo, Capital Federal": {Address: "Av. Santa Fe 3000, Piso 2", Neighborhood: "Palermo", City: "Capital Federal", Text: "Av. Santa Fe 3000, Piso 2, Palermo, Capital Federal"},
		"Palermo, Capital Federal":                            {Neighborhood: "Palermo", City: "Capital Federal", Text: "Palermo, Capital Federal"},
		"Capital Federal":                                     {City: "Capital Federal", Text: "Capital Federal"},
		"":                                                    {},
	}
	for in, want := range card {
		if got := reading.CardLocation(in); !reflect.DeepEqual(got, want) {
			t.Errorf("CardLocation(%q) = %+v", in, got)
		}
	}
	detail := map[string]inmuebles.Location{
		"Libertador Al 2100, Palermo, Capital Federal, Capital Federal": {Address: "Libertador Al 2100", Neighborhood: "Palermo", City: "Capital Federal", State: "Capital Federal", Text: "Libertador Al 2100, Palermo, Capital Federal, Capital Federal"},
		"Palermo, Capital Federal, Capital Federal":                     {Neighborhood: "Palermo", City: "Capital Federal", State: "Capital Federal", Text: "Palermo, Capital Federal, Capital Federal"},
		"Tigre, Bs.As. G.B.A. Norte":                                    {City: "Tigre", State: "Bs.As. G.B.A. Norte", Text: "Tigre, Bs.As. G.B.A. Norte"},
	}
	for in, want := range detail {
		if got := reading.DetailLocation(in); !reflect.DeepEqual(got, want) {
			t.Errorf("DetailLocation(%q) = %+v", in, got)
		}
	}
}

func TestCardAttribute(t *testing.T) {
	var f inmuebles.Features
	for _, a := range []string{"3 ambs.", "2 dorms.", "1 baño", "1 cochera", "62,5 m² cubiertos", "1.200 m² totales", "Apto crédito"} {
		reading.CardAttribute(&f, a)
	}
	if *f.Rooms != 3 || *f.Bedrooms != 2 || *f.Bathrooms != 1 || *f.ParkingSpaces != 1 || *f.CoveredAreaM2 != 62.5 || *f.TotalAreaM2 != 1200 {
		t.Errorf("%+v", f)
	}
}

func TestApplySpecs(t *testing.T) {
	var li inmuebles.Listing
	reading.ApplySpecs(&li, []reading.Spec{
		{"Superficie total", "80 m²"}, {"Superficie cubierta", "72,5 m²"}, {"Ambientes", "3"},
		{"Antigüedad", "A estrenar"}, {"Expensas", "150 USD"}, {"Pileta", "Sí"}, {"Ascensor", "Sí"},
		{"Terraza", "No"}, {"Disposición", "Frente"}, {"Baños", "Consultar"}, {"", "x"}, {"Cocheras", ""},
	})
	f := li.Features
	if *f.TotalAreaM2 != 80 || *f.CoveredAreaM2 != 72.5 || *f.Rooms != 3 || f.AgeYears == nil || *f.AgeYears != 0 {
		t.Errorf("medidas: %+v", f)
	}
	if li.Expenses == nil || *li.Expenses != (inmuebles.Price{Amount: 150, Currency: "USD"}) {
		t.Errorf("expensas: %+v", li.Expenses)
	}
	if !reflect.DeepEqual(li.Amenities, []string{"Ascensor", "Pileta"}) {
		t.Errorf("comodidades: %v", li.Amenities)
	}
	if !reflect.DeepEqual(f.Other, map[string]string{"Disposición": "Frente", "Baños": "Consultar"}) || f.Bathrooms != nil || f.ParkingSpaces != nil {
		t.Errorf("otras: %+v", f)
	}
}

func TestLines(t *testing.T) {
	if got := reading.Lines("  uno \u00a0 dos \n\n\n tres\n"); got != "uno dos\ntres" {
		t.Errorf("%q", got)
	}
}

func TestAbsurdMeasure(t *testing.T) {
	var f inmuebles.Features
	reading.CardAttribute(&f, "99999999999999999999 ambs.")
	reading.CardAttribute(&f, "3 dorms.")
	if f.Rooms != nil || f.Bedrooms == nil || *f.Bedrooms != 3 {
		t.Errorf("tarjeta: %+v", f)
	}
	var li inmuebles.Listing
	reading.ApplySpecs(&li, []reading.Spec{{Label: "Ambientes", Value: "99999999999999999999"}, {Label: "Baños", Value: "2"}})
	if li.Features.Rooms != nil || li.Features.Bathrooms == nil || *li.Features.Bathrooms != 2 {
		t.Errorf("tabla: %+v", li.Features)
	}
	if !reflect.DeepEqual(li.Features.Other, map[string]string{"Ambientes": "99999999999999999999"}) {
		t.Errorf("otros: %v", li.Features.Other)
	}
}
