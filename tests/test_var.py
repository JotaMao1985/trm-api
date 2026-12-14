"""El VaR histórico, con las dos muestras congeladas."""
import pytest

from dependencias import get_fuente
from conftest import ENERO_A_NOVIEMBRE
from fuentes import FuenteMuestra

EXPORTACION = {"nombre": "exportación de café", "monto_usd": 120000}
NOVIEMBRE = {"desde": "2026-11-01", "hasta": "2026-11-30"}
ANIO = {"desde": "2026-01-01", "hasta": "2026-11-30"}


def test_noviembre_no_alcanza_para_el_95(cliente):
    """Capítulo 7: con 16 rendimientos ninguno queda en la cola del 5 %; hacen falta 20."""
    cliente.post("/exposiciones", json=EXPORTACION)
    r = cliente.get("/exposiciones/1/var", params=NOVIEMBRE)
    assert r.status_code == 422
    [rechazo] = r.json()["rechazos"]
    assert rechazo["campo"] == "metodo" and rechazo["regla"] == "pocas_observaciones"
    assert rechazo["contexto"] == {"n": 16, "nivel": "95%", "cola": "5%", "minimo": 20}


def test_noviembre_al_90(cliente):
    cliente.post("/exposiciones", json=EXPORTACION)
    r = cliente.get("/exposiciones/1/var", params={**NOVIEMBRE, "nivel": 0.9})
    assert r.status_code == 200
    assert r.json()["metodo"] == {"nombre": "historico", "nivel": 0.9, "n_rendimientos": 16}
    assert r.json()["var_cop"] == pytest.approx(1386704.03, abs=0.005)  # al centavo, como lo redondea la ruta


def test_var_con_enero_a_noviembre(cliente, sustituir):
    sustituir(get_fuente, FuenteMuestra(ENERO_A_NOVIEMBRE))
    cliente.post("/exposiciones", json=EXPORTACION)
    r = cliente.get("/exposiciones/1/var", params=ANIO)
    assert r.status_code == 200
    cuerpo = r.json()
    assert cuerpo["exposicion"] == {"nombre": "exportación de café", "monto_usd": 120000.0, "id": 1}
    assert cuerpo["muestra"] == {"desde": "2025-12-31", "hasta": "2026-11-30", "n_observaciones": 214,
                                 "dias_por_rendimiento": {"1": 163, "2": 2, "3": 28, "4": 19, "5": 1}, "huecos": []}
    assert cuerpo["metodo"]["n_rendimientos"] == 213
    assert cuerpo["trm_cierre"] == {"valor": 3498.46, "desde": "2026-11-28", "hasta": "2026-11-30"}
    assert cuerpo["var_cop"] == pytest.approx(5787846.92, abs=0.005)


def test_var_crece_con_el_nivel(cliente, sustituir):
    sustituir(get_fuente, FuenteMuestra(ENERO_A_NOVIEMBRE))
    cliente.post("/exposiciones", json=EXPORTACION)
    v95 = cliente.get("/exposiciones/1/var", params={**ANIO, "nivel": 0.95}).json()["var_cop"]
    v99 = cliente.get("/exposiciones/1/var", params={**ANIO, "nivel": 0.99}).json()["var_cop"]
    assert v99 > v95


@pytest.mark.parametrize("nivel", [0.5, 1, 1.2, "alto"])
def test_nivel_fuera_de_rango_da_422(cliente, nivel):
    cliente.post("/exposiciones", json=EXPORTACION)
    assert cliente.get("/exposiciones/1/var", params={**NOVIEMBRE, "nivel": nivel}).status_code == 422


def test_var_de_lo_que_no_existe_da_404(cliente):
    assert cliente.get("/exposiciones/9/var", params=NOVIEMBRE).status_code == 404


def test_var_con_una_observacion_da_422(cliente):
    cliente.post("/exposiciones", json=EXPORTACION)
    r = cliente.get("/exposiciones/1/var", params={"desde": "2026-11-12", "hasta": "2026-11-12"})
    assert r.status_code == 422
