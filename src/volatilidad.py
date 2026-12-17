"""El modelo del capítulo 13: cuánto se moverá la TRM en las próximas cinco observaciones, según lo que ya se movió.

train.py y el servicio calculan las variables con las mismas funciones. Si cada uno tuviera las suyas, el modelo podría
recibir en producción algo distinto de lo que vio al entrenarse, sin que nada fallara.
"""
import hashlib
import io
import json
import math
import pathlib
import warnings
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any

import joblib
from sklearn.exceptions import InconsistentVersionWarning

from registros import cronometrada

VENTANAS = (5, 22, 66)  # observaciones: cerca de una semana, un mes y un trimestre
NOMBRES = [f"vol_{v}" for v in VENTANAS]
HORIZONTE = 5  # observaciones que se predicen


def vol(rendimientos: Sequence[float]) -> float:
    """Cuánto se mueve la serie, en % por observación: la raíz de la media de los cuadrados. No resta la media, que con
    cinco datos es casi todo ruido."""
    return 100 * math.sqrt(math.fsum(r * r for r in rendimientos) / len(rendimientos))


def variables(rendimientos: Sequence[float]) -> list[float]:
    """Las tres volatilidades que terminan en el último rendimiento: solo miran hacia atrás."""
    if len(rendimientos) < max(VENTANAS):
        raise ValueError(f"se necesitan {max(VENTANAS)} rendimientos; hay {len(rendimientos)}")
    return [vol(rendimientos[-v:]) for v in VENTANAS]


class ModeloInservible(RuntimeError):
    """El archivo no es el que se entrenó, o aquí no responde lo mismo."""


@dataclass(frozen=True)
class Modelo:
    estimador: Any
    ficha: dict[str, Any]

    @property
    def version(self) -> str:
        return str(self.ficha["version"])

    @property
    def visto_hasta(self) -> date:
        """La última observación que usó el entrenamiento. Lo que pasó hasta ahí no sirve para evaluarlo."""
        return date.fromisoformat(self.ficha["datos"]["hasta"])

    @cronometrada
    def predecir(self, x: list[float]) -> float:
        return float(self.estimador.predict([x])[0])


def cargar(ruta: pathlib.Path) -> Modelo:
    """Lee el modelo y su ficha, y solo lo entrega si pasa tres comprobaciones."""
    ficha = json.loads(ruta.with_suffix(".json").read_text(encoding="utf-8"))
    contenido = ruta.read_bytes()
    # 1. El archivo es el de la ficha. Va antes de leerlo con joblib, porque leerlo ya puede ejecutar código.
    if hashlib.sha256(contenido).hexdigest() != ficha["sha256"]:
        raise ModeloInservible(f"{ruta.name} no es el archivo que describe su ficha")
    # 2. Lo guardó esta misma versión de scikit-learn: con otra, la biblioteca solo avisa.
    with warnings.catch_warnings():
        warnings.simplefilter("error", InconsistentVersionWarning)
        try:
            modelo = Modelo(joblib.load(io.BytesIO(contenido)), ficha)
        except InconsistentVersionWarning as e:
            raise ModeloInservible(f"{ruta.name} se guardó con scikit-learn {e.original_sklearn_version}, "
                                   f"y aquí está la {e.current_sklearn_version}") from e
    # 3. A la misma pregunta responde lo mismo que al entrenarse.
    prueba = ficha["prueba"]
    if not math.isclose(modelo.predecir(prueba["entrada"]), prueba["salida"], rel_tol=1e-9):
        raise ModeloInservible(f"{ruta.name} no responde lo mismo que al entrenarse")
    return modelo
