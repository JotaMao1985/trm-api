# Diseño: los trece estados de `trm-api`

Cada etiqueta hereda la anterior. Una regla vale para todas: **las pruebas no usan la red**. La fuente real
solo se consulta a mano o en clase.

| Etiqueta | Añade | Archivos nuevos o cambiados | Pruebas |
|---|---|---|---|
| `cap-01` | Repositorio, entorno, versiones fijadas, `.gitignore`, decorador de validación de entrada, limpieza | `src/validacion.py`, `src/limpieza.py`, `pyproject.toml`, `requirements.txt` | `test_limpieza.py` |
| `cap-02` | Primera petición HTTP a la TRM, validación a mano de cada fila, ida y vuelta en JSON | `src/fuente.py`, `tests/datos/trm_2026_11.json` | `test_fuente.py` (con una respuesta falsa) |
| `cap-03` | `ObservacionTRM` (`@dataclass(frozen=True)`) y `SerieTRM` por composición: `__repr__`, `__len__`, `__iter__`, `__getitem__` por fechas, `rendimientos()`, `volatilidad(ventana)`; `FuenteTRM` (abc) con `FuenteDatosGov` y `FuenteMuestra`, y `construir_serie(origen, …)` para cualquier objeto con `.pedir()` | `src/serie.py`, `src/fuentes.py` | `test_serie.py`, `test_fuentes.py` |
| `cap-04` | `ObservacionTRM` pasa a ser un modelo de Pydantic: la fila cruda entra con `model_validate` (alias `vigenciadesde`/`vigenciahasta`, coerción desde texto, formato `1.234,56`, `desde ≤ hasta`, `frozen`); ida y vuelta con `model_dump_json`/`model_validate_json`. Se retiran `a_registro`, `serializar` y `deserializar` del 2 | `src/modelos.py`; `serie.py` y `fuentes.py` lo importan | `test_modelos.py` (los 422 que vendrán, provocados uno a uno) |
| `cap-05` | Primer servicio con FastAPI: las rutas que consultan la fuente en `def` (la fuente bloquea) y `/health` en `async def` (no espera nada): `GET /health`, `GET /trm?desde&hasta` (lista de `ObservacionTRM`), `GET /trm/ultima`, `GET /trm/rendimientos?desde&hasta&log=` (la serie del 3); `RangoFechas` como modelo de parámetros (`desde ≤ hasta` → 422); si falla la fuente, 502. La fuente es una variable del módulo | `src/app.py`; `RangoFechas` en `src/modelos.py`; `fastapi`, `uvicorn` y `httpx2` en `requirements.txt` | `test_app.py` (sin red: la muestra y un `hoy` fijo) |
| `cap-06` | Las rutas pasan a routers (`salud`, `trm`, `exposiciones`) unidos con `include_router`; la fuente, `hoy()` y el 502 pasan a `servicio.py` (si no, las pruebas dejan de cambiar la fuente); el contrato en la firma: tipo de retorno, `status_code` y `responses=` con el modelo `Error`, que lleva el 404, el 409 y el 502 a `/openapi.json`; CRUD de `Exposicion` en memoria (`ExposicionNueva` sin `id` para la entrada; 201 con `Location`, 404, 409 por nombre repetido, 204); `GET /exposiciones/{id}/var?desde&hasta&nivel=` (VaR histórico en pesos, `nivel` entre 0,5 y 1); segunda muestra congelada (enero a noviembre de 2026); la excepción `!tests/datos/` en `.gitignore` | `src/servicio.py`, `src/routers/`; `ExposicionNueva`, `Exposicion` y `VaRHistorico` en `src/modelos.py`; `numpy` en `requirements.txt`; `tests/datos/trm_2026.json` | `conftest.py`, una prueba por router (`test_salud.py`, `test_trm.py`, `test_exposiciones.py`, `test_var.py`) y `test_contrato.py` (los códigos que publica el esquema) |
| `cap-07` | Validadores de rango, modelos anidados (`RespuestaVaR`), manejo del 422, política de huecos (paso de tiempo) | `src/modelos.py` | casos límite |
| `cap-08` | `Settings(BaseSettings)`: URL, token de Socrata (opcional), `lambda_ewma`, `nivel_var`; `Depends(get_fuente)` con la `FuenteTRM` del 3 (sustituye a `servicio.fuente`) | `src/config.py`, `.env.example` | fuente sustituida |
| `cap-09` | SQLAlchemy 2.0: `observacion_trm`, `exposicion`, `registro_prediccion` (vacía); caché transparente; Alembic | `src/db/` | BD en memoria |
| `cap-10` | pytest + `TestClient`, `dependency_overrides`, fuente falsa, pruebas de propiedad | `tests/` | toda la suite |
| `cap-11` | Dockerfile multietapa, usuario no root, `HEALTHCHECK` | `Dockerfile`, `.dockerignore` | la imagen arranca |
| `cap-12` | Render y GitHub Actions (CI sin red); atribución CC BY-SA en `GET /` | `.github/workflows/ci.yml`, `render.yaml` | CI en verde |
| `cap-13` | `train.py` (volatilidad de la semana siguiente, validación temporal), `lifespan`, `POST /predict`; cada predicción a `registro_prediccion` | `src/modelo/`, `train.py` | modelo servido |

Fuera, a propósito (es del proyecto integrador): varios activos, covarianzas, Markowitz, GARCH, CAPM, renta fija,
opciones, Kupiec, estrés y tablero.

Decisiones: D10 (caso conductor, 2026-12-03). El modelo del 13 se decide al reescribirlo (D10-c).
