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
