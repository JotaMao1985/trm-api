"""trm-api organizado en routers (capítulo 6), con configuración y dependencias (capítulo 8).

Se levanta desde la raíz del repositorio con:
    uvicorn app:app --app-dir src --reload

Este archivo solo arma la aplicación: las rutas viven en routers/, lo que reciben en dependencias.py y la
configuración en config.py (variables TRM_ o .env).
La documentación queda en /docs (Swagger UI), /redoc (Redoc) y /openapi.json (el esquema).
"""
import logging
import math
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from db.migraciones import falta_migrar
from db.sesion import motor_para
from dependencias import get_settings
from modelos import Rechazo, Rechazos
from registros import configurar
from routers import exposiciones, salud, trm

bitacora = logging.getLogger("trm_api.rechazos")


@asynccontextmanager
async def ciclo_de_vida(app: FastAPI) -> AsyncIterator[None]:
    """Antes de atender: leer y validar la configuración, y comprobar que la base esté migrada (capítulo 9).
    Si algo falla, el servicio no arranca: mejor eso que un 500 en la primera petición."""
    config = get_settings()
    configurar(config.nivel_log)
    motivo = falta_migrar(motor_para(config.database_url))
    if motivo:
        raise RuntimeError(motivo)
    yield


app = FastAPI(
    lifespan=ciclo_de_vida,
    title="trm-api",
    version="0.9.0",
    description="La TRM peso-dólar de datos.gov.co (conjunto 32sa-8pi3, CC BY-SA 4.0) y el VaR histórico "
    "de posiciones en dólares.",
)
app.include_router(salud.router)
app.include_router(trm.router)
app.include_router(exposiciones.router)


def _a_json(valor: Any) -> Any:
    """NaN e infinito no son JSON: se devuelven como texto. Sin esto, un NaN en el cuerpo termina en 500."""
    if isinstance(valor, float) and not math.isfinite(valor):
        return str(valor)
    if isinstance(valor, dict):
        return {k: _a_json(v) for k, v in valor.items()}
    if isinstance(valor, (list, tuple)):
        return [_a_json(v) for v in valor]
    return jsonable_encoder(valor)


@app.exception_handler(RequestValidationError)
async def rechazo_explicado(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Todo 422 sale con el mismo cuerpo: campo, valor, regla y motivo (capítulo 7)."""
    rechazos = [
        Rechazo(
            campo=".".join(str(parte) for parte in e["loc"]),
            valor=_a_json(e.get("input")),
            regla=e["type"],
            motivo=e["msg"],
            # el contexto de un ValueError trae la excepción misma, que no es un dato: se deja fuera
            contexto=_a_json({k: v for k, v in e.get("ctx", {}).items() if k != "error"}) or None,
        )
        for e in exc.errors()
    ]
    bitacora.warning("%s %s: %d rechazo(s) %s", request.method, request.url.path, len(rechazos),
                     sorted({r.regla for r in rechazos}))
    return JSONResponse(status_code=422, content=Rechazos(rechazos=rechazos).model_dump(mode="json"))
