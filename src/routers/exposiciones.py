"""Las exposiciones: posiciones en dólares que el servicio guarda, y su VaR histórico (capítulo 6).

Se guardan en un diccionario en memoria: al reiniciar el servicio se pierden. El capítulo 9 las lleva a
una base de datos.
"""
import itertools
from typing import Annotated

import numpy as np
from fastapi import APIRouter, HTTPException, Query, Response

import servicio
from modelos import Exposicion, ExposicionNueva, RangoFechas, VaRHistorico
from servicio import FALLA_FUENTE, Error, Respuestas

router = APIRouter(prefix="/exposiciones", tags=["exposiciones"])

NO_EXISTE: Respuestas = {404: {"model": Error, "description": "No hay una exposición con ese id"}}
NOMBRE_REPETIDO: Respuestas = {409: {"model": Error, "description": "Ya hay otra exposición con ese nombre"}}

_exposiciones: dict[int, Exposicion] = {}
_ids = itertools.count(1)  # un id borrado no se vuelve a usar


def _buscar(exposicion_id: int) -> Exposicion:
    if exposicion_id not in _exposiciones:
        raise HTTPException(status_code=404, detail=f"no hay una exposición con id {exposicion_id}")
    return _exposiciones[exposicion_id]


def _nombre_libre(nombre: str, salvo: int | None = None) -> None:
    if any(e.nombre == nombre and e.id != salvo for e in _exposiciones.values()):
        raise HTTPException(status_code=409, detail=f"ya hay una exposición llamada {nombre!r}")


@router.post("", status_code=201, responses=NOMBRE_REPETIDO)
def crear(nueva: ExposicionNueva, response: Response) -> Exposicion:
    """Crea una exposición. El id lo asigna el servidor, y la dirección del recurso nuevo va en Location."""
    _nombre_libre(nueva.nombre)
    exposicion = Exposicion(id=next(_ids), **nueva.model_dump())
    _exposiciones[exposicion.id] = exposicion
    response.headers["Location"] = f"{router.prefix}/{exposicion.id}"
    return exposicion


@router.get("")
def listar() -> list[Exposicion]:
    """Todas las exposiciones guardadas."""
    return list(_exposiciones.values())


@router.get("/{exposicion_id}", responses=NO_EXISTE)
def obtener(exposicion_id: int) -> Exposicion:
    """Una exposición por su id."""
    return _buscar(exposicion_id)


@router.put("/{exposicion_id}", responses=NO_EXISTE | NOMBRE_REPETIDO)
def reemplazar(exposicion_id: int, nueva: ExposicionNueva) -> Exposicion:
    """Reemplaza la exposición entera. Repetir la misma petición deja el mismo estado: PUT es idempotente."""
    _buscar(exposicion_id)
    _nombre_libre(nueva.nombre, salvo=exposicion_id)
    _exposiciones[exposicion_id] = Exposicion(id=exposicion_id, **nueva.model_dump())
    return _exposiciones[exposicion_id]


@router.delete("/{exposicion_id}", status_code=204, responses=NO_EXISTE)
def borrar(exposicion_id: int) -> None:
    """Borra la exposición. La respuesta 204 no lleva cuerpo."""
    _buscar(exposicion_id)
    del _exposiciones[exposicion_id]


@router.get("/{exposicion_id}/var", responses=NO_EXISTE | FALLA_FUENTE)
def var_historico(
    exposicion_id: int,
    rango: Annotated[RangoFechas, Query()],
    nivel: Annotated[float, Query(gt=0.5, lt=1)] = 0.95,
) -> VaRHistorico:
    """VaR histórico de la exposición, en pesos.

    Es la pérdida que solo una fracción 1 - nivel de los rendimientos del rango habría superado, aplicada al
    monto en dólares y a la última TRM del rango.
    """
    exposicion = _buscar(exposicion_id)
    serie = servicio.serie_o_502(rango.desde, rango.hasta)
    if len(serie) < 2:
        raise HTTPException(status_code=422, detail=f"se necesitan al menos 2 observaciones; el rango tiene {len(serie)}")
    rendimientos = serie.rendimientos()
    trm = list(serie)[-1].valor
    cuantil = float(np.quantile(rendimientos, 1 - nivel))  # interpolación lineal, el método por omisión de NumPy
    return VaRHistorico(
        exposicion_id=exposicion_id,
        nivel=nivel,
        n_rendimientos=len(rendimientos),
        trm=trm,
        var_cop=round(-cuantil * exposicion.monto_usd * trm, 2),
    )
