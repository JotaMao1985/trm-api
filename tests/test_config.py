"""La configuración (capítulo 8): de dónde sale cada valor y qué pasa si es inválida."""
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

import app as modulo
from config import Settings
from dependencias import get_fuente, get_settings


@pytest.fixture
def sin_entorno(monkeypatch, tmp_path):
    """Ninguna variable TRM_ del que corre las pruebas, y un directorio de trabajo sin .env."""
    for nombre in [n for n in __import__("os").environ if n.startswith("TRM_")]:
        monkeypatch.delenv(nombre)
    monkeypatch.chdir(tmp_path)
    get_settings.cache_clear()
    yield tmp_path
    get_settings.cache_clear()


def test_sin_nada_valen_los_valores_por_defecto(sin_entorno):
    config = Settings()
    assert (config.nivel_var, config.umbral_salto, config.dias_atras, config.token_socrata) == (0.95, 0.10, 15, None)


def test_el_entorno_gana_al_env_y_el_argumento_a_los_dos(sin_entorno, monkeypatch):
    (sin_entorno / ".env").write_text("TRM_NIVEL_VAR=0.99\n", encoding="utf-8")
    assert Settings().nivel_var == 0.99
    monkeypatch.setenv("TRM_NIVEL_VAR", "0.9")
    assert Settings().nivel_var == 0.9
    assert Settings(nivel_var=0.97).nivel_var == 0.97


def test_las_claves_ajenas_del_env_se_ignoran(sin_entorno):
    (sin_entorno / ".env").write_text("GEMINI_API_KEY=abc\nTRM_UMBRAL_SALTO=0.2\n", encoding="utf-8")
    assert Settings().umbral_salto == 0.2


def test_el_token_no_se_imprime(sin_entorno, monkeypatch):
    monkeypatch.setenv("TRM_TOKEN_SOCRATA", "secreto123")
    config = Settings()
    assert "secreto123" not in repr(config)
    assert config.token_socrata is not None and config.token_socrata.get_secret_value() == "secreto123"


def test_un_nivel_invalido_no_deja_arrancar(sin_entorno, monkeypatch):
    monkeypatch.setenv("TRM_NIVEL_VAR", "1.5")
    with pytest.raises(ValidationError, match="nivel_var"):
        with TestClient(modulo.app):  # el with corre el lifespan: el arranque
            pass


def test_lru_cache_no_guarda_el_error(sin_entorno, monkeypatch):
    monkeypatch.setenv("TRM_NIVEL_VAR", "1.5")
    with pytest.raises(ValidationError):
        get_settings()
    monkeypatch.setenv("TRM_NIVEL_VAR", "0.99")
    assert get_settings().nivel_var == 0.99
    assert get_settings() is get_settings()


def test_la_fuente_cierra_su_sesion(sin_entorno):
    dependencia = get_fuente(Settings())
    fuente = next(dependencia)
    sesion = fuente.sesion  # type: ignore[attr-defined]
    cerrada = []
    sesion.close = lambda: cerrada.append(True)
    dependencia.close()  # lo que hace FastAPI al terminar la petición: el código después del yield
    assert cerrada == [True]


def test_env_example_arranca_con_los_valores_por_defecto(sin_entorno):
    """B1 del Taller del Corte II: copiar .env.example a .env deja un servicio que arranca."""
    import pathlib
    ejemplo = pathlib.Path(__file__).parents[1] / ".env.example"
    assert ejemplo.exists()  # si falta, Settings no se queja y la comparación pasaría sin comparar nada (capítulo 11)
    assert Settings(_env_file=ejemplo) == Settings(_env_file=None)
