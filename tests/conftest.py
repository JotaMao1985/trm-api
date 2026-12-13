"""El cliente de pruebas, sin red (capítulos 6, 8 y 9).

Desde el capítulo 8 la configuración, la fuente y el día de hoy son dependencias: las pruebas las cambian con
app.dependency_overrides, sin tocar ningún módulo. Desde el capítulo 9 la base también: cada prueba tiene la suya,
vacía y en memoria, y las pruebas de las migraciones usan una en archivo, creada por Alembic.
"""
import pathlib
from datetime import date

import pytest
from alembic import command
from alembic.config import Config as ConfigAlembic
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

import app as modulo
from config import Settings
from db.sesion import crear_motor
from db.tablas import Base
from dependencias import get_db, get_fuente, get_settings, hoy
from fuentes import FuenteMuestra

RAIZ = pathlib.Path(__file__).parent.parent
DATOS = pathlib.Path(__file__).parent / "datos"
NOVIEMBRE = DATOS / "trm_2026_11.json"
ENERO_A_NOVIEMBRE = DATOS / "trm_2026.json"


@pytest.fixture
def sustituir():
    """Cambia una dependencia por otra en esta prueba; al terminar, todo vuelve a como estaba."""
    def poner(dependencia, valor):
        modulo.app.dependency_overrides[dependencia] = lambda: valor
    yield poner
    modulo.app.dependency_overrides.clear()


@pytest.fixture
def motor_de_prueba() -> Engine:
    """Una base en memoria, vacía, para una prueba. Con sqlite:// cada conexión sería una base distinta:
    StaticPool hace que todas usen la misma, y check_same_thread=False, que TestClient la use desde su hilo.
    Aquí create_all basta; el servicio crea el esquema con Alembic."""
    motor = crear_motor("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    Base.metadata.create_all(motor)
    return motor


@pytest.fixture
def cliente(sustituir, motor_de_prueba):
    sustituir(get_settings, Settings(_env_file=None))  # las pruebas no leen el .env de quien las corre
    sustituir(get_fuente, FuenteMuestra(NOVIEMBRE))
    sustituir(hoy, date(2026, 11, 30))

    def db_de_prueba():
        with Session(motor_de_prueba) as sesion:
            yield sesion

    modulo.app.dependency_overrides[get_db] = db_de_prueba
    return TestClient(modulo.app)  # sin «with»: no corre el lifespan, que exigiría una base migrada


@pytest.fixture
def base_migrada(tmp_path, monkeypatch):
    """Una base vacía en un archivo temporal, llevada a la última revisión con DATABASE_URL, como en Render."""
    url = f"sqlite:///{tmp_path / 'migrada.db'}"
    monkeypatch.setenv("DATABASE_URL", url)  # gana a cualquier .env que haya en la raíz
    monkeypatch.chdir(RAIZ)
    command.upgrade(ConfigAlembic(str(RAIZ / "alembic.ini")), "head")
    motor = create_engine(url)
    yield motor
    motor.dispose()
