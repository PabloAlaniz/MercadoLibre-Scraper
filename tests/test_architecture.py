"""Dependency rules between the layers of the package.

Each layer may import only the ones listed for it, and the inner layers may
not use libraries that talk to the network or draw an interface.
"""

import ast
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src" / "mlscraper"

# layer -> layers of the package it may import (besides itself)
ALLOWED = {
    "shared": set(),
    "inmuebles": {"shared"},
    "productos": {"shared"},
    "config": set(),
    "application": {"inmuebles", "productos", "shared"},
    "infrastructure": {"application", "shared"},
    "bootstrap": {"application", "config", "infrastructure", "inmuebles", "productos", "shared"},
    "interfaces": {"application", "bootstrap", "inmuebles", "productos", "shared"},
}

# third-party libraries each layer may not import
OUTER_LIBRARIES = {"requests", "flask", "dash", "dash_bootstrap_components", "plotly", "pandas"}
FORBIDDEN_LIBRARIES = {
    "shared": OUTER_LIBRARIES | {"bs4"},
    "inmuebles": OUTER_LIBRARIES,
    "productos": OUTER_LIBRARIES,
    "application": OUTER_LIBRARIES | {"bs4"},
    "infrastructure": {"flask", "dash", "dash_bootstrap_components", "plotly"},
    "bootstrap": {"flask", "dash", "dash_bootstrap_components", "plotly"},
}

# modules a layer may not import even though it may import their layer:
# the use cases ask for a reader port, not for the concrete parsers
FORBIDDEN_MODULES = {"application": ("mlscraper.inmuebles.parsers", "mlscraper.productos.parsers")}
# the only module of a layer another layer may import: an adapter
# implements a port and knows nothing else of the application
ONLY_MODULES = {"infrastructure": {"application": "mlscraper.application.ports"}}


def layer_of(path: Path) -> str:
    return path.relative_to(SRC).parts[0].removesuffix(".py")


def imports_of(path: Path) -> set[str]:
    names = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names.add(node.module)
            if node.module == "mlscraper":
                names.update(f"mlscraper.{alias.name}" for alias in node.names)
    return names


MODULES = sorted(p for p in SRC.rglob("*.py") if p.relative_to(SRC).parts[0] != "__init__.py")


def test_every_layer_has_rules():
    assert {layer_of(p) for p in MODULES} == set(ALLOWED)


@pytest.mark.parametrize("path", MODULES, ids=lambda p: str(p.relative_to(SRC)))
def test_layer_dependencies(path):
    layer = layer_of(path)
    for name in imports_of(path):
        parts = name.split(".")
        if parts[0] == "mlscraper" and len(parts) > 1:
            target = parts[1]
            assert target == layer or target in ALLOWED[layer], f"{layer} no puede importar {name}"
            assert not name.startswith(FORBIDDEN_MODULES.get(layer, ())), f"{layer} no puede importar {name}"
            if layer in ONLY_MODULES and target in ONLY_MODULES[layer]:
                assert name == ONLY_MODULES[layer][target], f"{layer} no puede importar {name}"
        else:
            assert parts[0] not in FORBIDDEN_LIBRARIES.get(layer, set()), f"{layer} no puede importar {name}"
