"""La fuente de datos: la TRM en datos.gov.co (conjunto 32sa-8pi3, CC BY-SA 4.0).

Desde el capítulo 4 la conversión de cada fila la hace el modelo (modelos.py).
"""
from datetime import date

import requests

URL_TRM = "https://www.datos.gov.co/resource/32sa-8pi3.json"


def pedir_trm(
    desde: date,
    hasta: date,
    timeout: float = 10.0,
    url: str = URL_TRM,
    token: str | None = None,
    sesion: requests.Session | None = None,
) -> list[dict]:
    """Filas de la TRM vigentes algún día entre `desde` y `hasta`, tal como llegan (texto).

    Desde el capítulo 8 la URL, el token de Socrata y la sesión HTTP llegan de la configuración.
    """
    params = {
        "$where": f"vigenciahasta >= '{desde.isoformat()}' AND vigenciadesde <= '{hasta.isoformat()}'",
        "$order": "vigenciadesde",
    }
    cabeceras = {"Accept": "application/json"} | ({"X-App-Token": token} if token else {})
    cliente = sesion if sesion is not None else requests
    respuesta = cliente.get(url, params=params, headers=cabeceras, timeout=timeout)
    respuesta.raise_for_status()  # 4xx o 5xx: requests.HTTPError, nunca una lista vacía
    return respuesta.json()
