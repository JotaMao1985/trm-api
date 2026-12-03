"""La fuente de datos: la TRM en datos.gov.co (conjunto 32sa-8pi3, CC BY-SA 4.0)."""
import json
import math
from datetime import date

import requests

URL_TRM = "https://www.datos.gov.co/resource/32sa-8pi3.json"


def pedir_trm(desde: date, hasta: date, timeout: float = 10.0) -> list[dict]:
    """Filas de la TRM vigentes algún día entre `desde` y `hasta`, tal como llegan (texto)."""
    params = {
        "$where": f"vigenciahasta >= '{desde.isoformat()}' AND vigenciadesde <= '{hasta.isoformat()}'",
        "$order": "vigenciadesde",
    }
    respuesta = requests.get(URL_TRM, params=params, headers={"Accept": "application/json"}, timeout=timeout)
    respuesta.raise_for_status()  # 4xx o 5xx: requests.HTTPError, nunca una lista vacía
    return respuesta.json()


def a_registro(fila: dict) -> dict:
    """Convierte una fila de la API en un registro con tipos de Python, o lanza ValueError."""
    try:
        texto = fila["valor"]
        desde = date.fromisoformat(fila["vigenciadesde"][:10])
        hasta = date.fromisoformat(fila["vigenciahasta"][:10])
    except KeyError as falta:
        raise ValueError(f"falta el campo {falta}") from None
    except (TypeError, ValueError):
        raise ValueError(f"fecha no válida en {fila!r}") from None
    if not isinstance(texto, (str, int, float)) or isinstance(texto, bool):
        raise ValueError(f"valor no válido {texto!r}")
    try:
        valor = float(texto)
    except ValueError:
        raise ValueError(f"valor no numérico {texto!r}") from None
    if not math.isfinite(valor) or valor <= 0:
        raise ValueError(f"valor fuera de rango {texto!r}")
    if desde > hasta:
        raise ValueError(f"vigencia invertida: {desde} > {hasta}")
    return {"valor": valor, "desde": desde, "hasta": hasta}


def serializar(registros: list[dict]) -> str:
    """Registros a texto JSON. Las fechas viajan como texto ISO 8601."""
    return json.dumps(
        [{"valor": r["valor"], "desde": r["desde"].isoformat(), "hasta": r["hasta"].isoformat()} for r in registros],
        ensure_ascii=False,
    )


def deserializar(texto: str) -> list[dict]:
    """Texto JSON a registros, reconstruyendo las fechas."""
    return [
        {"valor": float(r["valor"]), "desde": date.fromisoformat(r["desde"]), "hasta": date.fromisoformat(r["hasta"])}
        for r in json.loads(texto)
    ]
