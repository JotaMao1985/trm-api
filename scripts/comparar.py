"""¿Responden igual dos servicios? (capítulo 11). Las mismas peticiones contra los dos, y qué difiere.

Los dos deben empezar con la base vacía: la segunda petición crea una exposición, y las siguientes la usan.
Uso, desde la raíz:  python scripts/comparar.py http://127.0.0.1:8001 http://127.0.0.1:8000
"""
import json
import sys
import urllib.error
import urllib.request

CAFE = {"nombre": "café", "monto_usd": 50000}
PETICIONES = [
    ("GET", "/health", None),
    ("POST", "/exposiciones", CAFE),
    ("POST", "/exposiciones", CAFE),  # el nombre repetido: 409 en los dos
    ("GET", "/exposiciones/1/var?desde=2026-01-05&hasta=2026-11-27", None),
    ("GET", "/exposiciones/1/var?desde=2026-11-03&hasta=2026-11-27", None),  # pocas observaciones: 422
    ("GET", "/trm/rendimientos?desde=2026-11-03&hasta=2026-11-27", None),
    ("GET", "/trm?desde=2026-11-07&hasta=2026-11-03", None),  # el rango al revés: 422
    ("GET", "/exposiciones/99", None),
    ("GET", "/trm/ultima", None),  # la única que depende del día
]


def pedir(base: str, metodo: str, ruta: str, cuerpo: dict | None) -> tuple[int, object]:
    """El código y el cuerpo de la respuesta: un 4xx también es una respuesta que se compara."""
    datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
    peticion = urllib.request.Request(base + ruta, data=datos, method=metodo, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(peticion, timeout=30) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)


if __name__ == "__main__":
    a, b = sys.argv[1:3]
    distintas = 0
    for metodo, ruta, cuerpo in PETICIONES:
        en_a, en_b = pedir(a, metodo, ruta, cuerpo), pedir(b, metodo, ruta, cuerpo)
        distintas += en_a != en_b
        print("igual   " if en_a == en_b else "DISTINTA", en_a[0], en_b[0], metodo, ruta)
        if en_a != en_b:
            print("    a:", str(en_a[1])[:200])
            print("    b:", str(en_b[1])[:200])
    print(distintas, "distintas de", len(PETICIONES))
    sys.exit(1 if distintas else 0)
