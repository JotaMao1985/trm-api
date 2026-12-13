"""Cargar de una vez la historia de la TRM en la caché (capítulo 9), con SQLAlchemy Core.

Para miles de filas no hacen falta objetos: una sola sentencia INSERT con la lista de valores (executemany).
Uso, desde la raíz y con la base ya migrada:  PYTHONPATH=src python -m db.precarga tests/datos/trm_historia.json
"""
import json
import pathlib
import sys

from sqlalchemy import Connection, func, insert, select

from db.tablas import Base
from modelos import ObservacionTRM

OBSERVACIONES = Base.metadata.tables["observacion_trm"]  # la Table de Core, sin la clase del ORM
CONSULTAS = Base.metadata.tables["consulta_fuente"]


def precargar(conexion: Connection, crudas: list[dict]) -> int:
    """Valida las filas crudas, las inserta y anota el rango como ya consultado. Solo sobre una caché vacía."""
    if conexion.scalar(select(func.count()).select_from(OBSERVACIONES)):
        raise ValueError("la caché ya tiene observaciones: la precarga es para una base vacía")
    observaciones = [ObservacionTRM.model_validate(c) for c in crudas]  # a la base solo entra lo validado
    conexion.execute(insert(OBSERVACIONES), [{"desde": o.desde, "hasta": o.hasta, "valor": o.valor} for o in observaciones])
    conexion.execute(insert(CONSULTAS), {"desde": observaciones[0].desde, "hasta": observaciones[-1].hasta})
    return len(observaciones)


if __name__ == "__main__":
    from db.sesion import motor_para
    from dependencias import get_settings

    crudas = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
    with motor_para(get_settings().database_url).begin() as conexion:  # begin(): commit al salir, rollback si falla
        print(f"{precargar(conexion, crudas)} observaciones precargadas")
