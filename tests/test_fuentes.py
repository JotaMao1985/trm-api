import pathlib
from datetime import date

import pytest

import fuentes
from fuentes import FuenteDatosGov, FuenteMuestra, FuenteTRM, construir_serie

MUESTRA = pathlib.Path(__file__).parent / "datos" / "trm_2026_11.json"


def test_la_base_no_se_instancia():
    with pytest.raises(TypeError):
        FuenteTRM()  # type: ignore[abstract]


def test_datos_gov_delega_en_la_funcion_del_capitulo_2(monkeypatch):
    vistos = {}

    def pedir_falso(desde, hasta, timeout, url, token, sesion):
        vistos.update(desde=desde, hasta=hasta, timeout=timeout, url=url, token=token, sesion=sesion)
        return []

    monkeypatch.setattr(fuentes.fuente, "pedir_trm", pedir_falso)
    assert FuenteDatosGov(url="https://ejemplo.test/trm.json", token="abc", timeout=5).pedir(
        date(2026, 11, 1), date(2026, 11, 30)) == []
    assert vistos == {"desde": date(2026, 11, 1), "hasta": date(2026, 11, 30), "timeout": 5,
                      "url": "https://ejemplo.test/trm.json", "token": "abc", "sesion": None}


def test_muestra_filtra_por_vigencia():
    assert len(FuenteMuestra(MUESTRA).pedir(date(2026, 11, 1), date(2026, 11, 3))) == 1


def test_cualquier_objeto_con_pedir_sirve():
    class FuenteFija:  # no hereda de FuenteTRM
        def pedir(self, desde, hasta):
            return [{"valor": "3000", "vigenciadesde": "2026-11-02T00:00:00.000",
                     "vigenciahasta": "2026-11-02T00:00:00.000"}]

    serie = construir_serie(FuenteFija(), date(2026, 11, 1), date(2026, 11, 30))
    assert len(serie) == 1
    assert repr(serie) == "<SerieTRM: 1 observación, 2026-11-02 a 2026-11-02>"
