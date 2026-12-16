import pytest
from httpx2 import ASGITransport, AsyncClient

import app as modulo


def test_health(cliente):
    r = cliente.get("/health")
    assert r.status_code == 200 and r.json() == {"status": "ok"}


@pytest.mark.anyio
async def test_health_asincrono():
    """La guía de FastAPI («Async Tests»), con httpx2. Hace falta solo si la prueba misma tiene que esperar algo;
    para probar una ruta async def basta TestClient, como en test_health."""
    async with AsyncClient(transport=ASGITransport(app=modulo.app), base_url="http://prueba") as ac:
        r = await ac.get("/health")
    assert r.status_code == 200 and r.json() == {"status": "ok"}


def test_la_portada_reconoce_la_fuente_y_la_licencia(cliente):
    cuerpo = cliente.get("/").json()
    assert cuerpo["licencia"] == "CC BY-SA 4.0"
    assert "32sa-8pi3" in cuerpo["fuente"]
