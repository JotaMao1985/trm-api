"""El cliente de pruebas, sin red (capítulos 6 y 8).

Desde el capítulo 8 la configuración, la fuente y el día de hoy son dependencias: las pruebas las cambian con
app.dependency_overrides, sin tocar ningún módulo. Las exposiciones empiezan vacías en cada prueba.
"""
import itertools
import pathlib
from datetime import date

import pytest
from fastapi.testclient import TestClient

import app as modulo
from config import Settings
from dependencias import get_fuente, get_settings, hoy
from fuentes import FuenteMuestra
from routers import exposiciones

DATOS = pathlib.Path(__file__).parent / "datos"
NOVIEMBRE = DATOS / "trm_2026_11.json"
ENERO_A_NOVIEMBRE = DATOS / "trm_2026.json"


@pytest.fixture
def sustituir():
    """Cambia una dependencia por otra en esta prueba; al terminar, todo vuelve a como estaba."""
    def poner(dependencia, valor):
        modulo.app.dependency_overrides[dependencia] = lambda: valor
    yield poner
    modulo.app.dependency_overrides.clear()


@pytest.fixture
def cliente(monkeypatch, sustituir):
    sustituir(get_settings, Settings(_env_file=None))  # las pruebas no leen el .env de quien las corre
    sustituir(get_fuente, FuenteMuestra(NOVIEMBRE))
    sustituir(hoy, date(2026, 11, 30))
    monkeypatch.setattr(exposiciones, "_exposiciones", {})
    monkeypatch.setattr(exposiciones, "_ids", itertools.count(1))
    return TestClient(modulo.app)
