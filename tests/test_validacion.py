"""Las reglas del capítulo 7: rango estadístico, huecos, observaciones suficientes y el 422 propio."""
import json
import logging

import pytest

import servicio
from conftest import DATOS, ENERO_A_NOVIEMBRE
from fuentes import FuenteMuestra

EXPORTACION = {"nombre": "exportación de café", "monto_usd": 120000}
NOVIEMBRE = {"desde": "2026-11-01", "hasta": "2026-11-30"}
HISTORIA = DATOS / "trm_historia.json"


def muestra_cambiada(tmp_path, cambio):
    """Una copia de noviembre con una fila cambiada o quitada."""
    filas = json.loads((DATOS / "trm_2026_11.json").read_text(encoding="utf-8"))
    cambio(filas)
    ruta = tmp_path / "muestra.json"
    ruta.write_text(json.dumps(filas), encoding="utf-8")
    return FuenteMuestra(ruta)


def test_la_historia_no_tiene_saltos_ni_huecos(cliente, monkeypatch):
    monkeypatch.setattr(servicio, "fuente", FuenteMuestra(HISTORIA))
    r = cliente.get("/trm/revision", params={"desde": "1991-01-01", "hasta": "2026-12-31"})
    assert r.json() == {"n_observaciones": 8401, "umbral": 0.1, "sospechosas": [], "huecos": []}


def test_el_mayor_salto_de_la_historia(cliente, monkeypatch):
    """La referencia del umbral: 0,0593 el 2020-03-10."""
    monkeypatch.setattr(servicio, "UMBRAL_SALTO", 0.05)
    monkeypatch.setattr(servicio, "fuente", FuenteMuestra(HISTORIA))
    r = cliente.get("/trm/revision", params={"desde": "2020-03-01", "hasta": "2020-03-31"})
    mayor = max(r.json()["sospechosas"], key=lambda s: abs(s["log_rendimiento"]))
    assert mayor["observacion"]["desde"] == "2020-03-10" and mayor["log_rendimiento"] == 0.0593


def test_un_3235_sin_coma_se_marca_y_no_se_rechaza(cliente, monkeypatch, tmp_path):
    """El «3.235» del capítulo 4 entra como 3,235 pesos: es positivo, así que solo un rango estadístico lo ve."""
    def sin_coma(filas):
        filas[5]["valor"] = "3.235"
    monkeypatch.setattr(servicio, "fuente", muestra_cambiada(tmp_path, sin_coma))
    assert cliente.get("/trm", params=NOVIEMBRE).status_code == 200
    r = cliente.get("/trm/revision", params=NOVIEMBRE)
    saltos = [(s["observacion"]["valor"], s["log_rendimiento"]) for s in r.json()["sospechosas"]]
    assert saltos == [(3.235, -6.9086), (3297.07, 6.9268)]  # el dato malo produce dos saltos: el de entrada y el de salida


def test_un_hueco_impide_el_var(cliente, monkeypatch, tmp_path):
    monkeypatch.setattr(servicio, "fuente", muestra_cambiada(tmp_path, lambda filas: filas.pop(5)))
    cliente.post("/exposiciones", json=EXPORTACION)
    r = cliente.get("/exposiciones/1/var", params={**NOVIEMBRE, "nivel": 0.9})
    assert r.status_code == 422
    [rechazo] = r.json()["rechazos"]
    assert rechazo["campo"] == "muestra" and rechazo["regla"] == "hueco_en_la_serie"
    assert rechazo["contexto"] == {"vence": "2026-11-09", "sigue": "2026-11-11", "huecos": 1}


def test_las_dos_reglas_llegan_juntas(cliente, monkeypatch, tmp_path):
    monkeypatch.setattr(servicio, "fuente", muestra_cambiada(tmp_path, lambda filas: filas.pop(5)))
    cliente.post("/exposiciones", json=EXPORTACION)
    r = cliente.get("/exposiciones/1/var", params=NOVIEMBRE)
    assert [(e["campo"], e["regla"]) for e in r.json()["rechazos"]] == [
        ("muestra", "hueco_en_la_serie"), ("metodo", "pocas_observaciones")]


def test_un_nan_en_el_cuerpo_da_422_y_no_500(cliente):
    r = cliente.post("/exposiciones", content=b'{"nombre": "x", "monto_usd": NaN}',
                     headers={"Content-Type": "application/json"})
    assert r.status_code == 422
    assert r.json()["rechazos"][0] == {"campo": "body.monto_usd", "valor": "nan", "regla": "finite_number",
                                       "motivo": "Input should be a finite number", "contexto": None}


def test_un_json_roto_tambien_sale_con_el_formato_propio(cliente):
    r = cliente.post("/exposiciones", content=b'{"nombre": "x"', headers={"Content-Type": "application/json"})
    assert r.status_code == 422 and r.json()["rechazos"][0]["regla"] == "json_invalid"


def test_cada_rechazo_queda_en_la_bitacora(cliente, caplog):
    with caplog.at_level(logging.WARNING, logger="trm_api.rechazos"):
        cliente.post("/exposiciones", json={"nombre": "", "monto_usd": 0})
    assert caplog.messages == ["POST /exposiciones: 2 rechazo(s) ['greater_than', 'string_too_short']"]


def test_la_respuesta_cuenta_los_dias_de_cada_rendimiento(cliente, monkeypatch):
    monkeypatch.setattr(servicio, "fuente", FuenteMuestra(ENERO_A_NOVIEMBRE))
    cliente.post("/exposiciones", json=EXPORTACION)
    muestra = cliente.get("/exposiciones/1/var", params={"desde": "2026-01-01", "hasta": "2026-11-30"}).json()["muestra"]
    assert sum(muestra["dias_por_rendimiento"].values()) == 213 and muestra["dias_por_rendimiento"]["1"] == 163


@pytest.mark.parametrize("nivel, minimo", [(0.9, 10), (0.95, 20), (0.99, 100)])
def test_el_minimo_crece_con_el_nivel(nivel, minimo):
    from modelos import Metodo
    from pydantic import ValidationError
    Metodo(nivel=nivel, n_rendimientos=minimo)
    with pytest.raises(ValidationError) as e:
        Metodo(nivel=nivel, n_rendimientos=minimo - 1)
    assert e.value.errors()[0]["ctx"]["minimo"] == minimo
