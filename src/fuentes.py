"""Fuentes de la TRM intercambiables: la API real y la muestra congelada."""
import json
import pathlib
from abc import ABC, abstractmethod
from datetime import date

import requests

import fuente
from modelos import ObservacionTRM
from serie import SerieTRM


class FuenteTRM(ABC):
    """Lo que toda fuente de la TRM sabe hacer: dar las filas vigentes entre dos fechas."""

    @abstractmethod
    def pedir(self, desde: date, hasta: date) -> list[dict]:
        """Filas tal como llegan de la API (texto)."""


class FuenteDatosGov(FuenteTRM):
    """La API de datos.gov.co (capítulo 2); la URL, el token y la sesión, desde el capítulo 8."""

    def __init__(
        self,
        url: str = fuente.URL_TRM,
        token: str | None = None,
        timeout: float = 10.0,
        sesion: requests.Session | None = None,
    ) -> None:
        self.url, self.token, self.timeout, self.sesion = url, token, timeout, sesion

    def pedir(self, desde: date, hasta: date) -> list[dict]:
        return fuente.pedir_trm(desde, hasta, timeout=self.timeout, url=self.url, token=self.token, sesion=self.sesion)


class FuenteMuestra(FuenteTRM):
    """Una respuesta guardada en un archivo: para clase sin conexión y para las pruebas."""

    def __init__(self, ruta: str | pathlib.Path) -> None:
        self.ruta = pathlib.Path(ruta)

    def pedir(self, desde: date, hasta: date) -> list[dict]:
        filas = json.loads(self.ruta.read_text(encoding="utf-8"))
        return [f for f in filas
                if f["vigenciahasta"][:10] >= desde.isoformat() and f["vigenciadesde"][:10] <= hasta.isoformat()]


def construir_serie(origen, desde: date, hasta: date) -> SerieTRM:
    """Pide las filas a cualquier objeto que tenga .pedir(desde, hasta) y arma la serie.

    Cada fila cruda se valida con el modelo: un dato malo lanza pydantic.ValidationError.
    """
    return SerieTRM([ObservacionTRM.model_validate(f) for f in origen.pedir(desde, hasta)])
