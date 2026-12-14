"""La precarga con Core (capítulo 9): la historia entera de una vez, y la caché la sirve sin pedirle nada a la fuente."""
import json
import pathlib

import pytest
from sqlalchemy import func, select

from db.precarga import OBSERVACIONES, precargar
from dependencias import get_fuente


HISTORIA = json.loads((pathlib.Path(__file__).parent / "datos" / "trm_historia.json").read_text(encoding="utf-8"))


class FuenteQueNoDebeUsarse:
    def pedir(self, desde, hasta):
        raise AssertionError("la caché debió responder sin pedirle a la fuente")


@pytest.mark.migraciones
def test_precarga_la_historia_entera(base_migrada):
    with base_migrada.begin() as conexion:
        assert precargar(conexion, HISTORIA) == 8401
        assert conexion.scalar(select(func.count()).select_from(OBSERVACIONES)) == 8401


@pytest.mark.migraciones
def test_no_precarga_sobre_una_cache_con_datos(base_migrada):
    with base_migrada.begin() as conexion:
        precargar(conexion, HISTORIA[:10])
    with pytest.raises(ValueError, match="base vacía"), base_migrada.begin() as conexion:
        precargar(conexion, HISTORIA)


def test_un_rango_precargado_no_toca_la_fuente(cliente, sustituir, motor_de_prueba):
    with motor_de_prueba.begin() as conexion:
        precargar(conexion, HISTORIA)
    sustituir(get_fuente, FuenteQueNoDebeUsarse())
    respuesta = cliente.get("/trm", params={"desde": "2020-03-09", "hasta": "2020-03-11"})
    assert respuesta.status_code == 200
    # La TRM del sábado 7 rige hasta el lunes 9: también entra, como cuando responde datos.gov.co.
    assert [(o["desde"], o["hasta"]) for o in respuesta.json()] == [
        ("2020-03-07", "2020-03-09"), ("2020-03-10", "2020-03-10"), ("2020-03-11", "2020-03-11")]
