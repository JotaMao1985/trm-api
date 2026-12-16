"""La serie de la TRM: agrupa las observaciones (el modelo de cada una está en modelos.py)."""
import math
import statistics
from collections.abc import Iterator

from modelos import ObservacionTRM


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

    def huecos(self) -> list[tuple[ObservacionTRM, ObservacionTRM]]:
        """Parejas seguidas cuyas vigencias no se tocan (capítulo 7): la segunda no empieza el día siguiente."""
        o = self._observaciones
        return [(a, b) for a, b in zip(o, o[1:]) if (b.desde - a.hasta).days != 1]

    def dias_por_rendimiento(self) -> dict[int, int]:
        """Cuántos rendimientos cubren 1, 2, 3… días (capítulo 7).

        El rendimiento entre dos observaciones seguidas cubre los días de vigencia de la primera: la del viernes
        rige hasta el lunes, así que el rendimiento que sigue cubre tres días.
        """
        cuenta: dict[int, int] = {}
        for a in self._observaciones[:-1]:
            dias = (a.hasta - a.desde).days + 1
            cuenta[dias] = cuenta.get(dias, 0) + 1
        return dict(sorted(cuenta.items()))

    def saltos(self, umbral: float) -> list[tuple[ObservacionTRM, ObservacionTRM, float]]:
        """Observaciones cuyo log-rendimiento frente a la anterior pasa del umbral, en valor absoluto (capítulo 7)."""
        o = self._observaciones
        pares = [(a, b, math.log(b.valor / a.valor)) for a, b in zip(o, o[1:])]
        return [(a, b, r) for a, b, r in pares if abs(r) > umbral]

    def volatilidad(self, ventana: int) -> list[float]:
        """Desviación estándar muestral móvil de los rendimientos logarítmicos."""
        r = self.rendimientos(logaritmicos=True)
        if not 2 <= ventana <= len(r):
            raise ValueError(f"la ventana debe estar entre 2 y {len(r)}; llegó {ventana}")
        return [statistics.pstdev(r[i - ventana:i]) for i in range(ventana, len(r) + 1)]
