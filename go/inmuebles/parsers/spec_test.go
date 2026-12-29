package parsers_test

import (
	"bytes"
	"compress/gzip"
	"encoding/json"
	"errors"
	"io"
	"os"
	"path/filepath"
	"reflect"
	"regexp"
	"strings"
	"testing"

	"github.com/pabloalaniz/mercadolibre-scraper/go/inmuebles"
	"github.com/pabloalaniz/mercadolibre-scraper/go/inmuebles/parsers"
)

// specDir es la carpeta de pruebas compartidas con la implementación Python.
const specDir = "../../../spec/inmuebles"

type fixture struct {
	File string `json:"file"`
	Kind string `json:"kind"`
	URL  string `json:"url"`
}

func fixtures(t testing.TB) []fixture {
	t.Helper()
	raw, err := os.ReadFile(filepath.Join(specDir, "fixtures.json"))
	if err != nil {
		t.Fatal(err)
	}
	var f struct {
		Fixtures []fixture `json:"fixtures"`
	}
	if err := json.Unmarshal(raw, &f); err != nil {
		t.Fatal(err)
	}
	if len(f.Fixtures) == 0 {
		t.Fatal("fixtures.json sin fixtures")
	}
	return f.Fixtures
}

func body(t testing.TB, name string) []byte {
	t.Helper()
	raw, err := os.ReadFile(filepath.Join(specDir, "fixtures", name))
	if err != nil {
		t.Fatal(err)
	}
	if !strings.HasSuffix(name, ".gz") {
		return raw
	}
	zr, err := gzip.NewReader(bytes.NewReader(raw))
	if err != nil {
		t.Fatal(err)
	}
	out, err := io.ReadAll(zr)
	if err != nil {
		t.Fatal(err)
	}
	return out
}

var extRe = regexp.MustCompile(`\.html(\.gz)?$`)

// check compara un resultado con expected/{fixture}.{parser}.json. Un
// "fallback" ausente vale false.
func check(t *testing.T, fx fixture, parser string, got any, err error) {
	t.Helper()
	name := extRe.ReplaceAllString(fx.File, "") + "." + parser + ".json"
	raw, rerr := os.ReadFile(filepath.Join(specDir, "expected", name))
	if rerr != nil {
		t.Fatal(rerr)
	}
	var want map[string]any
	if jerr := json.Unmarshal(raw, &want); jerr != nil {
		t.Fatalf("%s: %v", name, jerr)
	}
	if want["error"] == "no_data" {
		if !errors.Is(err, inmuebles.ErrNoData) {
			t.Errorf("%s: quería ErrNoData, dio %v", name, err)
		}
		return
	}
	if err != nil {
		t.Fatalf("%s: %v", name, err)
	}
	enc, merr := json.Marshal(got)
	if merr != nil {
		t.Fatal(merr)
	}
	var have map[string]any
	if jerr := json.Unmarshal(enc, &have); jerr != nil {
		t.Fatal(jerr)
	}
	for _, m := range []map[string]any{want, have} {
		if m["fallback"] == false {
			delete(m, "fallback")
		}
	}
	if reflect.DeepEqual(want, have) {
		return
	}
	t.Errorf("%s: el resultado no coincide con el esperado", name)
	diff(t, "", want, have)
}

// diff informa las primeras diferencias, para no volcar 48 avisos.
func diff(t *testing.T, path string, want, have any) {
	t.Helper()
	if reflect.DeepEqual(want, have) {
		return
	}
	wm, wok := want.(map[string]any)
	hm, hok := have.(map[string]any)
	if wok && hok {
		for k := range wm {
			diff(t, path+"."+k, wm[k], hm[k])
		}
		for k := range hm {
			if _, ok := wm[k]; !ok {
				t.Errorf("  %s.%s: sobra %v", path, k, hm[k])
			}
		}
		return
	}
	wl, wok := want.([]any)
	hl, hok := have.([]any)
	if wok && hok && len(wl) == len(hl) {
		shown := 0
		for i := range wl {
			if !reflect.DeepEqual(wl[i], hl[i]) && shown < 3 {
				diff(t, path+"["+string(rune('0'+i%10))+"]", wl[i], hl[i])
				shown++
			}
		}
		return
	}
	t.Errorf("  %s: quería %v, dio %v", path, want, have)
}

func TestListingParsers(t *testing.T) {
	each := map[string]inmuebles.ListingPageParser{"state": parsers.State{}, "jsonld": parsers.JSONLD{}, "html": parsers.HTML{}}
	for _, fx := range fixtures(t) {
		if fx.Kind != "listing" {
			continue
		}
		b := body(t, fx.File)
		for name, p := range each {
			if p.Name() != name {
				t.Errorf("el parser %q dice llamarse %q", name, p.Name())
			}
			got, err := p.ParseListingPage(b, fx.URL)
			check(t, fx, name, got, err)
		}
		got, err := parsers.Default().ParseListingPage(b, fx.URL)
		check(t, fx, "chain", got, err)
		if err == nil {
			guarantees(t, fx.File, got)
		}
	}
}

func TestDetailParsers(t *testing.T) {
	each := map[string]inmuebles.DetailParser{"state": parsers.State{}, "jsonld": parsers.JSONLD{}, "html": parsers.HTML{}}
	for _, fx := range fixtures(t) {
		if fx.Kind != "detail" {
			continue
		}
		b := body(t, fx.File)
		for name, p := range each {
			got, err := p.ParseDetail(b, fx.URL)
			check(t, fx, name, got, err)
		}
		got, err := parsers.Default().ParseDetail(b, fx.URL)
		check(t, fx, "chain", got, err)
	}
}

// guarantees verifica las garantías de la especificación (sección 6).
func guarantees(t *testing.T, name string, p inmuebles.Page) {
	t.Helper()
	seen := map[string]bool{}
	for _, l := range p.Listings {
		if id, ok := inmuebles.ListingID(l.URL); !ok || id != l.ID {
			t.Errorf("%s: el aviso %q no coincide con su URL %q", name, l.ID, l.URL)
		}
		if seen[l.ID] {
			t.Errorf("%s: id repetido %s", name, l.ID)
		}
		seen[l.ID] = true
	}
	if len(p.Listings) > inmuebles.PageSize {
		t.Errorf("%s: %d avisos en una página", name, len(p.Listings))
	}
	if len(p.Listings) > 0 && (p.Paging.Total < len(p.Listings) || p.Paging.Pages < 1 || p.Paging.Page < 1) {
		t.Errorf("%s: paginación %+v", name, p.Paging)
	}
}

// TestFallback: sin el estado embebido, la cadena responde con el siguiente
// parser y lo avisa.
func TestFallback(t *testing.T) {
	for _, fx := range fixtures(t) {
		if !strings.HasSuffix(fx.File, ".gz") {
			continue
		}
		b := bytes.ReplaceAll(body(t, fx.File), []byte("_n.ctx.r="), []byte("_n.ctx.x="))
		if fx.Kind == "listing" {
			got, err := parsers.Default().ParseListingPage(b, fx.URL)
			if err != nil || got.Parser != "jsonld" || !got.Fallback || len(got.Listings) != inmuebles.PageSize {
				t.Errorf("%s: parser %q, respaldo %v, %d avisos, %v", fx.File, got.Parser, got.Fallback, len(got.Listings), err)
			}
			continue
		}
		got, err := parsers.Default().ParseDetail(b, fx.URL)
		if err != nil || got.Parser != "jsonld" || !got.Fallback {
			t.Fatalf("%s: parser %q, respaldo %v, %v", fx.File, got.Parser, got.Fallback, err)
		}
		// Lo que el JSON-LD no trae lo completa el HTML.
		if got.Features.Rooms == nil || got.Description == "" || got.Location.Lat == nil || got.Price == nil {
			t.Errorf("%s: la ficha de respaldo quedó incompleta: %+v", fx.File, got)
		}
	}
}

// TestFallbackToHTML: sin el estado embebido ni el JSON-LD, el listado se lee
// de las tarjetas, con los mismos avisos que da el estado.
func TestFallbackToHTML(t *testing.T) {
	for _, fx := range fixtures(t) {
		if fx.Kind != "listing" || !strings.HasSuffix(fx.File, ".gz") {
			continue
		}
		full := body(t, fx.File)
		want, err := parsers.State{}.ParseListingPage(full, fx.URL)
		if err != nil {
			t.Fatal(err)
		}
		b := bytes.ReplaceAll(full, []byte("_n.ctx.r="), []byte("_n.ctx.x="))
		b = bytes.ReplaceAll(b, []byte("application/ld+json"), []byte("application/x-nada"))
		got, err := parsers.Default().ParseListingPage(b, fx.URL)
		if err != nil || got.Parser != "html" || !got.Fallback || len(got.Listings) != len(want.Listings) {
			t.Fatalf("%s: parser %q, respaldo %v, %d avisos, %v", fx.File, got.Parser, got.Fallback, len(got.Listings), err)
		}
		if got.Paging != want.Paging {
			t.Errorf("%s: paginación %+v, el estado da %+v", fx.File, got.Paging, want.Paging)
		}
		for i, l := range got.Listings {
			w := want.Listings[i]
			if l.ID != w.ID || l.Title != w.Title || !reflect.DeepEqual(l.Price, w.Price) || !reflect.DeepEqual(l.Features, w.Features) ||
				l.Location != w.Location || l.PropertyType != w.PropertyType || l.Operation != w.Operation || l.Development != w.Development {
				t.Errorf("%s: el aviso %d difiere del estado:\n html  %+v\n state %+v", fx.File, i, l, w)
			}
		}
		guarantees(t, fx.File, got)
	}
}

// TestPagesCap: el total puede ser enorme, pero el sitio muestra MaxPages.
func TestPagesCap(t *testing.T) {
	card := `<div class="poly-card"><a class="poly-component__title" href="https://casa.mercadolibre.com.ar/MLA-2293165695-x-_JM">Casa</a></div>`
	in := []byte(`<span class="ui-search-search-result__quantity-results">506.012 resultados</span>` + card)
	got, err := parsers.HTML{}.ParseListingPage(in, "")
	if err != nil || got.Paging.Total != 506012 || got.Paging.Pages != inmuebles.MaxPages || got.Paging.Page != 1 {
		t.Errorf("paginación %+v, %v", got.Paging, err)
	}
}

type tolerance struct {
	Listing []struct {
		Name     string `json:"name"`
		Body     string `json:"body"`
		NoData   bool   `json:"no_data"`
		Listings int    `json:"listings"`
		Priced   int    `json:"priced"`
		Parser   string `json:"parser"`
	} `json:"listing"`
	Detail []struct {
		Name string   `json:"name"`
		Body string   `json:"body"`
		Lat  *float64 `json:"lat"`
		Lon  *float64 `json:"lon"`
	} `json:"detail"`
	Garbage []string `json:"garbage"`
}

func toleranceCases(t testing.TB) tolerance {
	t.Helper()
	raw, err := os.ReadFile(filepath.Join(specDir, "tolerance.json"))
	if err != nil {
		t.Fatal(err)
	}
	var v tolerance
	if err := json.Unmarshal(raw, &v); err != nil {
		t.Fatal(err)
	}
	if len(v.Listing) == 0 || len(v.Detail) == 0 || len(v.Garbage) == 0 {
		t.Fatal("tolerance.json incompleto")
	}
	return v
}

const detailURL = "https://departamento.mercadolibre.com.ar/MLA-1000000001-x-_JM"

// TestGarbage: entradas rotas dan ErrNoData, nunca un pánico.
func TestGarbage(t *testing.T) {
	for _, in := range toleranceCases(t).Garbage {
		if p, err := parsers.Default().ParseListingPage([]byte(in), "https://inmuebles.mercadolibre.com.ar/alquiler/"); err == nil && len(p.Listings) > 0 {
			t.Errorf("listado %q: %+v", in, p)
		}
		if l, err := parsers.Default().ParseDetail([]byte(in), "https://inmuebles.mercadolibre.com.ar/alquiler/"); !errors.Is(err, inmuebles.ErrNoData) {
			t.Errorf("ficha %q: %+v, %v", in, l, err)
		}
	}
}

// TestBrokenDatum: un dato con un tipo inesperado se pierde solo.
func TestBrokenDatum(t *testing.T) {
	for _, c := range toleranceCases(t).Listing {
		t.Run(c.Name, func(t *testing.T) {
			p, err := parsers.Default().ParseListingPage([]byte(c.Body), "")
			if c.NoData {
				if !errors.Is(err, inmuebles.ErrNoData) {
					t.Fatalf("quería ErrNoData, dio %+v, %v", p, err)
				}
				return
			}
			if err != nil {
				t.Fatal(err)
			}
			priced := 0
			for _, li := range p.Listings {
				if li.Price != nil {
					priced++
				}
			}
			if len(p.Listings) != c.Listings || priced != c.Priced || p.Parser != c.Parser || p.Fallback != (c.Parser != inmuebles.ParserState) {
				t.Errorf("dio %d avisos, %d con precio, capa %s (fallback %v); quería %d, %d, %s",
					len(p.Listings), priced, p.Parser, p.Fallback, c.Listings, c.Priced, c.Parser)
			}
		})
	}
}

// TestCoordinates: las dos coordenadas o ninguna, y siempre números.
func TestCoordinates(t *testing.T) {
	same := func(a, b *float64) bool { return (a == nil) == (b == nil) && (a == nil || *a == *b) }
	for _, c := range toleranceCases(t).Detail {
		t.Run(c.Name, func(t *testing.T) {
			li, err := parsers.Default().ParseDetail([]byte(c.Body), detailURL)
			if err != nil {
				t.Fatal(err)
			}
			if !same(li.Location.Lat, c.Lat) || !same(li.Location.Lon, c.Lon) {
				t.Errorf("dio %v, %v", li.Location.Lat, li.Location.Lon)
			}
		})
	}
}

// TestHTMLDetailNeedsURL: sin la URL de la ficha el HTML no alcanza.
func TestHTMLDetailNeedsURL(t *testing.T) {
	body := []byte(`<h1 class="ui-pdp-title">Depto</h1>`)
	if li, err := (parsers.HTML{}).ParseDetail(body, detailURL); err != nil || li.ID != "MLA1000000001" {
		t.Errorf("con la URL: %+v, %v", li, err)
	}
	if li, err := (parsers.HTML{}).ParseDetail(body, "https://inmuebles.mercadolibre.com.ar/alquiler/"); !errors.Is(err, inmuebles.ErrNoData) {
		t.Errorf("sin la URL: %+v, %v", li, err)
	}
}
