"""Las exposiciones: posiciones en dólares que el servicio guarda, y su VaR histórico (capítulos 6 y 7).

Desde el capítulo 9 se guardan en la tabla exposicion: sobreviven a un reinicio. Cada ruta recibe la sesión de
la petición (BaseDeDatos) y devuelve el modelo de Pydantic, no la fila.
"""
from datetime import date, datetime
from typing import Annotated

import numpy as np
from fastapi import APIRouter, HTTPException, Query, Response
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from db.tablas import CalculoVaR, ExposicionFila
from dependencias import BaseDeDatos, Config, SerieDelRango
from modelos import Exposicion, ExposicionNueva, Hueco, Metodo, Muestra, Nivel, RangoFechas, RespuestaVaR
from servicio import FALLA_FUENTE, RECHAZOS, Error, Respuestas

router = APIRouter(prefix="/exposiciones", tags=["exposiciones"])

NO_EXISTE: Respuestas = {404: {"model": Error, "description": "No hay una exposición con ese id"}}
NOMBRE_REPETIDO: Respuestas = {409: {"model": Error, "description": "Ya hay otra exposición con ese nombre"}}


def _buscar(db: BaseDeDatos, exposicion_id: int) -> ExposicionFila:
    fila = db.get(ExposicionFila, exposicion_id)
    if fila is None:
        raise HTTPException(status_code=404, detail=f"no hay una exposición con id {exposicion_id}")
    return fila


def _como_modelo(fila: ExposicionFila) -> Exposicion:
    return Exposicion.model_validate(fila, from_attributes=True)


def _guardar(db: BaseDeDatos, fila: ExposicionFila) -> None:
    """commit, y si la base rechaza el nombre repetido (UNIQUE), 409 en vez de 500."""
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail=f"ya hay una exposición llamada {fila.nombre!r}")


@router.post("", status_code=201, responses=NOMBRE_REPETIDO | RECHAZOS)
def crear(nueva: ExposicionNueva, response: Response, db: BaseDeDatos) -> Exposicion:
    """Crea una exposición. El id lo asigna la base, y la dirección del recurso nuevo va en Location."""
    fila = ExposicionFila(**nueva.model_dump())
    db.add(fila)
    _guardar(db, fila)
    response.headers["Location"] = f"{router.prefix}/{fila.id}"
    return _como_modelo(fila)


@router.get("")
def listar(db: BaseDeDatos) -> list[Exposicion]:
    """Todas las exposiciones guardadas, por id."""
    return [_como_modelo(f) for f in db.scalars(select(ExposicionFila).order_by(ExposicionFila.id))]


@router.get("/{exposicion_id}", responses=NO_EXISTE | RECHAZOS)
def obtener(exposicion_id: int, db: BaseDeDatos) -> Exposicion:
    """Una exposición por su id."""
    return _como_modelo(_buscar(db, exposicion_id))


@router.put("/{exposicion_id}", responses=NO_EXISTE | NOMBRE_REPETIDO | RECHAZOS)
def reemplazar(exposicion_id: int, nueva: ExposicionNueva, db: BaseDeDatos) -> Exposicion:
    """Reemplaza la exposición entera. Repetir la misma petición deja el mismo estado: PUT es idempotente."""
    fila = _buscar(db, exposicion_id)
    fila.nombre, fila.monto_usd = nueva.nombre, nueva.monto_usd
    _guardar(db, fila)
    return _como_modelo(fila)


@router.delete("/{exposicion_id}", status_code=204, responses=NO_EXISTE | RECHAZOS)
def borrar(exposicion_id: int, db: BaseDeDatos) -> None:
    """Borra la exposición. La respuesta 204 no lleva cuerpo."""
    db.delete(_buscar(db, exposicion_id))
    db.commit()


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
    db: BaseDeDatos,
    nivel: Annotated[Nivel | None, Query(description="Nivel de confianza del VaR: mayor que 0,5 y menor que 1. Si no se da, el de la configuración (TRM_NIVEL_VAR).")] = None,
) -> RespuestaVaR:
    """VaR histórico de la exposición, en pesos.

    Es la pérdida que solo una fracción 1 - nivel de los rendimientos del rango habría superado, aplicada al
    monto en dólares y a la última TRM del rango. Responde 422 si la serie tiene huecos o si no tiene
    rendimientos suficientes para el nivel pedido.
    """
    exposicion = _como_modelo(_buscar(db, exposicion_id))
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
    respuesta = RespuestaVaR(
        exposicion=exposicion,
        muestra=calculo.muestra,
        metodo=calculo.metodo,
        trm_cierre=trm,
        var_cop=round(-cuantil * exposicion.monto_usd * trm.valor, 2),
    )
    # Cada cálculo queda en el histórico. Es un GET que escribe, pero solo un registro: el cliente no cambia nada
    # de lo que pidió, y repetir la petición da la misma respuesta.
    db.add(CalculoVaR(
        exposicion_id=exposicion.id, desde=respuesta.muestra.desde, hasta=respuesta.muestra.hasta,
        nivel=nivel, n_rendimientos=respuesta.metodo.n_rendimientos, var_cop=respuesta.var_cop,
    ))
    db.commit()
    return respuesta


class CalculoGuardado(BaseModel):
    """Un VaR del histórico, tal como se calculó."""

    creado_en: datetime
    desde: date
    hasta: date
    nivel: float
    n_rendimientos: int
    var_cop: float


@router.get("/{exposicion_id}/var/historial", responses=NO_EXISTE | RECHAZOS)
def historial_var(exposicion_id: int, db: BaseDeDatos) -> list[CalculoGuardado]:
    """Los VaR que ya se calcularon para esta exposición, del más antiguo al más reciente."""
    fila = _buscar(db, exposicion_id)
    return [CalculoGuardado.model_validate(c, from_attributes=True) for c in fila.calculos]
