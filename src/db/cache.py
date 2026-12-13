"""Una fuente que recuerda (capítulo 9): la caché transparente de la TRM.

Envuelve a cualquier FuenteTRM y se comporta como ella. Un rango que terminó antes de hoy ya no cambia: si ya se
pidió, se responde desde la tabla observacion_trm, sin red. Si no, se le pide a la fuente, se guarda y se anota.
Quien la usa (construir_serie, las rutas) no se entera de que hay una base de datos detrás.
"""
from datetime import date

import pydantic
from sqlalchemy import select
from sqlalchemy.orm import Session

from db.tablas import ConsultaFuente, ObservacionFila
from fuentes import FuenteTRM
from modelos import ObservacionTRM


class FuenteConCache(FuenteTRM):
    def __init__(self, fuente: FuenteTRM, sesion: Session, hoy: date) -> None:
        self.fuente, self.sesion, self.hoy = fuente, sesion, hoy

    def _cubierto(self, desde: date, hasta: date) -> bool:
        consulta = select(ConsultaFuente).where(ConsultaFuente.desde <= desde, ConsultaFuente.hasta >= hasta)
        return self.sesion.scalars(consulta).first() is not None

    def pedir(self, desde: date, hasta: date) -> list[dict]:
        if hasta < self.hoy and self._cubierto(desde, hasta):
            filas = self.sesion.scalars(
                select(ObservacionFila).where(ObservacionFila.desde <= hasta, ObservacionFila.hasta >= desde)
                .order_by(ObservacionFila.desde)
            )
            # El mismo formato que manda datos.gov.co, para que el resto del servicio no note la diferencia.
            return [{"valor": str(f.valor), "vigenciadesde": f"{f.desde}T00:00:00.000",
                     "vigenciahasta": f"{f.hasta}T00:00:00.000"} for f in filas]
        crudas = self.fuente.pedir(desde, hasta)
        if hasta < self.hoy:
            self._guardar(crudas, desde, hasta)
        return crudas

    def _guardar(self, crudas: list[dict], desde: date, hasta: date) -> None:
        try:
            # A la base solo entra lo que pasó la validación (capítulo 7). Si algo no pasa, no se guarda nada:
            # construir_serie volverá a validar y la ruta responderá 502, no un 500 desde aquí.
            observaciones = [ObservacionTRM.model_validate(c) for c in crudas]
        except pydantic.ValidationError:
            return
        for o in observaciones:
            # merge: si la observación ya estaba (otro rango la trajo), la actualiza; si no, la crea. Vale en SQLite y en PostgreSQL.
            self.sesion.merge(ObservacionFila(desde=o.desde, hasta=o.hasta, valor=o.valor))
        self.sesion.add(ConsultaFuente(desde=desde, hasta=hasta))
        self.sesion.commit()
