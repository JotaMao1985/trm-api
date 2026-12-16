"""La primera capa de la reproducibilidad (capítulos 10 y 11): lo instalado es lo fijado.

Si alguien actualiza un paquete en su entorno, estas pruebas lo dicen antes de que aparezca una diferencia rara. Desde
el capítulo 11 las versiones están en tres archivos, y la última prueba comprueba que no se contradigan.
"""
import pathlib
import re
import sys
from importlib.metadata import version

import pytest

RAIZ = pathlib.Path(__file__).parent.parent


def fijados(archivo: str) -> dict[str, str]:
    """Las líneas paquete==versión de un archivo de requisitos; el resto (comentarios, -r, hashes) no cuenta.
    De «psycopg[binary]==3.3.10» queda psycopg: el extra elige qué más se instala, no la versión."""
    linea = r"^([A-Za-z0-9_.-]+)(?:\[[^\]]*\])?==([^\s;]+)"
    return dict(re.findall(linea, (RAIZ / archivo).read_text(encoding="utf-8"), re.MULTILINE))


SERVICIO, HERRAMIENTAS = fijados("requirements.txt"), fijados("requirements-dev.txt")


def test_python_del_curso():
    assert sys.version_info[:2] == (3, 14)


@pytest.mark.parametrize(("paquete", "fijada"), [*SERVICIO.items(), *HERRAMIENTAS.items()], ids=[*SERVICIO, *HERRAMIENTAS])
def test_lo_instalado_es_lo_fijado(paquete, fijada):
    assert version(paquete) == fijada


def test_el_lock_se_regenero():
    """Quien cambia requirements.txt y olvida regenerar requirements.lock instala otra cosa en la imagen."""
    assert SERVICIO.items() <= fijados("requirements.lock").items()
