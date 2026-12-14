"""Propiedades de SerieTRM con Hypothesis (capítulo 10).

Una prueba con ejemplos dice «con estos datos sale esto». Una propiedad dice «con cualquier serie, esto se cumple»,
y Hypothesis busca la serie que la rompa. Son funciones puras: no piden fixtures ni base.
"""
import math
from datetime import date, timedelta

from hypothesis import given, strategies as st

from modelos import ObservacionTRM
from serie import SerieTRM

INICIO = date(2026, 1, 1)
# entre 2 y 60 valores de TRM, con dos decimales, como los publica la Superintendencia
valores = st.lists(st.decimals(min_value="1000", max_value="9999.99", places=2), min_size=2, max_size=60)


def serie_de(vals) -> SerieTRM:
    """Una observación por día, sin huecos, desde el 1 de enero."""
    return SerieTRM([ObservacionTRM(valor=float(v), desde=INICIO + timedelta(i), hasta=INICIO + timedelta(i))
                     for i, v in enumerate(vals)])


@given(valores)
def test_hay_un_rendimiento_menos_que_observaciones(vals):
    assert len(serie_de(vals).rendimientos()) == len(vals) - 1


@given(valores)
def test_los_rendimientos_encadenados_dan_el_cambio_total(vals):
    s = serie_de(vals)
    assert math.isclose(math.prod(1 + r for r in s.rendimientos()), float(vals[-1]) / float(vals[0]), rel_tol=1e-9)


@given(valores, st.integers(0, 59), st.integers(0, 59))
def test_un_corte_no_inventa_observaciones(vals, a, b):
    s = serie_de(vals)
    corte = s[INICIO + timedelta(min(a, b)):INICIO + timedelta(max(a, b))]
    assert {o.desde for o in corte} <= {o.desde for o in s}
