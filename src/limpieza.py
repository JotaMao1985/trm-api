"""Limpieza de los registros de la TRM."""
import math

from validacion import validar_entrada


def registros_validos(registros: list[dict]) -> list[dict]:
    """Deja solo los registros con fecha de texto y valor numérico positivo."""
    return [
        r for r in registros
        if isinstance(r.get("fecha"), str)
        and isinstance(r.get("valor"), (int, float))
        and not isinstance(r.get("valor"), bool)
        and not math.isnan(r["valor"])
        and r["valor"] > 0
    ]


@validar_entrada(n_minimo=2)
def rendimientos(precios: list[float]) -> list[float]:
    """Rendimientos simples entre precios consecutivos."""
    return [p1 / p0 - 1 for p0, p1 in zip(precios, precios[1:])]
