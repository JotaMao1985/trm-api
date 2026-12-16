"""Lo que el servicio escribe (capítulo 12): un formato, en UTC, sin los sondeos que salen bien."""
import logging
import re

import pytest
from pydantic import ValidationError

from config import Settings
from registros import EnUTC, SinSondeos, configurar


def acceso(ruta: str, codigo: int) -> None:
    """Una línea como las que escribe uvicorn por cada petición."""
    logging.getLogger("uvicorn.access").info('%s - "%s %s HTTP/%s" %d', "10.0.0.1:5000", "GET", ruta, "1.1", codigo)


def test_una_linea_por_evento_en_utc(capsys):
    configurar("INFO")
    logging.getLogger("trm_api.rechazos").warning("un rechazo")
    [linea] = capsys.readouterr().out.splitlines()
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ WARNING trm_api\.rechazos \| un rechazo", linea)


def test_la_hora_es_utc():
    evento = logging.makeLogRecord({"created": 0})  # el 1 de enero de 1970 a las 00:00 UTC; en Colombia era 31 de diciembre
    assert EnUTC().formatTime(evento, "%Y-%m-%d %H:%M") == "1970-01-01 00:00"


def test_los_sondeos_que_salen_bien_no_se_escriben(capsys):
    configurar("INFO")
    acceso("/health", 200)
    acceso("/health", 500)
    acceso("/trm/ultima", 200)
    lineas = capsys.readouterr().out.splitlines()
    assert len(lineas) == 2
    assert lineas[0].endswith('"GET /health HTTP/1.1" 500')
    assert lineas[1].endswith('"GET /trm/ultima HTTP/1.1" 200')


def test_el_filtro_deja_pasar_lo_que_no_es_de_acceso():
    assert SinSondeos().filter(logging.makeLogRecord({"msg": "hola"}))


def test_un_nivel_mal_escrito_no_deja_arrancar():
    with pytest.raises(ValidationError, match="nivel_log"):
        Settings(_env_file=None, nivel_log="WARNIGN")
