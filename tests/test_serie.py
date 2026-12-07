import dataclasses
import math
import pathlib
from datetime import date

import pytest

from fuentes import FuenteMuestra, construir_serie
from serie import ObservacionTRM, SerieTRM

MUESTRA = pathlib.Path(__file__).parent / "datos" / "trm_2026_11.json"


@pytest.fixture
def noviembre():
    return construir_serie(FuenteMuestra(MUESTRA), date(2026, 11, 1), date(2026, 11, 30))


def test_observacion_es_inmutable_y_comparable():
    a = ObservacionTRM(3182.99, date(2026, 10, 31), date(2026, 11, 3))
    assert a == ObservacionTRM(3182.99, date(2026, 10, 31), date(2026, 11, 3))
    with pytest.raises(dataclasses.FrozenInstanceError):
        a.valor = 0.0  # type: ignore[misc]


def test_metodos_especiales(noviembre):
    assert len(noviembre) == 17
    assert repr(noviembre) == "<SerieTRM: 17 observaciones, 2026-10-31 a 2026-11-30>"
    assert [o.valor for o in noviembre][:2] == [3182.99, 3235.59]
    assert noviembre[0].desde == date(2026, 10, 31)
    assert len(noviembre[date(2026, 11, 20):date(2026, 11, 30)]) == 6


def test_rendimientos(noviembre):
    r = noviembre.rendimientos()
    assert len(r) == 16
    assert r[0] == pytest.approx(3235.59 / 3182.99 - 1)
    assert sum(noviembre.rendimientos(logaritmicos=True)) == pytest.approx(math.log(3498.46 / 3182.99))


def test_volatilidad(noviembre):
    v = noviembre.volatilidad(5)
    assert len(v) == 12
    assert all(x > 0 for x in v)
    with pytest.raises(ValueError):
        noviembre.volatilidad(1)


def test_serie_vacia():
    assert repr(SerieTRM([])) == "<SerieTRM vacía>"
    assert len(SerieTRM([])) == 0
