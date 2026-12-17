"""Lo que el servicio escribe mientras corre (capítulo 12): una línea por evento, a la salida estándar y en UTC.

La plataforma guarda lo que sale por ahí. El servicio no sabe de archivos ni de rotación.
"""
import functools
import logging
import logging.config
import time
from collections.abc import Callable
from typing import ParamSpec, TypeVar

P = ParamSpec("P")
R = TypeVar("R")


class SinSondeos(logging.Filter):
    """La plataforma pide /health cada pocos segundos: un 200 ahí no es noticia. Uno que falla sí se escribe."""

    def filter(self, record: logging.LogRecord) -> bool:
        a = record.args  # uvicorn.access: cliente, método, ruta, versión de HTTP y código
        return not (isinstance(a, tuple) and len(a) == 5 and a[2] == "/health" and a[4] == 200)


class EnUTC(logging.Formatter):
    converter = staticmethod(time.gmtime)


def configurar(nivel: str) -> None:
    """Un solo formato para la app y para uvicorn. La llama el lifespan con Settings.nivel_log."""
    logging.config.dictConfig({
        "version": 1,
        "disable_existing_loggers": False,
        "filters": {"sondeos": {"()": SinSondeos}},
        "formatters": {"linea": {
            "()": EnUTC,
            "format": "%(asctime)s %(levelname)-7s %(name)s | %(message)s",
            "datefmt": "%Y-%m-%dT%H:%M:%SZ",
        }},
        "handlers": {"salida": {"class": "logging.StreamHandler", "stream": "ext://sys.stdout", "formatter": "linea"}},
        "root": {"level": nivel, "handlers": ["salida"]},
        "loggers": {
            # uvicorn trae sus propios manejadores: se quitan para que sus líneas suban a la raíz y salgan iguales
            "uvicorn": {"handlers": [], "propagate": True},
            "uvicorn.access": {"handlers": [], "propagate": True, "filters": ["sondeos"]},
            "alembic": {"level": "WARNING"},  # el lifespan pregunta por la revisión: que no lo anuncie cada vez
        },
    })


def cronometrada(funcion: Callable[P, R]) -> Callable[P, R]:
    """Escribe cuánto tardó cada llamada, también si termina en error (capítulo 13). Con wraps conserva la firma, que es
    lo que FastAPI lee de una ruta."""

    @functools.wraps(funcion)
    def envuelta(*args: P.args, **kwargs: P.kwargs) -> R:
        inicio = time.perf_counter()
        try:
            return funcion(*args, **kwargs)
        finally:
            logging.getLogger("trm_api.tiempos").info("%s %.1f ms", funcion.__qualname__, 1000 * (time.perf_counter() - inicio))

    return envuelta
