"""Lo que comparten las pruebas (capítulos 6, 8, 9 y 10).

Desde el capítulo 8 la configuración, la fuente y el día de hoy son dependencias: las pruebas las cambian con
app.dependency_overrides, sin tocar ningún módulo. Desde el capítulo 9 la base también: cada prueba tiene la suya,
vacía y en memoria, y las pruebas de las migraciones usan una en archivo, creada por Alembic. Desde el capítulo 10,
una fuente que anota lo que se le pide, otra que siempre falla, y ninguna prueba puede salir a la red. Desde el 13, el modelo.
"""
import logging
import os
import pathlib
import socket
from datetime import date

import pytest
import requests
from alembic import command
from alembic.config import Config as ConfigAlembic
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, make_url
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

import app as modulo
from config import Settings
from db.sesion import crear_motor
from db.tablas import Base
from dependencias import get_db, get_fuente, get_modelo, get_settings, hoy
from fuentes import FuenteMuestra, FuenteTRM
from volatilidad import Modelo, cargar

RAIZ = pathlib.Path(__file__).parent.parent
DATOS = pathlib.Path(__file__).parent / "datos"
NOVIEMBRE = DATOS / "trm_2026_11.json"
ENERO_A_NOVIEMBRE = DATOS / "trm_2026.json"
HISTORIA = DATOS / "trm_historia.json"
ARTEFACTO = RAIZ / "artefactos" / "volatilidad-1.joblib"
LOCALES = {"127.0.0.1", "::1", "localhost"}


@pytest.fixture(autouse=True)
def sin_red(monkeypatch):
    """En todas las pruebas, sin pedirla: buscar o abrir una conexión fuera de la máquina es un error.
    TestClient no usa la red (llama a la app en el mismo proceso), así que esto solo atrapa los descuidos."""
    buscar, conectar = socket.getaddrinfo, socket.socket.connect

    def buscar_solo_local(host, *args, **kwargs):
        if host not in LOCALES:
            raise RuntimeError(f"una prueba intentó salir a la red: {host}")
        return buscar(host, *args, **kwargs)

    def conectar_solo_local(self, direccion, *args, **kwargs):
        if isinstance(direccion, tuple) and direccion[0] not in LOCALES:
            raise RuntimeError(f"una prueba intentó salir a la red: {direccion[0]}")
        return conectar(self, direccion, *args, **kwargs)

    monkeypatch.setattr(socket, "getaddrinfo", buscar_solo_local)
    monkeypatch.setattr(socket.socket, "connect", conectar_solo_local)


@pytest.fixture(autouse=True)
def registro_intacto():
    """El arranque configura el registro de todo el proceso (capítulo 12), y pytest cambia la salida estándar en cada
    prueba: sin esto, la siguiente escribiría en una salida que ya se cerró."""
    raiz, acceso, alembic = (logging.getLogger(n) for n in (None, "uvicorn.access", "alembic"))
    antes = raiz.level, raiz.handlers[:], acceso.filters[:], alembic.level
    yield
    raiz.setLevel(antes[0])
    raiz.handlers[:] = [m for m in raiz.handlers if m in antes[1] or type(m).__name__ == "LogCaptureHandler"]
    acceso.filters[:] = antes[2]
    alembic.setLevel(antes[3])


class FuenteContada(FuenteMuestra):
    """La muestra de noviembre, anotando cada rango que se le pide."""

    def __init__(self, ruta):
        super().__init__(ruta)
        self.pedidos: list[tuple[date, date]] = []

    def pedir(self, desde, hasta):
        self.pedidos.append((desde, hasta))
        return super().pedir(desde, hasta)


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


@pytest.fixture(scope="session")
def modelo() -> Modelo:
    """El modelo que se sirve, cargado una vez para toda la sesión de pruebas, como en el servicio."""
    return cargar(ARTEFACTO)


@pytest.fixture
def cliente(sustituir, motor_de_prueba, modelo):
    sustituir(get_settings, Settings(_env_file=None))  # las pruebas no leen el .env de quien las corre
    sustituir(get_fuente, FuenteMuestra(NOVIEMBRE))
    sustituir(hoy, date(2026, 11, 30))
    sustituir(get_modelo, modelo)  # sin lifespan nadie lo carga (capítulo 13)

    def db_de_prueba():
        with Session(motor_de_prueba) as sesion:
            yield sesion

    modulo.app.dependency_overrides[get_db] = db_de_prueba
    return TestClient(modulo.app)  # sin «with»: no corre el lifespan, que exigiría una base migrada


@pytest.fixture
def fuente_contada(cliente, sustituir):
    """Pide «cliente» para crearse después: si no, cliente volvería a poner la muestra sin contar."""
    fuente = FuenteContada(NOVIEMBRE)
    sustituir(get_fuente, fuente)
    return fuente


class FuenteCaida(FuenteTRM):
    """La fuente cuando datos.gov.co no responde."""

    def pedir(self, desde, hasta):
        raise requests.ConnectionError("sin red")


@pytest.fixture
def fuente_caida(cliente, sustituir):
    """Como fuente_contada: se crea después de cliente para que su sustitución sea la que queda."""
    sustituir(get_fuente, FuenteCaida())


@pytest.fixture
def base_migrada(tmp_path, monkeypatch):
    """Una base vacía llevada a la última revisión con DATABASE_URL, como en Render. Es un archivo temporal de SQLite,
    o la base de URL_PRUEBAS: la CI pone ahí un PostgreSQL (capítulo 12). Al terminar se deshace todo, así que esa
    base tiene que ser local: con la de producción, borraría las tablas."""
    url = os.environ.get("URL_PRUEBAS") or f"sqlite:///{tmp_path / 'migrada.db'}"
    if make_url(url).host not in (None, *LOCALES):
        pytest.fail("URL_PRUEBAS tiene que ser una base local: estas pruebas borran las tablas")
    monkeypatch.setenv("DATABASE_URL", url)  # gana a cualquier .env que haya en la raíz
    monkeypatch.chdir(RAIZ)
    command.upgrade(ConfigAlembic(str(RAIZ / "alembic.ini")), "head")
    motor = create_engine(url)
    yield motor
    command.downgrade(ConfigAlembic(str(RAIZ / "alembic.ini")), "base")
    motor.dispose()
