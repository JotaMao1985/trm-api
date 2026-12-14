"""Las migraciones crean el mismo esquema que los modelos (capítulo 9).

Las pruebas de las rutas usan create_all sobre una base en memoria; el servicio usa alembic upgrade head. Si las
dos cosas divergen, las pruebas pasan sobre un esquema que producción no tiene. Estas pruebas lo impiden.
"""
import pytest
from alembic import command
from alembic.config import Config as ConfigAlembic
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import insert, inspect
from sqlalchemy.exc import IntegrityError

from db.tablas import Base, ExposicionFila


@pytest.mark.migraciones
def test_upgrade_crea_las_tablas_de_los_modelos(base_migrada):
    with base_migrada.connect() as conexion:
        diferencias = compare_metadata(MigrationContext.configure(conexion), Base.metadata)
    assert diferencias == []
    assert set(inspect(base_migrada).get_table_names()) == {"alembic_version", *Base.metadata.tables}


@pytest.mark.migraciones
def test_downgrade_deshace_todo(base_migrada):
    """Cada migración sabe deshacerse: de la última revisión a la base vacía, sin dejar tablas."""
    command.downgrade(ConfigAlembic("alembic.ini"), "base")  # base_migrada ya está en la raíz del repositorio
    assert inspect(base_migrada).get_table_names() == ["alembic_version"]


@pytest.mark.migraciones
def test_la_base_rechaza_un_monto_no_positivo(base_migrada):
    """compare_metadata no compara las CHECK: esta prueba sí, sobre la base que creó Alembic."""
    with pytest.raises(IntegrityError, match="monto_positivo"):
        with base_migrada.begin() as conexion:
            conexion.execute(insert(ExposicionFila), {"nombre": "x", "monto_usd": -1.0})


def test_sin_migrar_el_servicio_no_arranca(tmp_path, monkeypatch):
    """El lifespan llama a get_settings() directamente, no por Depends: dependency_overrides no lo alcanza.
    Por eso aquí se cambia la variable de entorno y se vacía la caché de get_settings."""
    import app as modulo
    from dependencias import get_settings
    from fastapi.testclient import TestClient

    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'vacia.db'}")
    get_settings.cache_clear()
    try:
        with pytest.raises(RuntimeError, match="alembic upgrade head"):
            with TestClient(modulo.app):
                pass
    finally:
        get_settings.cache_clear()
