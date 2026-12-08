"""El VaR histórico, con las dos muestras congeladas."""
import pytest

import servicio
from conftest import ENERO_A_NOVIEMBRE
from fuentes import FuenteMuestra

IMPORTACION = {"nombre": "importación de equipos", "monto_usd": 120000}
NOVIEMBRE = {"desde": "2026-11-01", "hasta": "2026-11-30"}
ANIO = {"desde": "2026-01-01", "hasta": "2026-11-30"}


def test_var_con_noviembre(cliente):
    cliente.post("/exposiciones", json=IMPORTACION)
    r = cliente.get("/exposiciones/1/var", params=NOVIEMBRE)
    assert r.status_code == 200
    assert r.json() == {"exposicion_id": 1, "nivel": 0.95, "n_rendimientos": 16, "trm": 3498.46,
                        "var_cop": pytest.approx(5229287.13)}


def test_var_con_enero_a_noviembre(cliente, monkeypatch):
    monkeypatch.setattr(servicio, "fuente", FuenteMuestra(ENERO_A_NOVIEMBRE))
    cliente.post("/exposiciones", json=IMPORTACION)
    r = cliente.get("/exposiciones/1/var", params=ANIO)
    assert r.status_code == 200
    assert r.json()["n_rendimientos"] == 213
    assert r.json()["var_cop"] == pytest.approx(5787846.92)


def test_var_crece_con_el_nivel(cliente):
    cliente.post("/exposiciones", json=IMPORTACION)
    v95 = cliente.get("/exposiciones/1/var", params={**NOVIEMBRE, "nivel": 0.95}).json()["var_cop"]
    v99 = cliente.get("/exposiciones/1/var", params={**NOVIEMBRE, "nivel": 0.99}).json()["var_cop"]
    assert v99 > v95


@pytest.mark.parametrize("nivel", [0.5, 1, 1.2, "alto"])
def test_nivel_fuera_de_rango_da_422(cliente, nivel):
    cliente.post("/exposiciones", json=IMPORTACION)
    assert cliente.get("/exposiciones/1/var", params={**NOVIEMBRE, "nivel": nivel}).status_code == 422


def test_var_de_lo_que_no_existe_da_404(cliente):
    assert cliente.get("/exposiciones/9/var", params=NOVIEMBRE).status_code == 404


def test_var_con_una_observacion_da_422(cliente):
    cliente.post("/exposiciones", json=IMPORTACION)
    r = cliente.get("/exposiciones/1/var", params={"desde": "2026-11-12", "hasta": "2026-11-12"})
    assert r.status_code == 422
