"""Entrena el modelo de volatilidad del capítulo 13 y lo guarda con su ficha.

Desde la raíz:  python train.py
Con otros datos, otra versión:  python train.py --hasta 2026-06-30 --version volatilidad-2
"""
import argparse
import hashlib
import json
import pathlib
import platform
import sys
from datetime import UTC, date, datetime

import joblib
import sklearn
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error
from sklearn.model_selection import TimeSeriesSplit

RAIZ = pathlib.Path(__file__).parent
sys.path.insert(0, str(RAIZ / "src"))
from modelos import ObservacionTRM  # noqa: E402
from serie import SerieTRM  # noqa: E402
from volatilidad import HORIZONTE, NOMBRES, VENTANAS, variables, vol  # noqa: E402

DATOS = RAIZ / "tests/datos/trm_historia.json"
DESDE = date(1999, 9, 27)  # la banda cambiaria terminó el sábado 25: antes, la tasa se movía con otras reglas
HASTA = date(2025, 12, 31)  # 2026 queda en reserva: el modelo no lo ve, y sirve para ver cómo le va
REFERENCIAS = {"ultima_semana": 0, "ultimo_mes": 1}  # pronosticar sin modelo: repetir una de las variables


def leer(desde: date = DESDE) -> SerieTRM:
    return SerieTRM([o for o in map(ObservacionTRM.model_validate, json.loads(DATOS.read_bytes())) if o.desde >= desde])


def tabla(serie: SerieTRM, paso: int = HORIZONTE) -> tuple[list[list[float]], list[float], list[int]]:
    """Una fila por corte: las variables hasta ese día y lo que se movió en las cinco observaciones siguientes.
    Con paso = HORIZONTE, lo que predice una fila no se solapa con lo que predice otra."""
    r = serie.rendimientos(logaritmicos=True)  # r[t - 1] lleva de la observación t - 1 a la t
    cortes = list(range(max(VENTANAS), len(r) - HORIZONTE + 1, paso))
    return [variables(r[:t]) for t in cortes], [vol(r[t:t + HORIZONTE]) for t in cortes], cortes


def errores(modelo: LinearRegression, X: list[list[float]], y: list[float]) -> dict[str, float]:
    """El error absoluto medio del modelo y el de cada referencia, sobre las mismas filas."""
    e = {"modelo": mean_absolute_error(y, modelo.predict(X))}
    e |= {nombre: mean_absolute_error(y, [x[i] for x in X]) for nombre, i in REFERENCIAS.items()}
    return {k: round(float(v), 4) for k, v in e.items()}


def entrenar(hasta: date, version: str, salida: pathlib.Path) -> dict:
    completa = leer()
    obs = list(completa)
    X, y, cortes = tabla(completa)
    # una fila entra si la última observación que usa, la de su respuesta, no es posterior al límite
    n = sum(obs[t + HORIZONTE].desde <= hasta for t in cortes)
    pliegues = [errores(LinearRegression().fit(X[:a[-1] + 1], y[:a[-1] + 1]), X[b[0]:b[-1] + 1], y[b[0]:b[-1] + 1])
                for a, b in TimeSeriesSplit(n_splits=5).split(X[:n])]
    modelo = LinearRegression().fit(X[:n], y[:n])
    salida.mkdir(exist_ok=True)
    archivo = salida / f"{version}.joblib"
    joblib.dump(modelo, archivo)
    ficha = {
        "version": version,
        "entrenado_en": datetime.now(UTC).isoformat(timespec="seconds"),
        "python": platform.python_version(),
        "scikit_learn": sklearn.__version__,
        "datos": {"archivo": DATOS.name, "sha256": hashlib.sha256(DATOS.read_bytes()).hexdigest(),
                  "desde": str(obs[0].desde), "hasta": str(obs[cortes[n - 1] + HORIZONTE].desde), "semanas": n},
        "variables": NOMBRES,
        "intercepto": float(modelo.intercept_),
        "coeficientes": modelo.coef_.tolist(),
        "validacion": pliegues,
        "reserva": {"semanas": len(y) - n, **errores(modelo, X[n:], y[n:])} if n < len(y) else None,
        "prueba": {"entrada": X[n - 1], "salida": float(modelo.predict([X[n - 1]])[0])},
        "sha256": hashlib.sha256(archivo.read_bytes()).hexdigest(),
    }
    archivo.with_suffix(".json").write_text(json.dumps(ficha, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return ficha


def main() -> None:
    p = argparse.ArgumentParser(description="Entrena el modelo de volatilidad y lo guarda con su ficha.")
    p.add_argument("--hasta", type=date.fromisoformat, default=HASTA)
    p.add_argument("--version", default="volatilidad-1")
    a = p.parse_args()
    f = entrenar(a.hasta, a.version, RAIZ / "artefactos")
    print(f"{f['version']}: {f['datos']['semanas']} semanas, con observaciones del {f['datos']['desde']} al {f['datos']['hasta']}")
    print(f"{'error absoluto medio':22s}{'modelo':>10s}{'último mes':>12s}{'última semana':>15s}")
    filas = [(f"validación {i}", v) for i, v in enumerate(f["validacion"], 1)]
    filas.append(("media", {k: sum(v[k] for v in f["validacion"]) / 5 for k in f["validacion"][0]}))
    if f["reserva"]:
        filas.append((f"reserva ({f['reserva']['semanas']} sem.)", f["reserva"]))
    for nombre, v in filas:
        print(f"{nombre:22s}{v['modelo']:10.3f}{v['ultimo_mes']:12.3f}{v['ultima_semana']:15.3f}")


if __name__ == "__main__":
    main()
