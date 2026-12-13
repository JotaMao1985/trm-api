# trm-api

Ejemplo trabajado del curso **Python para Desarrollo de APIs e IA** (Universidad Santo Tomás, Facultad de
Estadística). Es un servicio que crece un paso por semana sobre una sola serie: la **Tasa Representativa del
Mercado (TRM)** peso-dólar.

Cada etiqueta (`cap-01` … `cap-13`) es el estado del repositorio al terminar ese capítulo. En clase se sigue
este repositorio; en el trabajo autónomo se aplica el mismo paso al proyecto integrador.

```bash
git checkout cap-02
python3.14 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m pytest
```

Las pruebas **no usan la red**.

Desde `cap-05` el repositorio es un servicio. Se levanta desde la raíz con:

```bash
uvicorn app:app --app-dir src --reload
```

y responde en `http://127.0.0.1:8000/health`, `/trm?desde=2026-11-03&hasta=2026-11-07`, `/trm/ultima` y
`/trm/rendimientos`. Esas rutas sí consultan la API real.

Desde `cap-06` las rutas viven en `src/routers/` (`salud`, `trm` y `exposiciones`), y lo que comparten (la
fuente, el día de hoy, el 502) en `src/servicio.py`. `/exposiciones` guarda posiciones en dólares **en memoria**
(se pierden al reiniciar) y `/exposiciones/{id}/var` da su VaR histórico en pesos. El contrato se lee en
`/openapi.json`, en Swagger UI (`/docs`) y en Redoc (`/redoc`).

Desde `cap-07` el VaR responde con un modelo anidado (la muestra, el método y la TRM de cierre) y se niega, con
un 422, si la serie tiene huecos o no tiene rendimientos suficientes para el nivel pedido. `/trm/revision` marca,
sin rechazarlos, los saltos sospechosos. Todo 422 sale con el mismo cuerpo: `{"rechazos": [...]}`.

Desde `cap-08` lo que cambia entre despliegues sale del código: `src/config.py` lo lee de variables de entorno
con el prefijo `TRM_` o de un archivo `.env` en la carpeta desde la que se lanza el servicio. Para empezar:

```bash
cp .env.example .env
```

`.env` no se sube a git; `.env.example`, que lista todas las variables sin secretos, sí. Si una variable de
entorno y el `.env` dicen cosas distintas, gana la variable de entorno. Con una configuración inválida (por
ejemplo `TRM_NIVEL_VAR=1.5`) el servicio no arranca. Las rutas reciben la configuración, la fuente y el día de
hoy con `Depends` (`src/dependencias.py`), y las pruebas los cambian con `app.dependency_overrides`.

Desde `cap-09` las exposiciones viven en una base de datos (SQLite en desarrollo, `trm.db`) y sobreviven a un
reinicio. El esquema lo crean las migraciones de Alembic, y el servicio no arranca si la base no está en la última:

```bash
alembic upgrade head
uvicorn app:app --app-dir src --reload
```

La URL sale de `TRM_DATABASE_URL` o de `DATABASE_URL` (la que pone Render). Cada VaR calculado queda en el
historial (`GET /exposiciones/{id}/var/historial`), y la fuente no se vuelve a consultar por un rango pasado que
ya se pidió: la tabla `observacion_trm` hace de caché. Para llenarla de una vez con la historia congelada:

```bash
PYTHONPATH=src python -m db.precarga tests/datos/trm_historia.json
```

## Datos
Superintendencia Financiera de Colombia, *Tasa de Cambio Representativa del Mercado- TRM*, Portal de Datos
Abiertos de Colombia (datos.gov.co), conjunto `32sa-8pi3`. Licencia
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Las tres muestras de `tests/datos/` son extractos de
ese conjunto, sin cambios, y se comparte con la misma licencia. Hasta `cap-05` la muestra no estaba versionada
(la excluía el `.gitignore`); llega con `cap-06`.
