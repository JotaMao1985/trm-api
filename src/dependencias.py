"""Lo que las rutas reciben en vez de crear (capítulo 8).

Cada función de aquí es una dependencia: una ruta la declara con Depends (a través de los alias Annotated de
abajo) y FastAPI la llama antes que a la ruta. Dentro de una petición, cada dependencia se llama una sola vez
aunque la pidan varias. En las pruebas se cambian con app.dependency_overrides (tests/conftest.py).
"""
from collections.abc import Iterator
from datetime import date
from functools import lru_cache
from typing import Annotated

import pydantic
import requests
from fastapi import Depends, HTTPException, Query

from config import Settings
from fuentes import FuenteDatosGov, FuenteTRM, construir_serie
from modelos import RangoFechas
from serie import SerieTRM


@lru_cache
def get_settings() -> Settings:
    """La configuración se lee y se valida una vez por proceso; las peticiones siguientes reciben el mismo objeto."""
    return Settings()


Config = Annotated[Settings, Depends(get_settings)]


def get_fuente(config: Config) -> Iterator[FuenteTRM]:
    """La fuente real, con su propia sesión HTTP: se abre antes de la ruta y se cierra cuando la petición termina."""
    sesion = requests.Session()
    token = config.token_socrata.get_secret_value() if config.token_socrata else None
    try:
        yield FuenteDatosGov(url=str(config.url_fuente), token=token, timeout=config.timeout_s, sesion=sesion)
    finally:
        sesion.close()


Fuente = Annotated[FuenteTRM, Depends(get_fuente)]


def hoy() -> date:
    return date.today()


Hoy = Annotated[date, Depends(hoy)]


def serie_o_502(fuente: FuenteTRM, desde: date, hasta: date) -> SerieTRM:
    """Si falla la fuente, la culpa no es del cliente: 502, no 422 ni 500."""
    try:
        return construir_serie(fuente, desde, hasta)
    except requests.RequestException as e:
        raise HTTPException(status_code=502, detail=f"la fuente de la TRM no respondió: {type(e).__name__}")
    except pydantic.ValidationError as e:
        raise HTTPException(status_code=502, detail=f"la fuente de la TRM mandó {e.error_count()} dato(s) inválido(s)")


def serie_del_rango(rango: Annotated[RangoFechas, Query()], fuente: Fuente) -> SerieTRM:
    """Parámetros comunes: el rango de la consulta y la serie que le corresponde (o un 502), para varias rutas."""
    return serie_o_502(fuente, rango.desde, rango.hasta)


SerieDelRango = Annotated[SerieTRM, Depends(serie_del_rango)]
