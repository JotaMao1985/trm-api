"""¿El servicio está vivo?, y de dónde salen sus datos. No consulta la fuente, así que va con async def (capítulo 5)."""
from fastapi import APIRouter

from modelos import Portada

router = APIRouter(tags=["salud"])

PORTADA = Portada(
    servicio="trm-api",
    documentacion="/docs",
    datos="Tasa de Cambio Representativa del Mercado (conjunto 32sa-8pi3)",
    publica="Superintendencia Financiera de Colombia, en datos.gov.co",
    fuente="https://www.datos.gov.co/d/32sa-8pi3",
    licencia="CC BY-SA 4.0",
    licencia_url="https://creativecommons.org/licenses/by-sa/4.0/",
    cambios="Las fechas y las tasas se leen como fecha y número; los rendimientos, las revisiones y el VaR se calculan aquí.",
)


@router.get("/")
async def portada() -> Portada:
    """Qué es esto y a quién hay que reconocerle los datos."""
    return PORTADA


@router.get("/health")
async def health() -> dict[str, str]:
    """Responde {"status": "ok"} si el proceso atiende peticiones."""
    return {"status": "ok"}
