"""Las rutas de la TRM (capítulo 5), movidas a su router en el capítulo 6.

El 502 se declara una vez, en el router: vale para todas sus rutas, porque todas consultan la fuente.
"""
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

import servicio
from modelos import ObservacionTRM, RangoFechas
from servicio import FALLA_FUENTE, Error

router = APIRouter(prefix="/trm", tags=["trm"], responses=FALLA_FUENTE)


@router.get("")
def trm(rango: Annotated[RangoFechas, Query()]) -> list[ObservacionTRM]:
    """Las observaciones vigentes algún día entre desde y hasta."""
    return list(servicio.serie_o_502(rango.desde, rango.hasta))


@router.get("/ultima", responses={404: {"model": Error, "description": "No hay observaciones en los últimos días"}})
def trm_ultima() -> ObservacionTRM:
    """La observación más reciente de los últimos días."""
    serie = servicio.serie_o_502(servicio.hoy() - timedelta(days=servicio.DIAS_ATRAS), servicio.hoy())
    if len(serie) == 0:
        raise HTTPException(
            status_code=404,
            detail=f"sin observaciones en los {servicio.DIAS_ATRAS} días anteriores a {servicio.hoy()}",
        )
    return list(serie)[-1]  # serie[-1] también sirve, pero el revisor de tipos no sabe que es una observación


@router.get("/rendimientos")
def trm_rendimientos(rango: Annotated[RangoFechas, Query()], log: bool = False) -> list[float]:
    """Rendimientos entre observaciones consecutivas del rango (la serie del capítulo 3)."""
    serie = servicio.serie_o_502(rango.desde, rango.hasta)
    if len(serie) < 2:
        raise HTTPException(status_code=422, detail=f"se necesitan al menos 2 observaciones; el rango tiene {len(serie)}")
    return serie.rendimientos(logaritmicos=log)
