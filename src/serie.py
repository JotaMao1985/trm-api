"""La serie de la TRM: cada observación y la serie que las agrupa."""
import math
import statistics
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class ObservacionTRM:
    """Una fila de la TRM: un valor vigente entre dos fechas (inclusive)."""
    valor: float
    desde: date
    hasta: date


class SerieTRM:
    """Una serie de observaciones de la TRM, ordenada por su fecha de inicio."""

    def __init__(self, observaciones: list[ObservacionTRM]) -> None:
        self._observaciones = sorted(observaciones, key=lambda o: o.desde)

    def __repr__(self) -> str:
        # No se puede escribir como una expresión que la recree, así que va entre < >.
        if not self._observaciones:
            return "<SerieTRM vacía>"
        primera, ultima = self._observaciones[0], self._observaciones[-1]
        n = len(self)
        return f"<SerieTRM: {n} {'observación' if n == 1 else 'observaciones'}, {primera.desde} a {ultima.hasta}>"

    def __len__(self) -> int:
        return len(self._observaciones)

    def __iter__(self) -> Iterator[ObservacionTRM]:
        return iter(self._observaciones)

    def __getitem__(self, clave: int | slice) -> "ObservacionTRM | SerieTRM":
        """serie[i] es una observación; serie[desde:hasta] es la serie vigente entre dos fechas."""
        if isinstance(clave, slice):
            desde, hasta = clave.start, clave.stop
            return SerieTRM([
                o for o in self._observaciones
                if (desde is None or o.hasta >= desde) and (hasta is None or o.desde <= hasta)
            ])
        return self._observaciones[clave]

    def valores(self) -> list[float]:
        return [o.valor for o in self._observaciones]

    def rendimientos(self, logaritmicos: bool = False) -> list[float]:
        """Rendimientos entre observaciones consecutivas (no entre días: ver el capítulo 7)."""
        v = self.valores()
        if logaritmicos:
            return [math.log(b / a) for a, b in zip(v, v[1:])]
        return [b / a - 1 for a, b in zip(v, v[1:])]

    def volatilidad(self, ventana: int) -> list[float]:
        """Desviación estándar muestral móvil de los rendimientos logarítmicos."""
        r = self.rendimientos(logaritmicos=True)
        if not 2 <= ventana <= len(r):
            raise ValueError(f"la ventana debe estar entre 2 y {len(r)}; llegó {ventana}")
        return [statistics.stdev(r[i - ventana:i]) for i in range(ventana, len(r) + 1)]
