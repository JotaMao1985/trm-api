"""El router de la TRM, sin red: la fuente es la muestra de noviembre de 2026 (ver conftest.py)."""
from datetime import date

import pytest
import requests

import servicio
from fuentes import FuenteTRM


def test_trm_devuelve_observaciones(cliente):
    r = cliente.get("/trm", params={"desde": "2026-11-10", "hasta": "2026-11-14"})
    assert r.status_code == 200
    assert r.json()[0] == {"valor": 3269.88, "desde": "2026-11-10", "hasta": "2026-11-10"}


def test_trm_ultima(cliente):
    r = cliente.get("/trm/ultima")
    assert r.status_code == 200 and r.json() == {"valor": 3498.46, "desde": "2026-11-28", "hasta": "2026-11-30"}


def test_trm_ultima_sin_datos(cliente, monkeypatch):
    monkeypatch.setattr(servicio, "hoy", lambda: date(2027, 1, 31))
    assert cliente.get("/trm/ultima").status_code == 404


@pytest.mark.parametrize("params, tipo", [
    ({"desde": "14/11/2026", "hasta": "2026-11-20"}, "date_from_datetime_parsing"),
    ({"desde": "2026-11-14"}, "missing"),
    ({"desde": "2026-11-14", "hasta": "2026-11-10"}, "value_error"),
])
def test_parametros_malos_dan_422(cliente, params, tipo):
    r = cliente.get("/trm", params=params)
    assert r.status_code == 422
    assert tipo in [e["regla"] for e in r.json()["rechazos"]]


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
    monkeypatch.setattr(servicio, "fuente", origen)
    assert cliente.get("/trm", params={"desde": "2026-11-03", "hasta": "2026-11-03"}).status_code == 502
