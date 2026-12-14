"""Las tablas, como clases mapeadas de SQLAlchemy 2.0 (capítulo 9).

Una sola Base para todo el servicio: Alembic lee Base.metadata para saber qué esquema debería haber.
Lo que el cliente ve sigue siendo el modelo de Pydantic (modelos.py); estas clases son cómo se guarda.
"""
from datetime import date, datetime

from sqlalchemy import JSON, CheckConstraint, Date, DateTime, Float, ForeignKey, String, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class ExposicionFila(Base):
    """Una exposición guardada: lo que en los capítulos 6 a 8 vivía en un diccionario."""

    __tablename__ = "exposicion"
    __table_args__ = (
        # La regla de ExposicionNueva (monto_usd > 0), también en la base. En __table_args__ y con nombre:
        # así --autogenerate la escribe al crear la tabla; dentro de mapped_column no la habría visto.
        CheckConstraint("monto_usd > 0", name="monto_positivo"),
        # Sin AUTOINCREMENT, SQLite le da a una fila nueva el id más alto + 1: si se borra la última, su id se reusa,
        # y el capítulo 6 prometió que no. PostgreSQL no reusa ids; en SQLite hay que pedirlo.
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(80), unique=True)
    monto_usd: Mapped[float] = mapped_column(Float)

    # Uno a muchos: una exposición, sus cálculos de VaR. Al borrar la exposición se borran sus cálculos.
    calculos: Mapped[list["CalculoVaR"]] = relationship(
        back_populates="exposicion", cascade="all, delete-orphan", order_by="CalculoVaR.id"
    )


class CalculoVaR(Base):
    """El histórico de resultados: cada VaR que el servicio calculó, con lo que hizo falta para repetirlo."""

    __tablename__ = "calculo_var"

    id: Mapped[int] = mapped_column(primary_key=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime, server_default=func.current_timestamp())
    exposicion_id: Mapped[int] = mapped_column(ForeignKey("exposicion.id"))
    desde: Mapped[date]
    hasta: Mapped[date]
    nivel: Mapped[float]
    n_rendimientos: Mapped[int]
    var_cop: Mapped[float]

    exposicion: Mapped[ExposicionFila] = relationship(back_populates="calculos")


class ConsultaFuente(Base):
    """Un rango que ya se le pidió a la fuente y que ya no puede cambiar (terminó antes de hoy)."""

    __tablename__ = "consulta_fuente"

    id: Mapped[int] = mapped_column(primary_key=True)
    desde: Mapped[date]
    hasta: Mapped[date]


class ObservacionFila(Base):
    """Una observación de la TRM tal como la publicó la fuente, guardada para no volver a pedirla."""

    __tablename__ = "observacion_trm"

    desde: Mapped[date] = mapped_column(Date, primary_key=True)  # vigenciadesde: una observación por día de inicio
    hasta: Mapped[date] = mapped_column(Date)
    valor: Mapped[float]
    guardada_en: Mapped[datetime] = mapped_column(DateTime, server_default=func.current_timestamp())


class RegistroPrediccion(Base):
    """Cada predicción que sirva el modelo del capítulo 13: qué entró, qué salió y cuándo. Vacía hasta entonces."""

    __tablename__ = "registro_prediccion"

    id: Mapped[int] = mapped_column(primary_key=True)
    creada_en: Mapped[datetime] = mapped_column(DateTime, server_default=func.current_timestamp())
    version_modelo: Mapped[str] = mapped_column(String(40))
    entrada: Mapped[dict] = mapped_column(JSON)
    salida: Mapped[dict] = mapped_column(JSON)
