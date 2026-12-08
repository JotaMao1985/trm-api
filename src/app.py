"""trm-api organizado en routers (capítulo 6).

Se levanta desde la raíz del repositorio con:
    uvicorn app:app --app-dir src --reload

Este archivo solo arma la aplicación: las rutas viven en routers/ y lo que comparten, en servicio.py.
La documentación queda en /docs (Swagger UI), /redoc (Redoc) y /openapi.json (el esquema).
"""
from fastapi import FastAPI

from routers import exposiciones, salud, trm

app = FastAPI(
    title="trm-api",
    version="0.6.0",
    description="La TRM peso-dólar de datos.gov.co (conjunto 32sa-8pi3, CC BY-SA 4.0) y el VaR histórico "
    "de posiciones en dólares.",
)
app.include_router(salud.router)
app.include_router(trm.router)
app.include_router(exposiciones.router)
