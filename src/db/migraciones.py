"""¿Está la base en la última migración? (capítulo 9). El servicio lo pregunta antes de atender."""
import pathlib

from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Engine

RAIZ = pathlib.Path(__file__).resolve().parents[2]  # la raíz del repositorio, donde está alembic.ini


def falta_migrar(motor: Engine) -> str | None:
    """None si la base está en la última revisión; si no, un mensaje que dice qué hacer."""
    cabeza = ScriptDirectory.from_config(Config(str(RAIZ / "alembic.ini"))).get_current_head()
    with motor.connect() as conexion:
        actual = MigrationContext.configure(conexion).get_current_revision()
    if actual == cabeza:
        return None
    return f"la base está en la revisión {actual}, no en {cabeza}: corre alembic upgrade head"
