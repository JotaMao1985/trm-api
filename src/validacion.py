"""Decoradores que validan la entrada de las funciones de análisis."""
import functools
import math


def validar_entrada(n_minimo: int = 2):
    """Rechaza listas cortas o con valores que no son números finitos."""
    def decorador(func):
        @functools.wraps(func)
        def envoltorio(valores, *args, **kwargs):
            if len(valores) < n_minimo:
                raise ValueError(f"{func.__name__}: se necesitan al menos "
                                 f"{n_minimo} valores y llegaron {len(valores)}")
            for v in valores:
                if isinstance(v, bool) or not isinstance(v, (int, float)) or math.isnan(v):
                    raise ValueError(f"{func.__name__}: valor no válido {v!r}")
            return func(valores, *args, **kwargs)
        return envoltorio
    return decorador
