"""El motor de la base (capítulo 9): uno por URL y por proceso. La sesión por petición (get_db) está en dependencias.py."""
from functools import lru_cache

from sqlalchemy import Engine, create_engine, event


def crear_motor(url: str, **opciones) -> Engine:
    """Un motor para la URL. Si es SQLite, cada conexión nueva activa las claves foráneas."""
    motor = create_engine(url, **opciones)
    if motor.dialect.name == "sqlite":
        @event.listens_for(motor, "connect")
        def _claves_foraneas(conexion_dbapi, _registro):
            conexion_dbapi.execute("PRAGMA foreign_keys = ON")
    return motor


@lru_cache
def motor_para(url: str) -> Engine:
    """El motor de la URL, creado la primera vez que se pide y reusado después: guarda el pool de conexiones."""
    # pool_pre_ping (capítulo 12): una base aparte puede cortar una conexión guardada; se comprueba antes de usarla
    return crear_motor(url, pool_pre_ping=True)
