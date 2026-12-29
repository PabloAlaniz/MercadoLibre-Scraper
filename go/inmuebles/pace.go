package inmuebles

import (
	"fmt"
	"math"
	"time"
)

// Pace es la política de ritmo para pedirle páginas al sitio: cuánto esperar
// entre pedidos y qué hacer cuando bloquea (ver IsVerificationURL). Son solo
// datos y cuentas: el paquete no baja páginas ni duerme; quien las baja le
// pregunta a Pace cuánto esperar.
//
// El valor cero no espera ni reintenta.
type Pace struct {
	// MinDelay y MaxDelay acotan la pausa entre un pedido y el siguiente; la
	// pausa se sortea entre los dos.
	MinDelay, MaxDelay time.Duration
	// RestEvery pide un descanso más largo, entre RestMin y RestMax, cada esa
	// cantidad de pedidos (0: sin descansos).
	RestEvery        int
	RestMin, RestMax time.Duration
	// MaxPages es el tope de páginas de resultados por corrida (0: sin tope).
	MaxPages int
	// MaxRetries es cuántas veces se vuelve a pedir una página bloqueada.
	MaxRetries int
	// BlockWait es la espera antes del primer reintento; cada reintento
	// siguiente espera BlockBackoff veces más, hasta MaxBlockWait (0: sin
	// tope).
	BlockWait    time.Duration
	BlockBackoff float64
	MaxBlockWait time.Duration
	// Slowdown multiplica las pausas del resto de la corrida después de un
	// bloqueo.
	Slowdown float64
}

// Perfiles de ritmo.
const (
	PaceOff      = "off"
	PaceFast     = "rapido"
	PaceNormal   = "normal"
	PaceCautious = "cauto"
)

// DefaultPace es el perfil que se recomienda si no se elige otro.
const DefaultPace = PaceNormal

var paceProfiles = map[string]Pace{
	PaceOff: {BlockBackoff: 1, Slowdown: 1},
	PaceFast: {
		MinDelay: 2 * time.Second, MaxDelay: 4 * time.Second,
		RestEvery: 20, RestMin: 15 * time.Second, RestMax: 30 * time.Second,
		MaxRetries: 2, BlockWait: 5 * time.Minute, BlockBackoff: 3, MaxBlockWait: time.Hour, Slowdown: 2,
	},
	PaceNormal: {
		MinDelay: 4 * time.Second, MaxDelay: 9 * time.Second,
		RestEvery: 10, RestMin: 30 * time.Second, RestMax: time.Minute,
		MaxRetries: 3, BlockWait: 5 * time.Minute, BlockBackoff: 3, MaxBlockWait: time.Hour, Slowdown: 2,
	},
	PaceCautious: {
		MinDelay: 8 * time.Second, MaxDelay: 20 * time.Second,
		RestEvery: 5, RestMin: time.Minute, RestMax: 2 * time.Minute, MaxPages: 20,
		MaxRetries: 3, BlockWait: 15 * time.Minute, BlockBackoff: 3, MaxBlockWait: 2 * time.Hour, Slowdown: 2,
	},
}

// PaceProfiles devuelve los nombres de los perfiles, del más rápido al más
// cauto.
func PaceProfiles() []string { return []string{PaceOff, PaceFast, PaceNormal, PaceCautious} }

// PaceProfile devuelve un perfil por su nombre: "off" (sin esperas ni
// reintentos, para pruebas), "rapido", "normal" o "cauto".
func PaceProfile(name string) (Pace, bool) {
	p, ok := paceProfiles[name]
	return p, ok
}

func badPace(format string, a ...any) error {
	return fmt.Errorf("%w: %s", ErrInvalidPace, fmt.Sprintf(format, a...))
}

// Validate indica si la política tiene sentido; si no, devuelve
// ErrInvalidPace con el motivo.
func (p Pace) Validate() error {
	problems := []struct {
		wrong  bool
		reason string
	}{
		{p.MinDelay < 0 || p.RestMin < 0 || p.BlockWait < 0 || p.MaxBlockWait < 0, "las esperas no pueden ser negativas"},
		{p.MaxDelay < p.MinDelay, fmt.Sprintf("la pausa máxima (%s) es menor que la mínima (%s)", p.MaxDelay, p.MinDelay)},
		{p.RestMax < p.RestMin, fmt.Sprintf("el descanso máximo (%s) es menor que el mínimo (%s)", p.RestMax, p.RestMin)},
		{p.RestEvery < 0 || p.MaxPages < 0 || p.MaxRetries < 0, "las cantidades no pueden ser negativas"},
		{p.MaxRetries > 0 && p.BlockWait == 0, "para reintentar hace falta una espera ante el bloqueo"},
		{math.IsNaN(p.BlockBackoff) || math.IsNaN(p.Slowdown) || math.IsInf(p.BlockBackoff, 0) || math.IsInf(p.Slowdown, 0),
			"el retroceso y la desaceleración tienen que ser números"},
		{p.BlockBackoff != 0 && p.BlockBackoff < 1, fmt.Sprintf("el retroceso (%v) tiene que ser 1 o más", p.BlockBackoff)},
		{
			p.MaxBlockWait != 0 && p.MaxBlockWait < p.BlockWait,
			fmt.Sprintf("el tope de espera (%s) es menor que la espera (%s)", p.MaxBlockWait, p.BlockWait),
		},
		{p.Slowdown != 0 && p.Slowdown < 1, fmt.Sprintf("después de un bloqueo no se puede ir más rápido (%v)", p.Slowdown)},
	}
	for _, problem := range problems {
		if problem.wrong {
			return badPace("%s", problem.reason)
		}
	}
	return nil
}

// Delay dice cuánto esperar antes del próximo pedido. done es la cantidad de
// pedidos ya hechos en la corrida (antes del primero no se espera), blocked
// indica si el sitio ya bloqueó en esta corrida y rnd es un número al azar
// entre 0 y 1 que elige el punto del rango.
func (p Pace) Delay(done int, blocked bool, rnd float64) time.Duration {
	if done <= 0 {
		return 0
	}
	lo, hi := p.MinDelay, p.MaxDelay
	if p.RestEvery > 0 && done%p.RestEvery == 0 {
		lo, hi = p.RestMin, p.RestMax
	}
	rnd = math.Min(math.Max(rnd, 0), 1)
	d := float64(lo) + rnd*float64(hi-lo)
	if blocked && p.Slowdown > 1 {
		d *= p.Slowdown
	}
	return time.Duration(d)
}

// BlockWaitFor dice cuánto esperar antes de volver a pedir una página que el
// sitio bloqueó. attempt es el número de reintento, desde 1. ok es false
// cuando ya no quedan reintentos: ahí se corta y se devuelve lo leído.
func (p Pace) BlockWaitFor(attempt int) (wait time.Duration, ok bool) {
	if attempt < 1 || attempt > p.MaxRetries {
		return 0, false
	}
	d := float64(p.BlockWait) * math.Pow(math.Max(p.BlockBackoff, 1), float64(attempt-1))
	if p.MaxBlockWait > 0 {
		d = math.Min(d, float64(p.MaxBlockWait))
	}
	return time.Duration(d), true
}
