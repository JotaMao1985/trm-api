"""Las rutas de la TRM (capítulo 5), movidas a su router en el capítulo 6.

El 502 se declara una vez, en el router: vale para todas sus rutas. El 422 propio, en las que reciben parámetros. La revisión de saltos y
huecos es del capítulo 7. Desde el capítulo 8 las rutas reciben la serie del rango, la fuente, el día de hoy y la
configuración como dependencias (dependencias.py), en lugar de leerlas de servicio.py.
"""
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

import servicio
from dependencias import Config, Fuente, Hoy, SerieDelRango, serie_o_502
from modelos import Hueco, ObservacionTRM, RangoFechas, RevisionTRM, Sospechosa
from servicio import FALLA_FUENTE, RECHAZOS, Error

router = APIRouter(prefix="/trm", tags=["trm"], responses=FALLA_FUENTE)


@router.get("", responses=RECHAZOS)
def trm(serie: SerieDelRango) -> list[ObservacionTRM]:
    """Las observaciones vigentes algún día entre desde y hasta."""
    return list(serie)


@router.get("/ultima", responses={404: {"model": Error, "description": "No hay observaciones en los últimos días"}})
def trm_ultima(fuente: Fuente, hoy: Hoy, config: Config) -> ObservacionTRM:
    """La observación más reciente de los últimos días."""
    serie = serie_o_502(fuente, hoy - timedelta(days=config.dias_atras), hoy)
    if len(serie) == 0:
        raise HTTPException(
            status_code=404,
            detail=f"sin observaciones en los {config.dias_atras} días anteriores a {hoy}",
        )
    return list(serie)[-1]  # serie[-1] también sirve, pero el revisor de tipos no sabe que es una observación


@router.get("/rendimientos", responses=RECHAZOS)
def trm_rendimientos(rango: Annotated[RangoFechas, Query()], serie: SerieDelRango, log: bool = False) -> list[float]:
    """Rendimientos entre observaciones consecutivas del rango (la serie del capítulo 3)."""
    if len(serie) < 2:
        servicio.rechazar(("query",), {"desde": rango.desde, "hasta": rango.hasta}, "pocas_observaciones",
                          f"se necesitan al menos 2 observaciones; el rango tiene {len(serie)}", n=len(serie))
    return serie.rendimientos(logaritmicos=log)


@router.get("/revision", responses=RECHAZOS)
def trm_revision(serie: SerieDelRango, config: Config) -> RevisionTRM:
    """Revisa el rango sin rechazar nada: los saltos que pasan del umbral y los huecos entre vigencias.

    Al recoger datos, lo raro se marca para que alguien lo mire; rechazarlo sesgaría lo que se calcule después.
    """
    return RevisionTRM(
        n_observaciones=len(serie),
        umbral=config.umbral_salto,
        sospechosas=[Sospechosa(observacion=b, anterior=a, log_rendimiento=round(r, 4))
                     for a, b, r in serie.saltos(config.umbral_salto)],
        huecos=[Hueco(vence=a.hasta, sigue=b.desde) for a, b in serie.huecos()],
    )
