"""Lo que el capítulo 9 promete: las exposiciones sobreviven a un reinicio, cada VaR queda en el histórico y la
fuente no se vuelve a consultar por un rango pasado que ya se pidió."""
import pathlib
from datetime import date

from fastapi.testclient import TestClient

import app as modulo
from db.sesion import motor_para
from dependencias import get_fuente, get_settings, hoy
from fuentes import FuenteMuestra

NOVIEMBRE = pathlib.Path(__file__).parent / "datos" / "trm_2026_11.json"
EXPORTACION = {"nombre": "exportación de café", "monto_usd": 120000}
RANGO = {"desde": "2026-11-01", "hasta": "2026-11-20"}


class FuenteContada(FuenteMuestra):
    """La muestra de noviembre, contando cuántas veces se le pide algo."""

    def __init__(self, ruta):
        super().__init__(ruta)
        self.pedidos = 0

    def pedir(self, desde, hasta):
        self.pedidos += 1
        return super().pedir(desde, hasta)


def test_las_exposiciones_sobreviven_a_un_reinicio(base_migrada):
    """Dos arranques completos (con lifespan) sobre la misma base en archivo, como dos procesos seguidos.
    base_migrada ya puso DATABASE_URL; el lifespan lee get_settings() directamente, así que se vacía su caché."""
    def arrancar() -> TestClient:
        get_settings.cache_clear()
        motor_para.cache_clear()  # otro motor, otras conexiones: como un proceso nuevo
        return TestClient(modulo.app)

    try:
        with arrancar() as antes:
            assert antes.post("/exposiciones", json=EXPORTACION).status_code == 201
        with arrancar() as despues:
            assert [e["nombre"] for e in despues.get("/exposiciones").json()] == ["exportación de café"]
    finally:
        get_settings.cache_clear()
        motor_para.cache_clear()


def test_cada_var_queda_en_el_historial(cliente):
    cliente.post("/exposiciones", json=EXPORTACION)
    for nivel in (0.9, 0.8):
        assert cliente.get("/exposiciones/1/var", params=RANGO | {"nivel": nivel}).status_code == 200
    historial = cliente.get("/exposiciones/1/var/historial").json()
    assert [c["nivel"] for c in historial] == [0.9, 0.8]
    assert historial[0]["var_cop"] > historial[1]["var_cop"]


def test_borrar_la_exposicion_borra_su_historial(cliente):
    cliente.post("/exposiciones", json=EXPORTACION)
    cliente.get("/exposiciones/1/var", params=RANGO | {"nivel": 0.9})
    assert cliente.delete("/exposiciones/1").status_code == 204
    assert cliente.get("/exposiciones/1/var/historial").status_code == 404


def test_un_rango_pasado_no_se_vuelve_a_pedir(cliente, sustituir):
    fuente = FuenteContada(NOVIEMBRE)
    sustituir(get_fuente, fuente)
    primera = cliente.get("/trm", params=RANGO).json()
    segunda = cliente.get("/trm", params=RANGO).json()
    assert fuente.pedidos == 1
    assert segunda == primera


def test_un_rango_que_llega_a_hoy_si_se_vuelve_a_pedir(cliente, sustituir):
    fuente = FuenteContada(NOVIEMBRE)
    sustituir(get_fuente, fuente)
    sustituir(hoy, date(2026, 11, 20))
    cliente.get("/trm", params=RANGO)
    cliente.get("/trm", params=RANGO)
    assert fuente.pedidos == 2  # la TRM de hoy todavía puede cambiar: no se guarda
