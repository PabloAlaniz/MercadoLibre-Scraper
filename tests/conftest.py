"""Ajustes comunes de las pruebas."""

import os

from hypothesis import settings

# Sin límite de tiempo por caso: en una máquina lenta una lectura tarda más y
# eso no es un fallo. El perfil largo es el de la revisión semanal.
settings.register_profile("mlscraper", deadline=None)
settings.register_profile("largo", deadline=None, max_examples=5000)
settings.load_profile(os.environ.get("HYPOTHESIS_PROFILE", "mlscraper"))
