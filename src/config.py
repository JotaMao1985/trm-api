"""La configuración del servicio (capítulo 8): lo que cambia entre despliegues, fuera del código.

Cada campo se lee de una variable de entorno con el prefijo TRM_ (TRM_NIVEL_VAR, TRM_UMBRAL_SALTO…) o del archivo
.env del directorio desde el que se lanza el servicio. Si están las dos, gana la variable de entorno; si no está
ninguna, el valor por defecto. .env.example lista todas las variables, sin secretos.
"""
import pathlib
from typing import Annotated, Literal

from pydantic import AliasChoices, Field, HttpUrl, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from modelos import Nivel


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="TRM_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",  # el .env puede tener otras claves (la de Gemini del capítulo 3): no son de este servicio
    )

    url_fuente: HttpUrl = HttpUrl("https://www.datos.gov.co/resource/32sa-8pi3.json")
    token_socrata: SecretStr | None = None  # opcional: sin token la API responde igual
    timeout_s: Annotated[float, Field(gt=0)] = 10.0
    dias_atras: Annotated[int, Field(ge=1)] = 15  # la TRM no se publica en fines de semana ni festivos
    nivel_var: Nivel = 0.95
    # El salto máximo que la revisión admite entre dos observaciones seguidas, como log-rendimiento (capítulo 7).
    # Referencia: en las 8401 observaciones de 1991-12-02 a 2026-12-08 (tests/datos/trm_historia.json) el mayor
    # salto fue 0,0593, el 2020-03-10. Un umbral redondo por encima no marca nada de esa historia.
    umbral_salto: Annotated[float, Field(gt=0)] = 0.10
    # La base de datos (capítulo 9). Sin prefijo también vale DATABASE_URL, el nombre corriente para esta variable
    # y el que pide el Taller del Corte II. Si la URL lleva contraseña (PostgreSQL), va en el .env, nunca en el código.
    database_url: str = Field(default="sqlite:///trm.db", validation_alias=AliasChoices("TRM_DATABASE_URL", "DATABASE_URL"))
    # El modelo que se sirve (capítulo 13): el archivo, con su ficha .json al lado. Cambiar de versión es cambiar esto.
    modelo: pathlib.Path = pathlib.Path(__file__).parent.parent / "artefactos" / "volatilidad-1.joblib"
    # Desde qué nivel se escribe el registro (capítulo 12). Con Literal, un nivel mal escrito no deja arrancar.
    nivel_log: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
