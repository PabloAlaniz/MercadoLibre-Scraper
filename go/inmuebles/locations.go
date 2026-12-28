package inmuebles

import "strings"

const capitalFederal = "capital-federal"

// barriosCABA son los barrios de Capital Federal que el sitio ofrece como
// filtro (relevados el 27/12/2026).
var barriosCABA = strings.Fields(`agronomia almagro balvanera barracas barrio-norte belgrano
	belgrano-barrancas belgrano-c belgrano-chico belgrano-r boedo botanico caballito chacarita
	coghlan colegiales congreso constitucion flores floresta la-boca las-canitas liniers mataderos
	monserrat monte-castro nueva-pompeya nunez once palermo palermo-chico palermo-hollywood
	palermo-nuevo palermo-soho palermo-viejo parque-avellaneda parque-centenario parque-chacabuco
	parque-chas parque-patricios paternal puerto-madero recoleta retiro saavedra san-cristobal
	san-nicolas san-telmo santa-rita velez-sarsfield versalles villa-crespo villa-del-parque
	villa-devoto villa-gral-mitre villa-lugano villa-luro villa-ortuzar villa-pueyrredon villa-real
	villa-riachuelo villa-soldati villa-urquiza`)

// Locations devuelve las ubicaciones conocidas, como rutas del sitio listas
// para Query.Location: Capital Federal y sus barrios. Una búsqueda acepta
// cualquier ruta del sitio, no solo estas.
func Locations() []string {
	out := make([]string, 0, len(barriosCABA)+1)
	out = append(out, capitalFederal)
	for _, b := range barriosCABA {
		out = append(out, capitalFederal+"/"+b)
	}
	return out
}
