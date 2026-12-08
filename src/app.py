"""El primer servicio de trm-api (capítulo 5).

Se levanta desde la raíz del repositorio con:
    uvicorn app:app --app-dir src --reload

Las rutas que consultan la fuente son `def`: la fuente usa requests (o lee un archivo), que bloquea,
y FastAPI corre cada `def` en un hilo aparte para no detener a las demás peticiones. /health no espera
nada, así que va con `async def`, como recomienda la documentación de FastAPI para el cómputo trivial.
"""
from datetime import date, timedelta
from typing import Annotated

import pydantic
import requests
from fastapi import FastAPI, HTTPException, Query

from fuentes import FuenteDatosGov, FuenteTRM, construir_serie
from modelos import ObservacionTRM, RangoFechas
from serie import SerieTRM

app = FastAPI(title="trm-api", version="0.5.0",
              description="La TRM peso-dólar de datos.gov.co (conjunto 32sa-8pi3, CC BY-SA 4.0).")

# La fuente es una variable del módulo: las pruebas la cambian por la muestra.
# En el capítulo 8 pasa a inyectarse con Depends.
fuente: FuenteTRM = FuenteDatosGov()
DIAS_ATRAS = 15  # la TRM no se publica en fines de semana ni festivos: basta una ventana corta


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


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/trm")
def trm(rango: Annotated[RangoFechas, Query()]) -> list[ObservacionTRM]:
    """Las observaciones vigentes algún día entre desde y hasta."""
    return list(serie_o_502(rango.desde, rango.hasta))


@app.get("/trm/ultima")
def trm_ultima() -> ObservacionTRM:
    """La observación más reciente de los últimos días."""
    serie = serie_o_502(hoy() - timedelta(days=DIAS_ATRAS), hoy())
    if len(serie) == 0:
        raise HTTPException(status_code=404, detail=f"sin observaciones en los {DIAS_ATRAS} días anteriores a {hoy()}")
    return list(serie)[-1]  # serie[-1] también sirve, pero el revisor de tipos no sabe que es una observación


@app.get("/trm/rendimientos")
def trm_rendimientos(rango: Annotated[RangoFechas, Query()], log: bool = False) -> list[float]:
    """Rendimientos entre observaciones consecutivas del rango (la serie del capítulo 3)."""
    serie = serie_o_502(rango.desde, rango.hasta)
    if len(serie) < 2:
        raise HTTPException(status_code=422, detail=f"se necesitan al menos 2 observaciones; el rango tiene {len(serie)}")
    return serie.rendimientos(logaritmicos=log)
