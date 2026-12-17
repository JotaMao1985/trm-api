"""POST /predict y cómo le ha ido al modelo (capítulo 13)."""
import logging
from datetime import date

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from conftest import HISTORIA
from db.tablas import RegistroPrediccion
from dependencias import get_fuente, hoy
from fuentes import FuenteMuestra, construir_serie
from volatilidad import variables


@pytest.fixture
def historia(cliente, sustituir):
    """La historia completa como fuente, y hoy el 8 de diciembre de 2026, su última fecha."""
    sustituir(get_fuente, FuenteMuestra(HISTORIA))
    sustituir(hoy, date(2026, 12, 8))


def predecir(cliente, corte: str):
    return cliente.post("/predict", json={"corte": corte})


def test_predice_y_guarda(cliente, historia, motor_de_prueba, modelo):
    r = predecir(cliente, "2026-03-13")
    assert r.status_code == 201
    cuerpo = r.json()
    serie = construir_serie(FuenteMuestra(HISTORIA), date(2025, 6, 1), date(2026, 3, 13))
    x = variables(serie.rendimientos(logaritmicos=True))
    assert cuerpo == {"id": 1, "version_modelo": "volatilidad-1", "corte": "2026-03-13",
                      "volatilidad": pytest.approx(modelo.predecir(x)), "referencia": pytest.approx(x[1])}
    with Session(motor_de_prueba) as db:
        [fila] = db.scalars(select(RegistroPrediccion))
    assert fila.entrada == {"corte": "2026-03-13", "vol_5": x[0], "vol_22": x[1], "vol_66": x[2]}
    assert fila.salida == {"volatilidad": cuerpo["volatilidad"], "referencia": cuerpo["referencia"]}
    assert fila.creada_en is not None


def test_sin_corte_vale_hoy(cliente, historia):
    assert cliente.post("/predict", json={}).json()["corte"] == "2026-12-08"


def test_no_usa_nada_posterior_al_corte(cliente, sustituir):
    """La fuente anota lo que se le pide: hasta el corte, aunque hoy sea mucho después."""
    pedidos = []

    class Espia(FuenteMuestra):
        def pedir(self, desde, hasta):
            pedidos.append(hasta)
            return super().pedir(desde, hasta)

    sustituir(get_fuente, Espia(HISTORIA))
    sustituir(hoy, date(2026, 12, 8))
    assert predecir(cliente, "2020-03-20").status_code == 201
    assert pedidos == [date(2020, 3, 20)]


@pytest.mark.parametrize("cuerpo, regla", [
    ({"corte": "2026-12-09"}, "corte_futuro"),
    ({"corte": "1992-01-10"}, "pocas_observaciones"),
    ({"corte": "ayer"}, "date_from_datetime_parsing"),
    ({"fecha": "2026-03-13"}, "extra_forbidden"),
])
def test_rechazos(cliente, historia, motor_de_prueba, cuerpo, regla):
    r = cliente.post("/predict", json=cuerpo)
    assert r.status_code == 422
    assert [x["regla"] for x in r.json()["rechazos"]] == [regla]
    with Session(motor_de_prueba) as db:
        assert db.scalars(select(RegistroPrediccion)).all() == []  # lo rechazado no se guarda


def sin(fechas: set[str]) -> FuenteMuestra:
    """La historia sin algunas observaciones, como si la fuente las hubiera perdido."""
    class Incompleta(FuenteMuestra):
        def pedir(self, desde, hasta):
            return [f for f in super().pedir(desde, hasta) if f["vigenciadesde"][:10] not in fechas]
    return Incompleta(HISTORIA)


def test_con_un_hueco_no_predice(cliente, historia, sustituir):
    sustituir(get_fuente, sin({"2026-03-05"}))
    r = predecir(cliente, "2026-03-13")
    assert r.status_code == 422 and r.json()["rechazos"][0]["regla"] == "hueco_en_la_serie"


def test_si_la_fuente_no_responde_502(cliente, fuente_caida):
    assert cliente.post("/predict", json={}).status_code == 502


def test_sin_predicciones_no_hay_nada_que_evaluar(cliente, historia):
    assert cliente.get("/predicciones/evaluacion").json() == {
        "version_modelo": "volatilidad-1", "evaluadas": 0, "en_espera": 0,
        "error_modelo": None, "error_referencia": None, "ventaja": None, "error_estandar": None, "conclusion": "no_se_sabe"}


def test_que_cuenta_y_que_no(cliente, historia):
    for corte in ("2025-12-19",  # el modelo ya lo vio al entrenarse
                  "2026-03-13", "2026-03-13",  # repetida: una sola
                  "2026-03-17",  # se solapa con la anterior
                  "2026-12-04"):  # todavía no pasan cinco observaciones
        assert predecir(cliente, corte).status_code == 201
    e = cliente.get("/predicciones/evaluacion").json()
    assert (e["evaluadas"], e["en_espera"], e["error_estandar"], e["conclusion"]) == (1, 1, None, "no_se_sabe")


def test_el_error_es_el_de_la_cuenta_a_mano(cliente, historia):
    p = predecir(cliente, "2026-03-13").json()
    siguientes = construir_serie(FuenteMuestra(HISTORIA), date(2026, 3, 13), date(2026, 4, 30))
    r = siguientes.rendimientos(logaritmicos=True)[:5]
    real = 100 * (sum(x * x for x in r) / 5) ** 0.5
    e = cliente.get("/predicciones/evaluacion").json()
    assert e["error_modelo"] == pytest.approx(abs(p["volatilidad"] - real))
    assert e["error_referencia"] == pytest.approx(abs(p["referencia"] - real))


def test_repasar_2026_da_los_errores_de_la_ficha(cliente, historia, modelo):
    """La reserva que train.py apartó, predicha otra vez por el servicio, semana por semana: los mismos errores.
    Si el servicio calculara las variables de otra forma que el entrenamiento, aquí se vería."""
    serie = list(construir_serie(FuenteMuestra(HISTORIA), modelo.visto_hasta, date(2026, 12, 8)))
    for o in serie[:-5:5]:
        assert predecir(cliente, str(o.desde)).status_code == 201
    e = cliente.get("/predicciones/evaluacion").json()
    reserva = modelo.ficha["reserva"]
    assert e["evaluadas"] == reserva["semanas"]
    assert e["error_modelo"] == pytest.approx(reserva["modelo"], abs=1e-4)
    assert e["error_referencia"] == pytest.approx(reserva["ultimo_mes"], abs=1e-4)
    assert 0 < e["ventaja"] < 2 * e["error_estandar"] and e["conclusion"] == "no_se_sabe"  # un año no alcanza


@pytest.mark.parametrize("del_modelo, de_la_referencia, conclusion", [(0.0, 9.0, "aporta"), (9.0, 0.0, "no_aporta")])
def test_una_diferencia_clara_si_se_concluye(cliente, historia, motor_de_prueba, del_modelo, de_la_referencia, conclusion):
    """Veinte semanas con predicciones inventadas: una siempre lejos de lo que pasó, y la otra cerca."""
    serie = list(construir_serie(FuenteMuestra(HISTORIA), date(2026, 1, 5), date(2026, 12, 8)))
    with Session(motor_de_prueba) as db:
        for o in serie[:100:5]:
            db.add(RegistroPrediccion(version_modelo="volatilidad-1", entrada={"corte": str(o.desde)},
                                      salida={"volatilidad": del_modelo, "referencia": de_la_referencia}))
        db.commit()
    e = cliente.get("/predicciones/evaluacion").json()
    assert (e["evaluadas"], e["conclusion"]) == (20, conclusion)


def test_una_observacion_que_la_fuente_ya_no_trae(cliente, historia, sustituir):
    for corte in ("2026-03-13", "2026-05-15"):
        predecir(cliente, corte)
    sustituir(get_fuente, sin({"2026-05-15"}))
    assert cliente.get("/predicciones/evaluacion").json()["evaluadas"] == 1


def test_cada_prediccion_deja_su_duracion(cliente, historia, caplog):
    with caplog.at_level(logging.INFO, logger="trm_api.tiempos"):
        predecir(cliente, "2026-03-13")
    assert [r.getMessage().split()[0] for r in caplog.records if r.name == "trm_api.tiempos"] == ["Modelo.predecir", "predecir"]


def test_el_tablero_sale_del_mismo_servicio(cliente):
    r = cliente.get("/tablero/")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
    for ruta in ('"/predict"', '"/predicciones/evaluacion"'):
        assert ruta in r.text  # direcciones sin servidor: las del mismo origen
    assert "CC BY-SA 4.0" in r.text
