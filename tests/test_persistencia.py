"""Lo que el capítulo 9 promete: las exposiciones sobreviven a un reinicio, cada VaR queda en el histórico y la
fuente no se vuelve a consultar por un rango pasado que ya se pidió."""
from datetime import date

import pytest
from fastapi.testclient import TestClient

import app as modulo
from db.sesion import motor_para
from dependencias import get_settings, hoy

EXPORTACION = {"nombre": "exportación de café", "monto_usd": 120000}
RANGO = {"desde": "2026-11-01", "hasta": "2026-11-20"}


@pytest.mark.migraciones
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


def test_un_rango_pasado_no_se_vuelve_a_pedir(cliente, fuente_contada):
    primera = cliente.get("/trm", params=RANGO).json()
    segunda = cliente.get("/trm", params=RANGO).json()
    assert fuente_contada.pedidos == [(date(2026, 11, 1), date(2026, 11, 20))]
    assert segunda == primera


def test_un_rango_que_llega_a_hoy_si_se_vuelve_a_pedir(cliente, fuente_contada, sustituir):
    sustituir(hoy, date(2026, 11, 20))
    cliente.get("/trm", params=RANGO)
    cliente.get("/trm", params=RANGO)
    assert len(fuente_contada.pedidos) == 2  # la TRM de hoy todavía puede cambiar: no se guarda


def test_lo_que_llego_a_hoy_se_vuelve_a_pedir_al_dia_siguiente(cliente, fuente_contada, sustituir):
    """Capítulo 10: mata al mutante que guarda también los rangos que llegan a hoy."""
    sustituir(hoy, date(2026, 11, 20))
    cliente.get("/trm", params=RANGO)
    sustituir(hoy, date(2026, 11, 21))  # al otro día la TRM del 20 ya es definitiva, pero no se guardó
    cliente.get("/trm", params=RANGO)
    assert len(fuente_contada.pedidos) == 2


def test_un_rango_que_solo_se_solapa_no_sale_de_la_cache(cliente, fuente_contada):
    """Capítulo 10: mata al mutante que da por cubierto un rango que solo se solapa con uno guardado."""
    cliente.get("/trm", params={"desde": "2026-11-01", "hasta": "2026-11-10"})
    r = cliente.get("/trm", params={"desde": "2026-11-05", "hasta": "2026-11-20"})
    assert len(fuente_contada.pedidos) == 2
    assert r.json()[-1]["hasta"] >= "2026-11-20"
