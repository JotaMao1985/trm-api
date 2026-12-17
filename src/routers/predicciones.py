"""Lo que el modelo espera para las próximas cinco observaciones, y cómo le ha ido (capítulo 13).

Cada predicción queda en registro_prediccion, con lo que entró y la versión que respondió. Sin eso no hay forma de saber
después si el modelo acertó.
"""
import statistics
from datetime import date, timedelta

from fastapi import APIRouter
from sqlalchemy import select

from db.tablas import RegistroPrediccion
from dependencias import BaseDeDatos, Fuente, Hoy, ModeloServido, serie_o_502
from modelos import Evaluacion, PeticionPrediccion, Prediccion
from registros import cronometrada
from servicio import FALLA_FUENTE, RECHAZOS, rechazar
from volatilidad import HORIZONTE, NOMBRES, VENTANAS, variables, vol

router = APIRouter(tags=["predicciones"])

DIAS_DE_HISTORIA = 130  # de sobra para 67 observaciones, que son unos 100 días con fines de semana y festivos
MINIMO_SEMANAS = 20  # con menos, el error estándar mismo es poco fiable


@router.post("/predict", status_code=201, responses=FALLA_FUENTE | RECHAZOS)
@cronometrada
def predecir(peticion: PeticionPrediccion, modelo: ModeloServido, fuente: Fuente, dia: Hoy, db: BaseDeDatos) -> Prediccion:
    """Predice cuánto se moverá la TRM en las cinco observaciones siguientes al corte, y guarda la predicción."""
    corte = peticion.corte or dia
    if corte > dia:
        rechazar(("body", "corte"), corte, "corte_futuro", f"el {corte} todavía no llega")
    serie = serie_o_502(fuente, corte - timedelta(days=DIAS_DE_HISTORIA), corte)
    rendimientos = serie.rendimientos(logaritmicos=True)
    if len(rendimientos) < max(VENTANAS):
        rechazar(("body", "corte"), corte, "pocas_observaciones",
                 f"se necesitan {max(VENTANAS)} rendimientos hasta el {corte}; hay {len(rendimientos)}", n=len(rendimientos))
    if huecos := serie.huecos():
        rechazar(("body", "corte"), corte, "hueco_en_la_serie",
                 f"falta la TRM entre el {huecos[0][0].hasta} y el {huecos[0][1].desde}", n=len(huecos))
    x = variables(rendimientos)
    ultima = list(serie)[-1].desde
    salida = {"volatilidad": modelo.predecir(x), "referencia": x[NOMBRES.index("vol_22")]}
    fila = RegistroPrediccion(version_modelo=modelo.version, salida=salida,
                              entrada={"corte": ultima.isoformat(), **dict(zip(NOMBRES, x))})
    db.add(fila)
    db.commit()
    return Prediccion(id=fila.id, version_modelo=modelo.version, corte=ultima, **salida)


@router.get("/predicciones/evaluacion", responses=FALLA_FUENTE)
def evaluar(modelo: ModeloServido, fuente: Fuente, dia: Hoy, db: BaseDeDatos) -> Evaluacion:
    """Compara lo que esta versión predijo con lo que pasó, y con lo que habría dicho la referencia."""
    filas = db.scalars(select(RegistroPrediccion).where(RegistroPrediccion.version_modelo == modelo.version))
    por_corte = {date.fromisoformat(f.entrada["corte"]): f.salida for f in filas}  # repetir una petición no cuenta doble
    nuevas = sorted(c for c in por_corte if c >= modelo.visto_hasta)  # en las demás, el modelo ya vio la respuesta
    errores: list[tuple[float, float]] = []
    en_espera, libre = 0, 0
    if nuevas:
        serie = serie_o_502(fuente, nuevas[0], dia)
        rendimientos = serie.rendimientos(logaritmicos=True)
        posicion = {o.desde: i for i, o in enumerate(serie)}
        for corte in nuevas:
            i = posicion.get(corte)
            if i is None:  # la fuente ya no trae esa observación: no hay con qué comparar
                continue
            if i + HORIZONTE > len(rendimientos):
                en_espera += 1
            elif i >= libre:  # la anterior ya cubrió hasta «libre»: dos que se solapan cuentan casi lo mismo
                real = vol(rendimientos[i:i + HORIZONTE])
                salida = por_corte[corte]
                errores.append((abs(salida["volatilidad"] - real), abs(salida["referencia"] - real)))
                libre = i + HORIZONTE
    evaluacion = Evaluacion(version_modelo=modelo.version, evaluadas=len(errores), en_espera=en_espera)
    if errores:
        ventajas = [de_la_referencia - del_modelo for del_modelo, de_la_referencia in errores]
        evaluacion.error_modelo = statistics.fmean(e[0] for e in errores)
        evaluacion.error_referencia = statistics.fmean(e[1] for e in errores)
        evaluacion.ventaja = statistics.fmean(ventajas)
        if len(errores) >= MINIMO_SEMANAS:
            evaluacion.error_estandar = statistics.stdev(ventajas) / len(ventajas) ** 0.5
            if abs(evaluacion.ventaja) > 2 * evaluacion.error_estandar:
                evaluacion.conclusion = "aporta" if evaluacion.ventaja > 0 else "no_aporta"
    return evaluacion
