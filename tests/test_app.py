"""El servicio, sin red: la fuente se cambia por la muestra de noviembre de 2026."""
import pathlib
from datetime import date

import pytest
import requests
from fastapi.testclient import TestClient

import app as modulo
from fuentes import FuenteMuestra, FuenteTRM

MUESTRA = pathlib.Path(__file__).parent / "datos" / "trm_2026_11.json"


@pytest.fixture
def cliente(monkeypatch):
    monkeypatch.setattr(modulo, "fuente", FuenteMuestra(MUESTRA))
    monkeypatch.setattr(modulo, "hoy", lambda: date(2026, 11, 30))
    return TestClient(modulo.app)


def test_health(cliente):
    r = cliente.get("/health")
    assert r.status_code == 200 and r.json() == {"status": "ok"}


def test_trm_devuelve_observaciones(cliente):
    r = cliente.get("/trm", params={"desde": "2026-11-10", "hasta": "2026-11-14"})
    assert r.status_code == 200
    assert r.json()[0] == {"valor": 3269.88, "desde": "2026-11-10", "hasta": "2026-11-10"}


def test_trm_ultima(cliente):
    r = cliente.get("/trm/ultima")
    assert r.status_code == 200 and r.json() == {"valor": 3498.46, "desde": "2026-11-28", "hasta": "2026-11-30"}


def test_trm_ultima_sin_datos(cliente, monkeypatch):
    monkeypatch.setattr(modulo, "hoy", lambda: date(2027, 1, 31))
    assert cliente.get("/trm/ultima").status_code == 404


@pytest.mark.parametrize("params, tipo", [
    ({"desde": "14/11/2026", "hasta": "2026-11-20"}, "date_from_datetime_parsing"),
    ({"desde": "2026-11-14"}, "missing"),
    ({"desde": "2026-11-14", "hasta": "2026-11-10"}, "value_error"),
])
def test_parametros_malos_dan_422(cliente, params, tipo):
    r = cliente.get("/trm", params=params)
    assert r.status_code == 422
    assert tipo in [e["type"] for e in r.json()["detail"]]


def test_rendimientos(cliente):
    r = cliente.get("/trm/rendimientos", params={"desde": "2026-11-03", "hasta": "2026-11-12", "log": "true"})
    assert r.status_code == 200 and len(r.json()) == 6


def test_rendimientos_con_una_observacion_dan_422(cliente):
    r = cliente.get("/trm/rendimientos", params={"desde": "2026-11-12", "hasta": "2026-11-12"})
    assert r.status_code == 422


class FuenteCaida(FuenteTRM):
    def pedir(self, desde, hasta):
        raise requests.ConnectionError("sin red")


class FuenteRota(FuenteTRM):
    def pedir(self, desde, hasta):
        return [{"valor": "tres mil", "vigenciadesde": "2026-11-03", "vigenciahasta": "2026-11-03"}]


@pytest.mark.parametrize("origen", [FuenteCaida(), FuenteRota()])
def test_si_falla_la_fuente_es_502(cliente, monkeypatch, origen):
    monkeypatch.setattr(modulo, "fuente", origen)
    assert cliente.get("/trm", params={"desde": "2026-11-03", "hasta": "2026-11-03"}).status_code == 502


def test_el_contrato_publica_el_modelo(cliente):
    esquema = cliente.get("/openapi.json").json()
    assert "ObservacionTRM" in esquema["components"]["schemas"]
    assert [p["name"] for p in esquema["paths"]["/trm"]["get"]["parameters"]] == ["desde", "hasta"]
