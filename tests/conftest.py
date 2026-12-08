"""El cliente de pruebas, sin red (capítulo 6).

La fuente y el día de hoy se cambian en `servicio`, que es donde los routers los leen. Las exposiciones
empiezan vacías en cada prueba.
"""
import itertools
import pathlib
from datetime import date

import pytest
from fastapi.testclient import TestClient

import app as modulo
import servicio
from fuentes import FuenteMuestra
from routers import exposiciones

DATOS = pathlib.Path(__file__).parent / "datos"
NOVIEMBRE = DATOS / "trm_2026_11.json"
ENERO_A_NOVIEMBRE = DATOS / "trm_2026.json"


@pytest.fixture
def cliente(monkeypatch):
    monkeypatch.setattr(servicio, "fuente", FuenteMuestra(NOVIEMBRE))
    monkeypatch.setattr(servicio, "hoy", lambda: date(2026, 11, 30))
    monkeypatch.setattr(exposiciones, "_exposiciones", {})
    monkeypatch.setattr(exposiciones, "_ids", itertools.count(1))
    return TestClient(modulo.app)
