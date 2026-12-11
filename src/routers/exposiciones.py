"""Las exposiciones: posiciones en dólares que el servicio guarda, y su VaR histórico (capítulos 6 y 7).

Se guardan en un diccionario en memoria: al reiniciar el servicio se pierden. El capítulo 9 las lleva a
una base de datos.
"""
import itertools
from typing import Annotated

import numpy as np
from fastapi import APIRouter, HTTPException, Query, Response
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, ValidationError

import servicio
from dependencias import Config, SerieDelRango
from modelos import Exposicion, ExposicionNueva, Hueco, Metodo, Muestra, Nivel, RangoFechas, RespuestaVaR
from servicio import FALLA_FUENTE, RECHAZOS, Error, Respuestas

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


@router.post("", status_code=201, responses=NOMBRE_REPETIDO | RECHAZOS)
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


@router.get("/{exposicion_id}", responses=NO_EXISTE | RECHAZOS)
def obtener(exposicion_id: int) -> Exposicion:
    """Una exposición por su id."""
    return _buscar(exposicion_id)


@router.put("/{exposicion_id}", responses=NO_EXISTE | NOMBRE_REPETIDO | RECHAZOS)
def reemplazar(exposicion_id: int, nueva: ExposicionNueva) -> Exposicion:
    """Reemplaza la exposición entera. Repetir la misma petición deja el mismo estado: PUT es idempotente."""
    _buscar(exposicion_id)
    _nombre_libre(nueva.nombre, salvo=exposicion_id)
    _exposiciones[exposicion_id] = Exposicion(id=exposicion_id, **nueva.model_dump())
    return _exposiciones[exposicion_id]


@router.delete("/{exposicion_id}", status_code=204, responses=NO_EXISTE | RECHAZOS)
def borrar(exposicion_id: int) -> None:
    """Borra la exposición. La respuesta 204 no lleva cuerpo."""
    _buscar(exposicion_id)
    del _exposiciones[exposicion_id]


class _Calculo(BaseModel):
    """Las dos reglas que solo se pueden comprobar con los datos, validadas juntas: así llegan los dos errores."""

    muestra: Muestra
    metodo: Metodo


@router.get("/{exposicion_id}/var", responses=NO_EXISTE | FALLA_FUENTE | RECHAZOS)
def var_historico(
    exposicion_id: int,
    rango: Annotated[RangoFechas, Query()],
    serie: SerieDelRango,
    config: Config,
    nivel: Annotated[Nivel | None, Query(description="Nivel de confianza del VaR: mayor que 0,5 y menor que 1. Si no se da, el de la configuración (TRM_NIVEL_VAR).")] = None,
) -> RespuestaVaR:
    """VaR histórico de la exposición, en pesos.

    Es la pérdida que solo una fracción 1 - nivel de los rendimientos del rango habría superado, aplicada al
    monto en dólares y a la última TRM del rango. Responde 422 si la serie tiene huecos o si no tiene
    rendimientos suficientes para el nivel pedido.
    """
    exposicion = _buscar(exposicion_id)
    nivel = config.nivel_var if nivel is None else nivel
    observaciones = list(serie)
    try:
        calculo = _Calculo.model_validate({
            "muestra": {
                "desde": observaciones[0].desde if observaciones else rango.desde,
                "hasta": observaciones[-1].hasta if observaciones else rango.hasta,
                "n_observaciones": len(observaciones),
                "dias_por_rendimiento": serie.dias_por_rendimiento(),
                "huecos": [Hueco(vence=a.hasta, sigue=b.desde) for a, b in serie.huecos()],
            },
            "metodo": {"nivel": nivel, "n_rendimientos": max(len(observaciones) - 1, 0)},
        })
    except ValidationError as e:
        # Dentro de la ruta un ValidationError sería un 500: se relanza como lo que es, un 422.
        raise RequestValidationError(e.errors(include_url=False))
    cuantil = float(np.quantile(serie.rendimientos(), 1 - nivel))  # interpolación lineal, el método por omisión de NumPy
    trm = observaciones[-1]
    return RespuestaVaR(
        exposicion=exposicion,
        muestra=calculo.muestra,
        metodo=calculo.metodo,
        trm_cierre=trm,
        var_cop=round(-cuantil * exposicion.monto_usd * trm.valor, 2),
    )
