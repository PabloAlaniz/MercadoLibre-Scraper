package inmuebles_test

import (
	"errors"
	"math"
	"testing"
	"time"

	"github.com/pabloalaniz/mercadolibre-scraper/go/inmuebles"
)

// paceJSON es una política como la escribe spec/inmuebles/pace.json: en
// segundos.
type paceJSON struct {
	MinDelay     float64 `json:"min_delay"`
	MaxDelay     float64 `json:"max_delay"`
	RestEvery    int     `json:"rest_every"`
	RestMin      float64 `json:"rest_min"`
	RestMax      float64 `json:"rest_max"`
	MaxPages     int     `json:"max_pages"`
	MaxRetries   int     `json:"max_retries"`
	BlockWait    float64 `json:"block_wait"`
	BlockBackoff float64 `json:"block_backoff"`
	MaxBlockWait float64 `json:"max_block_wait"`
	Slowdown     float64 `json:"slowdown"`
}

func secs(s float64) time.Duration { return time.Duration(s * float64(time.Second)) }

func (j paceJSON) pace() inmuebles.Pace {
	return inmuebles.Pace{
		MinDelay: secs(j.MinDelay), MaxDelay: secs(j.MaxDelay),
		RestEvery: j.RestEvery, RestMin: secs(j.RestMin), RestMax: secs(j.RestMax),
		MaxPages: j.MaxPages, MaxRetries: j.MaxRetries,
		BlockWait: secs(j.BlockWait), BlockBackoff: j.BlockBackoff, MaxBlockWait: secs(j.MaxBlockWait),
		Slowdown: j.Slowdown,
	}
}

type paceVectors struct {
	Profiles       map[string]paceJSON `json:"profiles"`
	DefaultProfile string              `json:"default_profile"`
	Delay          []struct {
		Profile string  `json:"profile"`
		Done    int     `json:"done"`
		Blocked bool    `json:"blocked"`
		Rnd     float64 `json:"rnd"`
		Want    float64 `json:"want"`
	} `json:"delay"`
	BlockWait []struct {
		Profile string   `json:"profile"`
		Attempt int      `json:"attempt"`
		Want    *float64 `json:"want"`
	} `json:"block_wait"`
	Invalid []struct {
		Reason string             `json:"reason"`
		Change map[string]float64 `json:"change"`
	} `json:"invalid"`
}

func near(got time.Duration, want float64) bool {
	return math.Abs(got.Seconds()-want) < 1e-6
}

func TestPaceProfiles(t *testing.T) {
	var v paceVectors
	loadJSON(t, "pace.json", &v)
	if len(v.Profiles) == 0 || len(v.Profiles) != len(inmuebles.PaceProfiles()) {
		t.Fatalf("pace.json tiene %d perfiles y el paquete %d", len(v.Profiles), len(inmuebles.PaceProfiles()))
	}
	if v.DefaultProfile != inmuebles.DefaultPace {
		t.Errorf("perfil por defecto %q, la especificación dice %q", inmuebles.DefaultPace, v.DefaultProfile)
	}
	for _, name := range inmuebles.PaceProfiles() {
		got, ok := inmuebles.PaceProfile(name)
		want, inSpec := v.Profiles[name]
		if !ok || !inSpec || got != want.pace() {
			t.Errorf("perfil %q:\n got %+v\nwant %+v", name, got, want.pace())
		}
		if err := got.Validate(); err != nil {
			t.Errorf("perfil %q: %v", name, err)
		}
	}
	if _, ok := inmuebles.PaceProfile("turbo"); ok {
		t.Error("el perfil turbo no existe")
	}
	if (inmuebles.Pace{}).Validate() != nil {
		t.Error("el valor cero tiene que ser válido")
	}
}

func TestPaceDelay(t *testing.T) {
	var v paceVectors
	loadJSON(t, "pace.json", &v)
	if len(v.Delay) == 0 || len(v.BlockWait) == 0 {
		t.Fatal("pace.json sin casos")
	}
	for _, c := range v.Delay {
		p, _ := inmuebles.PaceProfile(c.Profile)
		if got := p.Delay(c.Done, c.Blocked, c.Rnd); !near(got, c.Want) {
			t.Errorf("%s done=%d blocked=%v rnd=%v: %s, quería %vs", c.Profile, c.Done, c.Blocked, c.Rnd, got, c.Want)
		}
	}
	for _, c := range v.BlockWait {
		p, _ := inmuebles.PaceProfile(c.Profile)
		got, ok := p.BlockWaitFor(c.Attempt)
		switch {
		case c.Want == nil && (ok || got != 0):
			t.Errorf("%s intento %d: %s, %v; no quedaban reintentos", c.Profile, c.Attempt, got, ok)
		case c.Want != nil && (!ok || !near(got, *c.Want)):
			t.Errorf("%s intento %d: %s, %v; quería %vs", c.Profile, c.Attempt, got, ok, *c.Want)
		}
	}
}

func TestPaceValidate(t *testing.T) {
	var v paceVectors
	loadJSON(t, "pace.json", &v)
	if len(v.Invalid) == 0 {
		t.Fatal("pace.json sin casos inválidos")
	}
	for _, c := range v.Invalid {
		j := v.Profiles["normal"]
		for field, value := range c.Change {
			switch field {
			case "min_delay":
				j.MinDelay = value
			case "max_delay":
				j.MaxDelay = value
			case "rest_every":
				j.RestEvery = int(value)
			case "rest_min":
				j.RestMin = value
			case "rest_max":
				j.RestMax = value
			case "max_pages":
				j.MaxPages = int(value)
			case "max_retries":
				j.MaxRetries = int(value)
			case "block_wait":
				j.BlockWait = value
			case "block_backoff":
				j.BlockBackoff = value
			case "max_block_wait":
				j.MaxBlockWait = value
			case "slowdown":
				j.Slowdown = value
			default:
				t.Fatalf("%s: campo desconocido %q", c.Reason, field)
			}
		}
		if err := j.pace().Validate(); !errors.Is(err, inmuebles.ErrInvalidPace) {
			t.Errorf("%s: quería ErrInvalidPace, dio %v", c.Reason, err)
		}
	}
}

func TestPaceFactorsMustBeNumbers(t *testing.T) {
	for _, bad := range []float64{math.NaN(), math.Inf(1)} {
		p, _ := inmuebles.PaceProfile(inmuebles.DefaultPace)
		p.Slowdown = bad
		if err := p.Validate(); !errors.Is(err, inmuebles.ErrInvalidPace) {
			t.Errorf("Slowdown %v: %v", bad, err)
		}
		p, _ = inmuebles.PaceProfile(inmuebles.DefaultPace)
		p.BlockBackoff = bad
		if err := p.Validate(); !errors.Is(err, inmuebles.ErrInvalidPace) {
			t.Errorf("BlockBackoff %v: %v", bad, err)
		}
	}
}
