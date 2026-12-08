"""Pruebas del modelo. Cada dato malo se provoca a propósito: son los 422 que FastAPI devuelve desde el capítulo 5."""
import json
import pathlib
from datetime import date

import pytest
from pydantic import ValidationError

from modelos import ObservacionTRM

MUESTRA = pathlib.Path(__file__).parent / "datos" / "trm_2026_11.json"
BUENA = {"valor": "3235.59", "unidad": "COP",
         "vigenciadesde": "2026-11-04T00:00:00.000", "vigenciahasta": "2026-11-04T00:00:00.000"}


@pytest.fixture
def filas():
    return json.loads(MUESTRA.read_text(encoding="utf-8"))


def test_la_fila_cruda_entra_directo(filas):
    obs = [ObservacionTRM.model_validate(f) for f in filas]
    assert len(obs) == 17
    assert obs[0] == ObservacionTRM(valor=3182.99, desde=date(2026, 10, 31), hasta=date(2026, 11, 3))
    assert all(isinstance(o.valor, float) for o in obs)


def test_inmutable_y_hashable():
    a = ObservacionTRM.model_validate(BUENA)
    with pytest.raises(ValidationError) as info:
        a.valor = 0.0  # type: ignore[misc]
    assert info.value.errors()[0]["type"] == "frozen_instance"
    assert len({a, ObservacionTRM.model_validate(BUENA)}) == 1


def test_formato_colombiano():
    assert ObservacionTRM.model_validate({**BUENA, "valor": "3.235,59"}).valor == 3235.59


@pytest.mark.parametrize("cambio, tipo", [
    ({"valor": "tres mil"}, "float_parsing"),
    ({"valor": "0"}, "greater_than"),
    ({"valor": "nan"}, "finite_number"),
    ({"valor": True}, "value_error"),
    ({"vigenciadesde": "04/11/2026"}, "date_from_datetime_parsing"),
    ({"vigenciadesde": "2026-11-05T00:00:00.000"}, "value_error"),
])
def test_rechaza(cambio, tipo):
    with pytest.raises(ValidationError) as info:
        ObservacionTRM.model_validate({**BUENA, **cambio})
    assert [e["type"] for e in info.value.errors()] == [tipo]


def test_falta_un_campo():
    fila = {k: v for k, v in BUENA.items() if k != "valor"}
    with pytest.raises(ValidationError) as info:
        ObservacionTRM.model_validate(fila)
    assert info.value.errors()[0]["type"] == "missing"


def test_reune_todos_los_errores():
    with pytest.raises(ValidationError) as info:
        ObservacionTRM.model_validate({"valor": "tres mil", "vigenciadesde": "ayer"})
    assert info.value.error_count() == 3


def test_el_modo_estricto_rechaza_la_api():
    with pytest.raises(ValidationError) as info:
        ObservacionTRM.model_validate(BUENA, strict=True)
    assert {e["type"] for e in info.value.errors()} == {"float_type", "date_type"}


def test_ida_y_vuelta_en_json(filas):
    obs = [ObservacionTRM.model_validate(f) for f in filas]
    assert [ObservacionTRM.model_validate_json(o.model_dump_json()) for o in obs] == obs
    assert obs[0].model_dump(mode="json") == {"valor": 3182.99, "desde": "2026-10-31", "hasta": "2026-11-03"}


def test_json_roto():
    with pytest.raises(ValidationError) as info:
        ObservacionTRM.model_validate_json('{"valor": 3182.99,')
    assert info.value.errors()[0]["type"] == "json_invalid"


def test_esquema():
    esquema = ObservacionTRM.model_json_schema()
    assert esquema["required"] == ["valor", "desde", "hasta"]
    assert esquema["properties"]["valor"]["exclusiveMinimum"] == 0
