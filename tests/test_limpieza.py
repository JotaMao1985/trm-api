import pytest

from limpieza import registros_validos, rendimientos


def test_registros_validos_descarta_los_malos():
    registros = [
        {"fecha": "2026-11-03", "valor": 3297.07},
        {"fecha": "2026-11-04", "valor": -1},
        {"fecha": "2026-11-05", "valor": 3310.5},
        {"valor": 3300.0},
        {"fecha": "2026-11-06", "valor": True},
    ]
    assert [r["fecha"] for r in registros_validos(registros)] == ["2026-11-03", "2026-11-05"]


def test_rendimientos():
    assert rendimientos([100.0, 105.0, 102.9]) == pytest.approx([0.05, -0.02])


@pytest.mark.parametrize("malos", [[5.0], [1.0, float("nan")], [1.0, "2"]])
def test_rendimientos_rechaza_entrada_mala(malos):
    with pytest.raises(ValueError):
        rendimientos(malos)
