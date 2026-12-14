"""Mutaciones a mano (capítulo 10): ¿detectan errores las pruebas?

Cada mutación cambia una sola línea del código, como lo haría un error real; si la suite sigue en verde, el mutante
«vive» y ninguna prueba mira eso. Después de cada corrida el archivo vuelve a como estaba, aunque algo falle.

Uso, desde la raíz:  python scripts/mutantes.py
"""
import pathlib
import subprocess
import sys

RAIZ = pathlib.Path(__file__).parent.parent

# (archivo, texto original, texto mutado, qué error imita)
MUTANTES = [
    ("src/routers/exposiciones.py", "np.quantile(serie.rendimientos(), 1 - nivel)",
     "np.quantile(serie.rendimientos(), nivel)", "el cuantil del otro lado"),
    ("src/routers/exposiciones.py", "round(-cuantil * exposicion", "round(cuantil * exposicion", "el signo del VaR"),
    ("src/routers/exposiciones.py", "trm.valor, 2)", "trm.valor, 0)", "el VaR redondeado a pesos"),
    ("src/routers/exposiciones.py", "trm = observaciones[-1]", "trm = observaciones[0]", "la TRM de apertura en vez de la de cierre"),
    ("src/routers/exposiciones.py", '"n_rendimientos": max(len(observaciones) - 1, 0)',
     '"n_rendimientos": len(observaciones)', "un rendimiento de más"),
    ("src/serie.py", "return [b / a - 1 for a, b in zip(v, v[1:])]",
     "return [a / b - 1 for a, b in zip(v, v[1:])]", "el rendimiento invertido"),
    ("src/serie.py", "if (b.desde - a.hasta).days != 1]", "if (b.desde - a.hasta).days > 2]", "los huecos de un día pasan"),
    ("src/serie.py", "statistics.stdev(r[i - ventana:i])", "statistics.pstdev(r[i - ventana:i])",
     "la desviación poblacional (n en vez de n - 1)"),
    ("src/serie.py", "dias = (a.hasta - a.desde).days + 1", "dias = (a.hasta - a.desde).days", "los días por rendimiento, uno menos"),
    ("src/serie.py", "(desde is None or o.hasta >= desde)", "(desde is None or o.hasta > desde)", "el corte deja fuera el borde"),
    ("src/modelos.py", "minimo = math.ceil(round(1 / (1 - self.nivel), 9))",
     "minimo = math.floor(round(1 / (1 - self.nivel), 9)) - 1", "el mínimo de la cola, uno por debajo"),
    ("src/db/cache.py", "if hasta < self.hoy and self._cubierto(desde, hasta):",
     "if hasta <= self.hoy and self._cubierto(desde, hasta):", "la caché sirve el día de hoy"),
    ("src/db/cache.py", "        if hasta < self.hoy:\n            self._guardar", "        if True:\n            self._guardar",
     "la caché guarda también lo que llega a hoy"),
    ("src/db/cache.py", "ConsultaFuente.desde <= desde, ConsultaFuente.hasta >= hasta",
     "ConsultaFuente.desde <= hasta, ConsultaFuente.hasta >= desde", "un rango que solo se solapa cuenta como cubierto"),
    ("src/db/cache.py", "        except pydantic.ValidationError:\n            return",
     "        except pydantic.ValidationError:\n            pass", "la caché guarda filas que no validan"),
]

# Un mutante equivalente no cambia nada que se pueda observar: ninguna prueba puede matarlo, y no falta ninguna.
# La caché nunca guarda un rango que llegue a hoy, así que servir «hasta hoy inclusive» da lo mismo.
EQUIVALENTES = {"la caché sirve el día de hoy"}


def correr_suite() -> subprocess.CompletedProcess:
    """-x: basta la primera prueba que falle para matar al mutante; -p no:cacheprovider: sin rastro en .pytest_cache."""
    return subprocess.run([sys.executable, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider"],
                          cwd=RAIZ, capture_output=True, text=True, timeout=600)


def main() -> int:
    vivos, equivalentes = [], []
    for archivo, original, mutado, que in MUTANTES:
        ruta = RAIZ / archivo
        texto = ruta.read_text(encoding="utf-8")
        if texto.count(original) != 1:
            raise SystemExit(f"{archivo}: el texto a mutar no aparece exactamente una vez: {original!r}")
        ruta.write_text(texto.replace(original, mutado), encoding="utf-8")
        try:
            r = correr_suite()
        finally:
            ruta.write_text(texto, encoding="utf-8")
        if r.returncode == 0 and que in EQUIVALENTES:
            equivalentes.append(que)
            print(f"vive   {que}  (equivalente)")
        elif r.returncode == 0:
            vivos.append(que)
            print(f"VIVE   {que}")
        else:
            prueba = next((linea.split(" - ")[0].removeprefix("FAILED ") for linea in r.stdout.splitlines()
                           if linea.startswith(("FAILED", "ERROR"))), "?")
            print(f"muere  {que}  ← {prueba}")
    muertos = len(MUTANTES) - len(vivos) - len(equivalentes)
    print(f"{muertos} de {len(MUTANTES)} mutantes mueren; {len(equivalentes)} equivalente; {len(vivos)} vivos")
    return 1 if vivos else 0


if __name__ == "__main__":
    sys.exit(main())
