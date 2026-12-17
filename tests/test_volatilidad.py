"""El modelo: sus variables, su archivo y lo que se comprueba antes de servirlo (capítulo 13)."""
import hashlib
import json
import math
import shutil
import subprocess
import sys
from datetime import date

import joblib
import pytest
import sklearn
from fastapi.testclient import TestClient

import app as modulo
from conftest import ARTEFACTO, HISTORIA, RAIZ
from dependencias import get_fuente, get_settings, hoy
from fuentes import FuenteMuestra
from volatilidad import VENTANAS, ModeloInservible, cargar, variables, vol


@pytest.fixture
def copia(tmp_path):
    """El modelo y su ficha en una carpeta aparte, para dañarlos sin tocar los del repositorio."""
    for ruta in (ARTEFACTO, ARTEFACTO.with_suffix(".json")):
        shutil.copy(ruta, tmp_path)
    return tmp_path / ARTEFACTO.name


def cambiar_ficha(ruta, **campos):
    archivo = ruta.with_suffix(".json")
    archivo.write_text(json.dumps(json.loads(archivo.read_text(encoding="utf-8")) | campos), encoding="utf-8")


def test_vol_a_mano():
    assert vol([0.03, -0.04]) == pytest.approx(100 * math.sqrt((0.0009 + 0.0016) / 2))


def test_las_variables_solo_miran_hacia_atras():
    """La guarda contra la fuga de datos: cambiar lo que pasa después del corte no cambia las variables."""
    r = [0.001 * (i % 7 - 3) for i in range(100)]
    otro_futuro = r[:80] + [0.5] * 20
    assert variables(r[:80]) == variables(otro_futuro[:80])
    assert variables(r[:80]) != variables(otro_futuro[:81])


def test_sin_un_trimestre_no_hay_variables():
    with pytest.raises(ValueError, match="se necesitan 66 rendimientos; hay 65"):
        variables([0.01] * (max(VENTANAS) - 1))


def test_predice_lo_mismo_que_la_cuenta_a_mano(modelo):
    """Es una regresión: intercepto más coeficientes por variables. Lo que sirve scikit-learn son estos cuatro números."""
    x = [0.5, 0.6, 0.7]
    a_mano = modelo.ficha["intercepto"] + sum(b * v for b, v in zip(modelo.ficha["coeficientes"], x))
    assert modelo.predecir(x) == pytest.approx(a_mano, rel=1e-12)


def test_entrenar_otra_vez_da_el_mismo_modelo(tmp_path, modelo):
    sys.path.insert(0, str(RAIZ))
    import train
    ficha = train.entrenar(train.HASTA, "otra", tmp_path)
    assert ficha["coeficientes"] == pytest.approx(modelo.ficha["coeficientes"], rel=1e-9)
    assert ficha["datos"] == modelo.ficha["datos"]
    assert ficha["reserva"] == modelo.ficha["reserva"]


def test_un_byte_distinto_no_se_carga(copia):
    copia.write_bytes(copia.read_bytes() + b"\0")
    with pytest.raises(ModeloInservible, match="no es el archivo que describe su ficha"):
        cargar(copia)


def test_guardado_con_otra_version_no_se_carga(copia, monkeypatch):
    """Se guarda de nuevo haciéndole creer a scikit-learn que es la 1.3.2, con una ficha que sí le corresponde."""
    estimador = joblib.load(copia)
    monkeypatch.setattr("sklearn.base.__version__", "1.3.2")
    joblib.dump(estimador, copia)
    monkeypatch.undo()
    cambiar_ficha(copia, sha256=hashlib.sha256(copia.read_bytes()).hexdigest())
    with pytest.raises(ModeloInservible, match=f"scikit-learn 1.3.2, y aquí está la {sklearn.__version__}"):
        cargar(copia)


def test_si_responde_otra_cosa_no_se_carga(copia):
    cambiar_ficha(copia, prueba={"entrada": [0.5, 0.6, 0.7], "salida": 48.0})
    with pytest.raises(ModeloInservible, match="no responde lo mismo"):
        cargar(copia)


@pytest.mark.migraciones
def test_el_servicio_carga_el_modelo_una_sola_vez(base_migrada, sustituir, capsys):
    """El servicio entero, con su lifespan y su base: un arranque, dos predicciones, una carga."""
    sustituir(get_fuente, FuenteMuestra(HISTORIA))
    sustituir(hoy, date(2026, 12, 8))
    get_settings.cache_clear()
    with TestClient(modulo.app) as c:
        assert [c.post("/predict", json={}).status_code for _ in range(2)] == [201, 201]
    get_settings.cache_clear()
    registro = [linea.split(" | ")[1] for linea in capsys.readouterr().out.splitlines() if "trm_api.modelo" in linea]
    assert registro == ["volatilidad-1 cargado, entrenado con datos hasta el 2025-12-30"]


@pytest.mark.migraciones
def test_con_un_modelo_danado_el_servicio_no_arranca(base_migrada, copia, monkeypatch):
    copia.write_bytes(b"otra cosa")
    monkeypatch.setenv("TRM_MODELO", str(copia))
    get_settings.cache_clear()
    with pytest.raises(ModeloInservible), TestClient(modulo.app):
        pass
    get_settings.cache_clear()


def test_train_se_corre_desde_la_raiz():
    """El comando del README, sin escribir nada: --help basta para saber que importa lo que necesita."""
    r = subprocess.run([sys.executable, "train.py", "--help"], cwd=RAIZ, capture_output=True, text=True)
    assert r.returncode == 0 and "--hasta" in r.stdout
