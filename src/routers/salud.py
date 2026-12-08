"""¿El servicio está vivo? No consulta la fuente, así que va con async def (capítulo 5)."""
from fastapi import APIRouter

router = APIRouter(tags=["salud"])


@router.get("/health")
async def health() -> dict[str, str]:
    """Responde {"status": "ok"} si el proceso atiende peticiones."""
    return {"status": "ok"}
