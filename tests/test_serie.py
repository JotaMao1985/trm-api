import math
import pathlib
import statistics
from datetime import date

import pytest

from fuentes import FuenteMuestra, construir_serie
from modelos import ObservacionTRM
from serie import SerieTRM

MUESTRA = pathlib.Path(__file__).parent / "datos" / "trm_2026_11.json"


@pytest.fixture
def noviembre():
    return construir_serie(FuenteMuestra(MUESTRA), date(2026, 11, 1), date(2026, 11, 30))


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


def test_la_volatilidad_es_la_desviacion_muestral():
    """Capítulo 10: tres valores, dos rendimientos y la desviación con n - 1, calculada aparte.
    test_volatilidad solo mira la longitud y el signo: con la poblacional (n) también pasa."""
    filas = [{"valor": v, "vigenciadesde": f"2026-11-0{d}T00:00:00.000", "vigenciahasta": f"2026-11-0{d}T00:00:00.000"}
             for d, v in ((2, "4000"), (3, "4040"), (4, "3999.6"))]
    serie = SerieTRM([ObservacionTRM.model_validate(f) for f in filas])
    r = serie.rendimientos(logaritmicos=True)
    assert serie.volatilidad(2) == [pytest.approx(statistics.stdev(r))]
    assert serie.volatilidad(2) != [pytest.approx(statistics.pstdev(r))]


def test_serie_vacia():
    assert repr(SerieTRM([])) == "<SerieTRM vacía>"
    assert len(SerieTRM([])) == 0
