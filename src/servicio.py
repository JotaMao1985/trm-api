"""Lo que comparten los routers (capítulo 6): la fuente, el día de hoy y la serie (o un 502).

Los routers leen `servicio.fuente` y llaman a `servicio.hoy()` en cada petición; no hacen
`from servicio import fuente`. Así, cuando una prueba cambia `servicio.fuente` por la muestra, el cambio
les llega. En el capítulo 8 la fuente pasa a inyectarse con Depends.
"""
from datetime import date
from typing import Any

import pydantic
import requests
from fastapi import HTTPException
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel

from modelos import Rechazos

from fuentes import FuenteDatosGov, FuenteTRM, construir_serie
from serie import SerieTRM

fuente: FuenteTRM = FuenteDatosGov()
DIAS_ATRAS = 15  # la TRM no se publica en fines de semana ni festivos: basta una ventana corta


class Error(BaseModel):
    """El cuerpo de toda respuesta de error que lanza HTTPException: {"detail": "..."}."""

    detail: str


# El tipo que FastAPI espera en `responses=`: código -> descripción de la respuesta.
Respuestas = dict[int | str, dict[str, Any]]

# El cuerpo de todo 422 (capítulo 7): lo arma el manejador de app.py, y así aparece en /docs.
RECHAZOS: Respuestas = {422: {"model": Rechazos, "description": "Lo que no pasó la validación, con su motivo"}}

# El salto máximo que la revisión admite entre dos observaciones seguidas, como log-rendimiento (capítulo 7).
# Referencia: en las 8401 observaciones de 1991-12-02 a 2026-12-08 (tests/datos/trm_historia.json) el mayor
# salto fue 0,0593, el 2020-03-10. Un umbral redondo por encima no marca nada de esa historia.
UMBRAL_SALTO = 0.10

# Para las rutas que consultan la fuente: así el 502 aparece en /docs.
FALLA_FUENTE: Respuestas = {502: {"model": Error, "description": "La fuente de la TRM no respondió o mandó datos inválidos"}}


def hoy() -> date:
    return date.today()


def serie_o_502(desde: date, hasta: date) -> SerieTRM:
    """Si falla la fuente, la culpa no es del cliente: 502, no 422 ni 500."""
    try:
        return construir_serie(fuente, desde, hasta)
    except requests.RequestException as e:
        raise HTTPException(status_code=502, detail=f"la fuente de la TRM no respondió: {type(e).__name__}")
    except pydantic.ValidationError as e:
        raise HTTPException(status_code=502, detail=f"la fuente de la TRM mandó {e.error_count()} dato(s) inválido(s)")


def rechazar(campo: tuple[str | int, ...], valor: object, regla: str, motivo: str, **contexto: object) -> None:
    """Un 422 con el mismo formato que los de Pydantic, para una regla que solo se puede comprobar con los datos."""
    raise RequestValidationError([{"loc": campo, "input": valor, "type": regla, "msg": motivo, "ctx": contexto}])
