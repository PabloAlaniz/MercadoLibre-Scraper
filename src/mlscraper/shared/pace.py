"""Política de ritmo para pedirle páginas al sitio (spec/inmuebles/pace.json).

Son solo datos y cuentas: el núcleo no baja páginas ni duerme. Quien las baja
le pregunta a `Pace` cuánto esperar antes de cada pedido y qué hacer cuando el
sitio bloquea (ver `mlscraper.shared.site`). Los tiempos van en segundos.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Any

from mlscraper.shared.errors import InvalidPaceError

PACE_OFF = "off"
PACE_FAST = "rapido"
PACE_NORMAL = "normal"
PACE_CAUTIOUS = "cauto"
DEFAULT_PACE = PACE_NORMAL


@dataclass(frozen=True)
class Pace:
    """Cuánto esperar entre pedidos y cómo reintentar ante un bloqueo. El
    valor por defecto no espera ni reintenta."""

    # La pausa entre un pedido y el siguiente se sortea entre estos dos.
    min_delay: float = 0
    max_delay: float = 0
    # Cada `rest_every` pedidos, un descanso entre rest_min y rest_max (0: sin descansos).
    rest_every: int = 0
    rest_min: float = 0
    rest_max: float = 0
    # Tope de páginas de resultados por corrida (0: sin tope).
    max_pages: int = 0
    # Cuántas veces se vuelve a pedir una página bloqueada.
    max_retries: int = 0
    # Espera antes del primer reintento; cada uno siguiente espera
    # `block_backoff` veces más, hasta `max_block_wait` (0: sin tope).
    block_wait: float = 0
    block_backoff: float = 1
    max_block_wait: float = 0
    # Multiplica las pausas del resto de la corrida después de un bloqueo.
    slowdown: float = 1

    def validate(self) -> Pace:
        """Devuelve la misma política, o InvalidPaceError con el motivo."""
        problems = [
            (min(self.min_delay, self.rest_min, self.block_wait, self.max_block_wait) < 0, "las esperas no pueden ser negativas"),
            (
                self.max_delay < self.min_delay,
                f"la pausa máxima ({self.max_delay}) es menor que la mínima ({self.min_delay})",
            ),
            (
                self.rest_max < self.rest_min,
                f"el descanso máximo ({self.rest_max}) es menor que el mínimo ({self.rest_min})",
            ),
            (min(self.rest_every, self.max_pages, self.max_retries) < 0, "las cantidades no pueden ser negativas"),
            (
                self.max_retries > 0 and self.block_wait == 0,
                "para reintentar hace falta una espera ante el bloqueo",
            ),
            (
                not (math.isfinite(self.block_backoff) and math.isfinite(self.slowdown)),
                "el retroceso y la desaceleración tienen que ser números",
            ),
            (
                self.block_backoff != 0 and self.block_backoff < 1,
                f"el retroceso ({self.block_backoff}) tiene que ser 1 o más",
            ),
            (
                self.max_block_wait != 0 and self.max_block_wait < self.block_wait,
                f"el tope de espera ({self.max_block_wait}) es menor que la espera ({self.block_wait})",
            ),
            (
                self.slowdown != 0 and self.slowdown < 1,
                f"después de un bloqueo no se puede ir más rápido ({self.slowdown})",
            ),
        ]
        for wrong, reason in problems:
            if wrong:
                raise InvalidPaceError(reason)
        return self

    def delay(self, done: int, *, blocked: bool, rnd: float) -> float:
        """Cuánto esperar antes del próximo pedido. `done` son los pedidos ya
        hechos en la corrida (antes del primero no se espera), `blocked` dice
        si el sitio ya bloqueó en esta corrida y `rnd` es un número al azar
        entre 0 y 1 que elige el punto del rango."""
        if done <= 0:
            return 0
        low, high = self.min_delay, self.max_delay
        if self.rest_every > 0 and done % self.rest_every == 0:
            low, high = self.rest_min, self.rest_max
        wait = low + min(max(rnd, 0), 1) * (high - low)
        return wait * self.slowdown if blocked and self.slowdown > 1 else wait

    def block_wait_for(self, attempt: int) -> float | None:
        """Cuánto esperar antes de volver a pedir una página bloqueada.
        `attempt` es el número de reintento, desde 1. None cuando ya no quedan
        reintentos: ahí se corta y se devuelve lo leído."""
        if attempt < 1 or attempt > self.max_retries:
            return None
        wait = self.block_wait * max(self.block_backoff, 1) ** (attempt - 1)
        return min(wait, self.max_block_wait) if self.max_block_wait > 0 else wait


_PROFILES = {
    PACE_OFF: Pace(),
    PACE_FAST: Pace(
        min_delay=2,
        max_delay=4,
        rest_every=20,
        rest_min=15,
        rest_max=30,
        max_retries=2,
        block_wait=300,
        block_backoff=3,
        max_block_wait=3600,
        slowdown=2,
    ),
    PACE_NORMAL: Pace(
        min_delay=4,
        max_delay=9,
        rest_every=10,
        rest_min=30,
        rest_max=60,
        max_retries=3,
        block_wait=300,
        block_backoff=3,
        max_block_wait=3600,
        slowdown=2,
    ),
    PACE_CAUTIOUS: Pace(
        min_delay=8,
        max_delay=20,
        rest_every=5,
        rest_min=60,
        rest_max=120,
        max_pages=20,
        max_retries=3,
        block_wait=900,
        block_backoff=3,
        max_block_wait=7200,
        slowdown=2,
    ),
}


def pace_profiles() -> list[str]:
    """Nombres de los perfiles, del más rápido al más cauto."""
    return list(_PROFILES)


def pace_profile(name: str, **changes: Any) -> Pace:
    """Un perfil por su nombre: "off" (sin esperas ni reintentos, para
    pruebas), "rapido", "normal" o "cauto". `changes` pisa campos sueltos; el
    resultado se valida."""
    if name not in _PROFILES:
        raise InvalidPaceError(f"perfil {name!r} (opciones: {', '.join(_PROFILES)})")
    return replace(_PROFILES[name], **changes).validate()
