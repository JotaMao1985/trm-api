"""La observación de la TRM como modelo de Pydantic (capítulo 4), y los modelos de las rutas (5 a 7).

Sustituye a `a_registro` del capítulo 2 y a la dataclass del capítulo 3: la fila cruda de la API
entra con `ObservacionTRM.model_validate(fila)` y sale con `model_dump(mode="json")`.
"""
import math
from datetime import date
from typing import Annotated, Any, Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator, model_validator
from pydantic_core import PydanticCustomError

# Un tipo con nombre (capítulo 7): la misma regla y la misma descripción en la consulta y en la respuesta.
Nivel = Annotated[float, Field(gt=0.5, lt=1, description="Nivel de confianza del VaR: mayor que 0,5 y menor que 1.")]


class ObservacionTRM(BaseModel):
    """Una fila de la TRM: un valor vigente entre dos fechas (inclusive)."""

    model_config = ConfigDict(frozen=True)

    valor: Annotated[float, Field(gt=0, allow_inf_nan=False)]
    desde: Annotated[date, Field(validation_alias=AliasChoices("desde", "vigenciadesde"))]
    hasta: Annotated[date, Field(validation_alias=AliasChoices("hasta", "vigenciahasta"))]

    @field_validator("valor", mode="before")
    @classmethod
    def numero_colombiano(cls, v: object) -> object:
        """Acepta «3.235,59» (punto de miles y coma decimal) y rechaza True y False."""
        if isinstance(v, bool):
            raise ValueError("un booleano no es una TRM")
        if isinstance(v, str) and "," in v:
            return v.replace(".", "").replace(",", ".")
        return v

    @model_validator(mode="after")
    def vigencia_en_orden(self) -> "ObservacionTRM":
        if self.desde > self.hasta:
            raise ValueError(f"vigencia invertida: {self.desde} > {self.hasta}")
        return self


class RangoFechas(BaseModel):
    """Los parámetros desde y hasta de una consulta (capítulo 5), con la misma regla que la vigencia."""

    desde: date
    hasta: date

    @model_validator(mode="after")
    def en_orden(self) -> "RangoFechas":
        if self.desde > self.hasta:
            raise ValueError(f"rango invertido: {self.desde} > {self.hasta}")
        return self


class ExposicionNueva(BaseModel):
    """Lo que manda el cliente para crear o reemplazar una exposición (capítulo 6): sin id, que lo asigna el servidor."""

    nombre: Annotated[str, Field(min_length=1, max_length=80, description="Un nombre corto y único, como «exportación de café».")]
    monto_usd: Annotated[float, Field(gt=0, allow_inf_nan=False, description="El monto de la posición, en dólares.")]


class Exposicion(ExposicionNueva):
    """Una posición en dólares, tal como el servicio la guarda y la devuelve."""

    id: int


class Hueco(BaseModel):
    """Dos observaciones seguidas cuyas vigencias no se tocan: faltan los días de en medio."""

    vence: date
    sigue: date


class Muestra(BaseModel):
    """Las observaciones con que se calculó el VaR (capítulo 7)."""

    desde: date
    hasta: date
    n_observaciones: int
    dias_por_rendimiento: dict[int, int] = Field(
        description="Cuántos rendimientos cubren 1, 2, 3… días: los que cruzan un fin de semana o un festivo cubren más de uno.")
    huecos: list[Hueco] = []

    @model_validator(mode="after")
    def sin_huecos(self) -> "Muestra":
        if self.huecos:
            h = self.huecos[0]
            raise PydanticCustomError(
                "hueco_en_la_serie",
                "faltan observaciones entre la que vence el {vence} y la que empieza el {sigue}: "
                "el rendimiento que las une no cubre los días que el resto",
                {"vence": h.vence.isoformat(), "sigue": h.sigue.isoformat(), "huecos": len(self.huecos)},
            )
        return self


class Metodo(BaseModel):
    """Cómo se calculó el VaR (capítulo 7)."""

    nombre: Literal["historico"] = "historico"
    nivel: Nivel
    n_rendimientos: int

    @model_validator(mode="after")
    def cola_con_datos(self) -> "Metodo":
        # El cuantil 1 - nivel necesita al menos un rendimiento en la cola: n (1 - nivel) >= 1.
        minimo = math.ceil(round(1 / (1 - self.nivel), 9))
        if self.n_rendimientos < minimo:
            raise PydanticCustomError(
                "pocas_observaciones",
                "con {n} rendimientos ninguno queda en la cola del {cola}: un VaR al {nivel} necesita al menos {minimo}",
                {"n": self.n_rendimientos, "nivel": f"{self.nivel:.0%}", "cola": f"{1 - self.nivel:.0%}", "minimo": minimo},
            )
        return self


class RespuestaVaR(BaseModel):
    """El VaR histórico de una exposición, con lo que hace falta para leerlo (capítulo 7)."""

    exposicion: Exposicion
    muestra: Muestra
    metodo: Metodo
    trm_cierre: ObservacionTRM = Field(description="La última observación del rango: con ella se pasa la pérdida a pesos.")
    var_cop: float = Field(description="La pérdida, en pesos, que solo una fracción 1 - nivel de los rendimientos habría superado.")


class Sospechosa(BaseModel):
    """Una observación que salta demasiado frente a la anterior (capítulo 7). Se marca; no se rechaza."""

    observacion: ObservacionTRM
    anterior: ObservacionTRM
    log_rendimiento: float


class RevisionTRM(BaseModel):
    """Lo que la revisión encontró en un rango: los saltos sospechosos y los huecos."""

    n_observaciones: int
    umbral: float = Field(description="El salto máximo admitido, como log-rendimiento entre observaciones seguidas.")
    sospechosas: list[Sospechosa]
    huecos: list[Hueco]


class Rechazo(BaseModel):
    """Un motivo de rechazo, en el cuerpo de un 422 (capítulo 7)."""

    campo: str = Field(description="Dónde está el problema, con la ruta completa: «query.nivel», «body.monto_usd», «metodo».")
    valor: Any = Field(description="Lo que llegó.")
    regla: str = Field(description="El tipo de error: «greater_than», «pocas_observaciones»…")
    motivo: str
    contexto: dict[str, Any] | None = None


class Rechazos(BaseModel):
    """El cuerpo de todo 422 de trm-api."""

    rechazos: list[Rechazo]


class Portada(BaseModel):
    """Lo que devuelve GET /: el servicio y la atribución que pide la licencia CC BY-SA de los datos."""

    servicio: str
    documentacion: str
    datos: str
    publica: str
    fuente: str
    licencia: str
    licencia_url: str
    cambios: str


class PeticionPrediccion(BaseModel):
    """Lo que recibe POST /predict (capítulo 13): una fecha, no las variables. Esas las calcula el servicio."""

    model_config = ConfigDict(extra="forbid")  # quien mande «fecha» en vez de «corte» recibe un 422, no la de hoy

    corte: date | None = Field(default=None, description="Predecir con lo que se sabía ese día. Si falta, hoy.")


class Prediccion(BaseModel):
    """Cuánto se espera que se mueva la TRM en las cinco observaciones siguientes al corte."""

    id: int = Field(description="El de la fila en registro_prediccion.")
    version_modelo: str
    corte: date = Field(description="La última observación que se usó.")
    volatilidad: float = Field(description="Lo que espera el modelo, en % por observación.")
    referencia: float = Field(description="Lo que se movió en el último mes, en % por observación: pronosticar sin modelo.")


class Evaluacion(BaseModel):
    """Las predicciones guardadas frente a lo que pasó después."""

    version_modelo: str
    evaluadas: int = Field(description="Semanas comparadas: ya se cumplieron, no se solapan y el modelo no las vio al entrenarse.")
    en_espera: int = Field(description="Predicciones cuyas cinco observaciones todavía no se publican.")
    error_modelo: float | None = Field(default=None, description="Error absoluto medio, en puntos porcentuales. null si no hay ninguna evaluada.")
    error_referencia: float | None = None
    ventaja: float | None = Field(default=None, description="error_referencia - error_modelo: positiva si el modelo se equivoca menos.")
    error_estandar: float | None = Field(default=None, description="El de la ventaja, semana a semana. null con menos de 20 semanas.")
    conclusion: Literal["aporta", "no_aporta", "no_se_sabe"] = Field(
        default="no_se_sabe", description="no_se_sabe si la ventaja no llega a dos errores estándar, o con menos de 20 semanas.")
