"""Lo que comparten los routers: el cuerpo de los errores y cómo se declaran (capítulos 6 y 7).

Hasta el capítulo 7 también guardaba la fuente, el día de hoy y el umbral de la revisión. En el capítulo 8 la
fuente y el día pasan a dependencias (dependencias.py) y el umbral a la configuración (config.py).
"""
from typing import Any

from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel

from modelos import Rechazos


class Error(BaseModel):
    """El cuerpo de toda respuesta de error que lanza HTTPException: {"detail": "..."}."""

    detail: str


# El tipo que FastAPI espera en `responses=`: código -> descripción de la respuesta.
Respuestas = dict[int | str, dict[str, Any]]

# El cuerpo de todo 422 (capítulo 7): lo arma el manejador de app.py, y así aparece en /docs.
RECHAZOS: Respuestas = {422: {"model": Rechazos, "description": "Lo que no pasó la validación, con su motivo"}}

# Para las rutas que consultan la fuente: así el 502 aparece en /docs.
FALLA_FUENTE: Respuestas = {502: {"model": Error, "description": "La fuente de la TRM no respondió o mandó datos inválidos"}}


def rechazar(campo: tuple[str | int, ...], valor: object, regla: str, motivo: str, **contexto: object) -> None:
    """Un 422 con el mismo formato que los de Pydantic, para una regla que solo se puede comprobar con los datos."""
    raise RequestValidationError([{"loc": campo, "input": valor, "type": regla, "msg": motivo, "ctx": contexto}])
