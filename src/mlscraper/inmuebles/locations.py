"""Ubicaciones conocidas del sitio (spec/inmuebles/locations.json)."""

from __future__ import annotations

# Zonas del sitio (provincias y, en Buenos Aires, sus zonas) con las ciudades
# que ofrece como filtro; en Capital Federal, los barrios. Relevadas el
# 28/12/2026 en las búsquedas de venta.
_PLACES = {
    "bsas-costa-atlantica": """aguas-verdes carilo chapadmalal costa-azul costa-chica costa-del-este costa-esmeralda
        la-lucila-del-mar las-toninas mar-azul mar-chiquita mar-de-ajo mar-de-cobo mar-de-las-pampas
        mar-del-plata mar-del-sur mar-del-tuyu miramar necochea nueva-atlantis ostende pinamar
        punta-medanos san-bernardo san-clemente santa-clara-del-mar santa-teresita valeria-del-mar
        villa-gesell villa-robles""",
    "bsas-gba-norte": """beccar del-viso escobar general-san-martin jose-c-paz los-cardales malvinas-argentinas pilar
        san-fernando san-isidro san-miguel tigre vicente-lopez zelaya""",
    "bsas-gba-oeste": """caseros castelar general-rodriguez hurlingham ituzaingo la-matanza merlo moreno moron
        tres-de-febrero""",
    "bsas-gba-sur": """almirante-brown avellaneda berazategui esteban-echeverria ezeiza florencio-varela la-plata
        lanus lomas-de-zamora presidente-peron quilmes""",
    "buenos-aires-interior": """25-de-mayo 9-de-julio adolfo-alsina alberti arrecifes azul bahia-blanca balcarce baradero
        benito-juarez berisso bolivar bragado brandsen campana canuelas capitan-sarmiento
        carlos-casares carlos-tejedor carmen-de-areco castelli chacabuco chascomus chivilcoy colon
        coronel-dorrego coronel-pringles coronel-rosales coronel-suarez daireaux dolores ensenada
        exaltacion-de-la-cruz florentino-ameghino general-alvarado general-alvear general-arenales
        general-belgrano general-guido general-las-heras general-lavalle general-madariaga
        general-paz general-pueyrredon general-rodriguez general-viamonte general-villegas junin
        la-plata las-flores leandro-n-alem loberia lobos lujan magdalena maipu marcos-paz mercedes
        monte monte-hermoso navarro necochea olavarria patagones pehuajo pellegrini pergamino pila
        pilar puan punta-indio ramallo ranchos rauch roque-perez saavedra saladillo salto
        san-andres-de-giles san-antonio-de-areco san-nicolas san-pedro san-vicente suipacha tandil
        tapalque tornquist trenque-lauquen tres-arroyos veronica villarino zarate""",
    "capital-federal": """agronomia almagro balvanera barracas barrio-norte belgrano belgrano-barrancas belgrano-c
        belgrano-chico belgrano-r boedo botanico caballito chacarita coghlan colegiales congreso
        constitucion flores floresta la-boca las-canitas liniers mataderos monserrat monte-castro
        nueva-pompeya nunez once palermo palermo-chico palermo-hollywood palermo-nuevo palermo-soho
        palermo-viejo parque-avellaneda parque-centenario parque-chacabuco parque-chas
        parque-patricios paternal puerto-madero recoleta retiro saavedra san-cristobal san-nicolas
        san-telmo santa-rita velez-sarsfield versalles villa-crespo villa-del-parque villa-devoto
        villa-gral-mitre villa-lugano villa-luro villa-ortuzar villa-pueyrredon villa-real
        villa-riachuelo villa-soldati villa-urquiza""",
    "catamarca": """ambato ancasti belen capayan fray-mamerto-esquiu la-paz paclin poman
        san-fernando-del-valle-de-catamarca santa-maria tinogasta valle-viejo""",
    "chaco": """12-de-octubre 2-de-abril 25-de-mayo 9-de-julio almirante-brown barranqueras bermejo
        chacabuco comandante-fernandez fray-justo-santa-maria-de-oro general-donovan general-guemes
        independencia libertad libertador-general-san-martin maipu mayor-luis-jorge-fontana
        o-higgins presidencia-de-la-plaza resistencia san-lorenzo""",
    "chubut": """biedma cushamen escalante florentino-ameghino futaleufu gaiman languineo paso-de-indios
        rawson rio-senguer sarmiento tehuelches telsen""",
    "cordoba": """achiras alta-gracia bialet-masse calamuchita colon cordoba cosquin cruz-del-eje docta
        general-san-martin ischilin jesus-maria juarez-celman la-bolsa la-calera la-falda
        los-espinillos malagueno mendiolaza oncativo pocho potrero-de-garay punilla rio-ceballos
        rio-cuarto rio-primero rio-seco rio-segundo san-alberto san-francisco san-javier san-justo
        santa-maria santa-rosa-de-calamuchita tercero-arriba totoral tulumba union villa-allende
        villa-carlos-paz villa-general-belgrano villa-maria villa-santa-rosa""",
    "corrientes": """bella-vista concepcion corrientes curuzu-cuatia empedrado esquina general-alvear general-paz
        goya ituzaingo lavalle mburucuya mercedes monte-caseros paso-de-la-patria paso-de-los-libres
        saladas san-cosme san-luis-del-palmar san-miguel san-roque santo-tome sauce""",
    "entre-rios": """aranguren c-del-uruguay colon colonia-ensayo concordia diamante federacion federal feliciano
        gualeguay gualeguaychu gualeguaycito hernandez islas-del-ibicuy la-paz libertador-san-martin
        maria-grande nogoya parana puiggari ramirez rosario-del-tala san-benito san-salvador viale
        victoria villaguay""",
    "formosa": """bermejo formosa matacos patino pilagas pilcomayo pirane""",
    "jujuy": """doctor-manuel-belgrano el-carmen humahuaca palpala san-antonio san-pedro
        san-salvador-de-jujuy santa-barbara tilcara tumbaya valle-grande""",
    "la-pampa": """atreuco caleu-caleu catrilo chalileo curaco hucal lihuel-calel limay-mahuida loventue maraco
        puelen rancul realico santa-rosa toay utracan""",
    "la-rioja": """castro-barros chamical chilecito general-angel-v-penaloza general-belgrano general-lamadrid
        general-san-martin independencia la-rioja-capital rosario-vera-penaloza
        san-blas-de-los-sauces sanagasta vinchina""",
    "mendoza": """general-alvear godoy-cruz guaymallen junin la-paz las-heras lavalle lujan-de-cuyo maipu
        malargue mendoza rivadavia san-carlos san-martin san-rafael santa-rosa tunuyan tupungato""",
    "misiones": """25-de-mayo apostoles cainguas candelaria concepcion eldorado garupa general-manuel-belgrano
        guarani iguazu leandro-n-alem libertador-grl-san-martin montecarlo obera posadas san-ignacio
        san-javier san-pedro""",
    "neuquen": """alumine anelo arroyito catan-lil centenario chos-malal collon-cura confluencia cutral-co
        huiliches lacar loncopue los-lagos minas neuquen norquin pehuenches picun-leufu picunches
        plottier quila-quina san-martin-de-los-andes senillosa villa-la-angostura zapala""",
    "rio-negro": """25-de-mayo avellaneda bariloche cinco-saltos cipolletti conesa el-bolson el-cuy general-roca
        pichi-mahuida pilcaniyeu san-antonio valcheta viedma""",
    "salta": """anta cachi cafayate cerrillos chicoana general-guemes gral-jose-de-san-martin guachipas
        la-caldera la-vina metan oran rivadavia rosario-de-la-frontera rosario-de-lerma salta
        san-carlos san-lorenzo santa-victoria""",
    "san-juan": """25-de-mayo albardon angaco calingasta caucete chimbas iglesia jachal pocito rawson rivadavia
        san-juan-capital san-martin santa-lucia sarmiento ullum valle-fertil zonda""",
    "san-luis": """ayacucho belgrano chacabuco coronel-pringles general-pedernera gobernador-dupuy junin
        libertador-gral-san-martin san-luis""",
    "santa-cruz": """deseado lago-argentino lago-buenos-aires magallanes rio-chico rio-gallegos""",
    "santa-fe": """9-de-julio aldao belgrano caseros castellanos constitucion coronel-rodolfo-s-dominguez funes
        garay general-lopez general-obligado granadero-baigorria iriondo la-capital las-colonias
        rafaela roldan rosario san-cristobal san-javier san-jeronimo san-jeronimo-sud san-justo
        san-lorenzo san-martin santa-fe-capital santo-tome sauce-viejo vera""",
    "santiago-del-estero": """aguirre alberdi atamisqui avellaneda belgrano choya copo figueroa general-taboada guasayan
        jimenez juan-f-ibarra la-banda moreno pellegrini quebrachos rivadavia robles salavina
        san-martin santiago-del-estero sarmiento silipica termas-de-rio-hondo villa-general-mitre
        villa-ojo-de-agua""",
    "tierra-del-fuego": """rio-grande ushuaia""",
    "tucuman": """burruyacu chicligasta cruz-alta famailla graneros juan-bautista-alberdi leales lules
        monteros raco san-miguel-de-tucuman simoca tafi-del-valle tafi-viejo trancas yerba-buena""",
}


def locations() -> list[str]:
    """Ubicaciones conocidas, listas para Query.location: cada zona y, debajo,
    sus ciudades o barrios ("cordoba", "cordoba/villa-carlos-paz"), en orden
    alfabético. Una búsqueda acepta cualquier ruta del sitio, no solo estas."""
    out = []
    for zone in sorted(_PLACES):
        out.append(zone)
        out.extend(f"{zone}/{place}" for place in _PLACES[zone].split())
    return out
