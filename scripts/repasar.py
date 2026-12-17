"""Pide una predicción por semana sobre días que ya pasaron, y después la evaluación (capítulo 13).

Desde la raíz, con el servicio arriba:  python scripts/repasar.py http://127.0.0.1:8000 2025-12-30 2026-12-08
Solo cuentan los cortes que el modelo no vio: en volatilidad-1, desde el 2025-12-30 (lo dice su ficha).
"""
import json
import sys
import urllib.request


def pedir(url: str, cuerpo: dict | None = None):
    datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
    peticion = urllib.request.Request(url, data=datos, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(peticion, timeout=90) as r:  # 90 s: en el plan gratuito puede estar suspendido
        return json.load(r)


if __name__ == "__main__":
    base, desde, hasta = sys.argv[1:4]
    cortes = [o["desde"] for o in pedir(f"{base}/trm?desde={desde}&hasta={hasta}") if o["desde"] >= desde][::5]
    for corte in cortes:
        p = pedir(f"{base}/predict", {"corte": corte})
        print(f"{p['corte']}  modelo {p['volatilidad']:.2f} %  último mes {p['referencia']:.2f} %")
    print(json.dumps(pedir(f"{base}/predicciones/evaluacion"), indent=2))
