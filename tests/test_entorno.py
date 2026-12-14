"""La primera capa de la reproducibilidad (capítulo 10): lo instalado es lo que fija requirements.txt.

Si alguien actualiza un paquete en su entorno, estas pruebas lo dicen antes de que aparezca una diferencia rara.
"""
import pathlib
import sys
from importlib.metadata import version

import pytest

REQUISITOS = pathlib.Path(__file__).parent.parent / "requirements.txt"
FIJADOS = [linea.split("==") for linea in REQUISITOS.read_text(encoding="utf-8").split() if "==" in linea]


def test_python_del_curso():
    assert sys.version_info[:2] == (3, 14)


@pytest.mark.parametrize(("paquete", "fijada"), FIJADOS, ids=[p for p, _ in FIJADOS])
def test_lo_instalado_es_lo_fijado(paquete, fijada):
    assert version(paquete) == fijada
