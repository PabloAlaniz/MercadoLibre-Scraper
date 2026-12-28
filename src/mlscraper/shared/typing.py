"""Tipos que comparten los núcleos."""

from typing import Any

# Un objeto JSON tal como llega del sitio: sus valores no tienen tipo conocido.
JsonObject = dict[str, Any]
# El cuerpo de una página, como bytes o ya decodificado.
Body = bytes | str
