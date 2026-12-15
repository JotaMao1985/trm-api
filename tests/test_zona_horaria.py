"""El día de la TRM es el de Colombia, corra donde corra el servicio (capítulo 11)."""
from datetime import UTC, date, datetime

import pytest

import dependencias


@pytest.mark.parametrize("instante, en_colombia", [
    (datetime(2026, 12, 14, 23, 59, tzinfo=UTC), date(2026, 12, 14)),  # 6:59 p. m. en Colombia: el mismo día en los dos
    (datetime(2026, 12, 15, 4, 43, tzinfo=UTC), date(2026, 12, 14)),  # 11:43 p. m.: en UTC ya es mañana
    (datetime(2026, 12, 15, 5, 0, tzinfo=UTC), date(2026, 12, 15)),  # medianoche en Colombia
])
def test_hoy_es_el_dia_de_colombia(monkeypatch, instante, en_colombia):
    class RelojFijo(datetime):
        """datetime con la hora detenida. Sin zona, da la de un servidor en UTC, como el contenedor."""

        @classmethod
        def now(cls, tz=None):
            return instante.astimezone(tz or UTC)

    monkeypatch.setattr(dependencias, "datetime", RelojFijo)
    assert dependencias.hoy() == en_colombia
