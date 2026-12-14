"""La guarda sin_red de conftest.py funciona (capítulo 10): la fuente real no llega a salir de la máquina."""
from datetime import date

import pytest

from fuentes import FuenteDatosGov


def test_la_fuente_real_no_sale_de_la_maquina():
    with pytest.raises(RuntimeError, match="salir a la red"):
        FuenteDatosGov().pedir(date(2026, 11, 1), date(2026, 11, 30))
