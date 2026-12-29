package inmuebles

// ListingChain lee una página de resultados probando parsers en orden:
// responde el primero que reconoce la página y trae los precios que cabe
// esperar.
type ListingChain []ListingPageParser

const (
	// minItemsToJudge: con menos avisos que estos no se juzga una lectura por sus precios.
	minItemsToJudge = 5
	// pricedOneIn: de cada cuántos avisos al menos uno tiene que traer precio.
	pricedOneIn = 5
)

// mostlyPriced dice si una lista de avisos trae los precios que cabe esperar.
// Que casi ninguno lo traiga es señal de que el parser no entendió la página.
func mostlyPriced(listings []Listing) bool {
	priced := 0
	for _, li := range listings {
		if li.Price != nil {
			priced++
		}
	}
	return len(listings) < minItemsToJudge || priced*pricedOneIn >= len(listings)
}

// ParseListingPage devuelve el resultado del primer parser que no falla y
// trae precios. Si ninguno los trae, el del primero que respondió. Si no fue
// el primero de la cadena, Page.Fallback es true. Si ninguno reconoce la
// página devuelve ErrNoData.
func (c ListingChain) ParseListingPage(body []byte, pageURL string) (Page, error) {
	var first *Page
	for i, p := range c {
		page, err := p.ParseListingPage(body, pageURL)
		if err != nil {
			continue
		}
		page.Fallback = i > 0
		if mostlyPriced(page.Listings) {
			return page, nil
		}
		if first == nil {
			first = &page
		}
	}
	if first == nil {
		return Page{}, ErrNoData
	}
	return *first, nil
}

// DetailChain lee una ficha con todos sus parsers y los combina: manda el
// primero que responde y los siguientes completan lo que le falta.
type DetailChain []DetailParser

// ParseDetail devuelve el aviso combinado. Listing.Parser es el primer parser
// que respondió y Listing.Fallback indica si no fue el primero de la cadena.
// Si ninguno reconoce la página devuelve ErrNoData.
func (c DetailChain) ParseDetail(body []byte, pageURL string) (Listing, error) {
	var out Listing
	found := false
	for i, p := range c {
		li, err := p.ParseDetail(body, pageURL)
		if err != nil {
			continue
		}
		if !found {
			out, found = li, true
			out.Fallback = i > 0
			continue
		}
		fill(&out, li)
	}
	if !found {
		return Listing{}, ErrNoData
	}
	return out, nil
}

// fill completa en dst lo que no tiene con lo que trae src.
func fill(dst *Listing, src Listing) {
	str := func(d *string, s string) {
		if *d == "" {
			*d = s
		}
	}
	str(&dst.ID, src.ID)
	str(&dst.URL, src.URL)
	str(&dst.Title, src.Title)
	str(&dst.PropertyType, src.PropertyType)
	str(&dst.Operation, src.Operation)
	str(&dst.Seller, src.Seller)
	str(&dst.Description, src.Description)
	if dst.Price == nil {
		dst.Price = src.Price
	}
	if dst.Expenses == nil {
		dst.Expenses = src.Expenses
	}
	if len(dst.Amenities) == 0 {
		dst.Amenities = src.Amenities
	}
	if len(dst.Photos) == 0 {
		dst.Photos = src.Photos
	}
	f, g := &dst.Features, src.Features
	if f.TotalAreaM2 == nil {
		f.TotalAreaM2 = g.TotalAreaM2
	}
	if f.CoveredAreaM2 == nil {
		f.CoveredAreaM2 = g.CoveredAreaM2
	}
	for _, pair := range []struct{ d, s **int }{
		{&f.Rooms, &g.Rooms}, {&f.Bedrooms, &g.Bedrooms}, {&f.Bathrooms, &g.Bathrooms},
		{&f.ParkingSpaces, &g.ParkingSpaces}, {&f.AgeYears, &g.AgeYears},
	} {
		if *pair.d == nil {
			*pair.d = *pair.s
		}
	}
	if len(f.Other) == 0 {
		f.Other = g.Other
	}
	l, m := &dst.Location, src.Location
	str(&l.Address, m.Address)
	str(&l.Neighborhood, m.Neighborhood)
	str(&l.City, m.City)
	str(&l.State, m.State)
	str(&l.Text, m.Text)
	if l.Lat == nil {
		l.Lat = m.Lat
	}
	if l.Lon == nil {
		l.Lon = m.Lon
	}
}
