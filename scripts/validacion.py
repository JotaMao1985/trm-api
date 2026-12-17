"""Cómo se eligió el modelo del capítulo 13, y cuánto se puede creer. Desde la raíz:  python scripts/validacion.py

1. La misma comparación, con la partición al azar y en orden: cambia qué modelo parece mejor.
2. Cada año, con un modelo entrenado solo con los anteriores, frente a repetir el último mes.
"""
import pathlib
import sys

import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import KFold, TimeSeriesSplit, cross_val_score

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
from train import leer, tabla  # noqa: E402

serie = leer()
fechas = [o.desde for o in serie]
MODELOS = {"lineal": LinearRegression(), "bosque": RandomForestRegressor(200, random_state=0, n_jobs=-1)}


def error(modelo, X, y, particion) -> float:
    return -cross_val_score(modelo, X, y, cv=particion, scoring="neg_mean_absolute_error").mean()


print("error absoluto medio        " + "".join(f"{m:>9s}" for m in MODELOS))
for paso, filas in ((1, "una fila por observación"), (5, "una fila por semana")):
    X, y, _ = tabla(serie, paso)
    particiones = {"al azar": KFold(5, shuffle=True, random_state=0), "en orden": TimeSeriesSplit(5, gap=4 if paso == 1 else 0)}
    print(filas)
    for nombre, particion in particiones.items():
        print(f"  {nombre:26s}" + "".join(f"{error(m, X, y, particion):9.3f}" for m in MODELOS.values()))

# Las semanas pueden empezar en cualquiera de cinco observaciones: se promedian las cinco maneras de cortarlas.
X, y, cortes = (np.array(v) for v in tabla(serie, paso=1))
ano = np.array([fechas[t].year for t in cortes])
fin = np.array([fechas[t + 5].year for t in cortes])  # el año de la última observación que usa cada fila
print("\naño    modelo  último mes")
gana = []
for a in range(2005, 2027):
    antes, este = fin < a, ano == a
    e = np.abs(LinearRegression().fit(X[antes], y[antes]).predict(X[este]) - y[este]).mean()
    r = np.abs(X[este, 1] - y[este]).mean()
    gana.append(e < r)
    print(f"{a}{e:10.3f}{r:12.3f}{'' if e < r else '   gana la referencia'}")
print(f"el modelo gana en {sum(gana)} de {len(gana)} años")
