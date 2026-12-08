"""La observación de la TRM como modelo de Pydantic (capítulo 4).

Sustituye a `a_registro` del capítulo 2 y a la dataclass del capítulo 3: la fila cruda de la API
entra con `ObservacionTRM.model_validate(fila)` y sale con `model_dump(mode="json")`.
"""
from datetime import date
from typing import Annotated

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator, model_validator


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
