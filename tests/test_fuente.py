"""Pruebas de la fuente. Ninguna usa la red: `requests.get` se sustituye por una respuesta falsa."""
import json
import pathlib
from datetime import date

import pytest
import requests

import fuente

MUESTRA = pathlib.Path(__file__).parent / "datos" / "trm_2026_11.json"


class RespuestaFalsa:
    def __init__(self, cuerpo, estado=200):
        self.cuerpo, self.status_code = cuerpo, estado

    def json(self):
        return self.cuerpo

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code}")


@pytest.fixture
def filas():
    return json.loads(MUESTRA.read_text(encoding="utf-8"))


def test_pedir_trm_arma_la_consulta(monkeypatch, filas):
    vista = {}

    def get_falso(url, params, headers, timeout):
        vista.update(url=url, params=params, timeout=timeout)
        return RespuestaFalsa(filas)

    monkeypatch.setattr(fuente.requests, "get", get_falso)
    assert fuente.pedir_trm(date(2026, 11, 1), date(2026, 11, 30)) == filas
    assert vista["url"] == fuente.URL_TRM
    assert vista["params"]["$where"] == "vigenciahasta >= '2026-11-01' AND vigenciadesde <= '2026-11-30'"
    assert vista["timeout"] == 10.0


def test_pedir_trm_no_esconde_un_error(monkeypatch):
    monkeypatch.setattr(fuente.requests, "get", lambda *a, **k: RespuestaFalsa({"code": "dataset.missing"}, 404))
    with pytest.raises(requests.HTTPError):
        fuente.pedir_trm(date(2026, 11, 1), date(2026, 11, 30))


def test_a_registro_sobre_la_muestra(filas):
    registros = [fuente.a_registro(f) for f in filas]
    assert len(registros) == 17
    assert registros[0] == {"valor": 3182.99, "desde": date(2026, 10, 31), "hasta": date(2026, 11, 3)}
    assert all(isinstance(r["valor"], float) for r in registros)


@pytest.mark.parametrize("fila", [
    {"vigenciadesde": "2026-11-04T00:00:00.000", "vigenciahasta": "2026-11-04T00:00:00.000"},
    {"valor": "3.235,59", "vigenciadesde": "2026-11-04T00:00:00.000", "vigenciahasta": "2026-11-04T00:00:00.000"},
    {"valor": "0", "vigenciadesde": "2026-11-04T00:00:00.000", "vigenciahasta": "2026-11-04T00:00:00.000"},
    {"valor": "nan", "vigenciadesde": "2026-11-04T00:00:00.000", "vigenciahasta": "2026-11-04T00:00:00.000"},
    {"valor": True, "vigenciadesde": "2026-11-04T00:00:00.000", "vigenciahasta": "2026-11-04T00:00:00.000"},
    {"valor": "3235.59", "vigenciadesde": "2026-11-05T00:00:00.000", "vigenciahasta": "2026-11-04T00:00:00.000"},
    {"valor": "3235.59", "vigenciadesde": "04/11/2026", "vigenciahasta": "2026-11-04T00:00:00.000"},
])
def test_a_registro_rechaza(fila):
    with pytest.raises(ValueError):
        fuente.a_registro(fila)


def test_ida_y_vuelta_en_json(filas):
    registros = [fuente.a_registro(f) for f in filas]
    assert fuente.deserializar(fuente.serializar(registros)) == registros
