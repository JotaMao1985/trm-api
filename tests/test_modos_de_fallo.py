"""Cada respuesta que una ruta declara en la OpenAPI, provocada al menos una vez (capítulo 10).

Las demás pruebas ya cubrían el camino feliz y casi todos los fallos; estas son las que faltaban:
el 502 de las rutas que piden a la fuente, el 422 de un id que no es un entero y el 404 de PUT.
"""
import pytest

EXPOSICION = {"nombre": "exportación de café", "monto_usd": 120000}
NOVIEMBRE = {"desde": "2026-11-01", "hasta": "2026-11-30"}


@pytest.mark.parametrize(("ruta", "params"), [
    ("/trm/ultima", {}),
    ("/trm/rendimientos", NOVIEMBRE),
    ("/trm/revision", NOVIEMBRE),
    ("/exposiciones/1/var", NOVIEMBRE | {"nivel": 0.9}),
], ids=["ultima", "rendimientos", "revision", "var"])
def test_si_la_fuente_no_responde_es_502(cliente, fuente_caida, ruta, params):
    cliente.post("/exposiciones", json=EXPOSICION)
    assert cliente.get(ruta, params=params).status_code == 502


def test_revision_sin_hasta_da_422(cliente):
    assert cliente.get("/trm/revision", params={"desde": "2026-11-01"}).status_code == 422


@pytest.mark.parametrize(("metodo", "ruta"), [
    ("GET", "/exposiciones/uno"),
    ("PUT", "/exposiciones/uno"),
    ("DELETE", "/exposiciones/uno"),
    ("GET", "/exposiciones/uno/var/historial"),
], ids=["get", "put", "delete", "historial"])
def test_un_id_que_no_es_entero_da_422(cliente, metodo, ruta):
    assert cliente.request(metodo, ruta, json=EXPOSICION).status_code == 422


def test_cambiar_lo_que_no_existe_da_404(cliente):
    assert cliente.put("/exposiciones/99", json=EXPOSICION).status_code == 404
