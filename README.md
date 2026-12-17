# trm-api

[![CI](https://github.com/JotaMao1985/trm-api/actions/workflows/ci.yml/badge.svg)](https://github.com/JotaMao1985/trm-api/actions/workflows/ci.yml)

En línea: https://trm-api-dt0x.onrender.com/docs (plan gratuito de Render: si lleva 15 minutos sin peticiones, la primera tarda cerca de un minuto).

Ejemplo trabajado del curso **Python para Desarrollo de APIs e IA** (Universidad Santo Tomás, Facultad de
Estadística). Es un servicio que crece un paso por semana sobre una sola serie: la **Tasa Representativa del
Mercado (TRM)** peso-dólar.

Con un tablero en https://trm-api-dt0x.onrender.com/tablero/.

Cada etiqueta (`cap-01` … `cap-13`) es el estado del repositorio al terminar ese capítulo. En clase se sigue
este repositorio; en el trabajo autónomo se aplica el mismo paso al proyecto integrador.

## Desde cero

En una máquina con Python 3.14 y git, sin nada más instalado (en Windows, `.venv\Scripts\activate`):

```bash
git clone https://github.com/JotaMao1985/trm-api.git
cd trm-api
git checkout cap-13
python3.14 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
python -m pytest
```

Las pruebas **no usan la red**: desde `cap-10`, una que lo intente falla. Para levantar el servicio sobre una base
nueva:

```bash
alembic upgrade head
uvicorn app:app --app-dir src
```

Para otra etiqueta, se cambia `cap-13` por la que se quiera; cada una trae su `requirements.txt`. Hasta `cap-10` ese
archivo incluye también las herramientas, y no hay `requirements-dev.txt`.

### Con Docker

En una máquina con Docker y git, sin Python (desde `cap-11`):

```bash
docker build --target pruebas -t trm-api:pruebas .
docker run --rm trm-api:pruebas
docker build -t trm-api:cap-13 .
docker run -d --name trm -p 127.0.0.1:8000:8000 -v trm-datos:/datos trm-api:cap-13
```

Las dos primeras corren la suite dentro de la imagen; las otras construyen la del servicio y lo levantan con sus datos
en un volumen. `docker compose up --build` hace lo mismo que estas dos, con lo que dice `compose.yaml`.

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

La URL sale de `TRM_DATABASE_URL` o de `DATABASE_URL`. Cada VaR calculado queda en el
historial (`GET /exposiciones/{id}/var/historial`), y la fuente no se vuelve a consultar por un rango pasado que
ya se pidió: la tabla `observacion_trm` hace de caché. Para llenarla de una vez con la historia congelada:

```bash
PYTHONPATH=src python -m db.precarga tests/datos/trm_historia.json
```

Desde `cap-10` las pruebas se ordenan y se ponen a prueba. `pyproject.toml` las configura (`strict`: un
marcador sin declarar o una `xfail` que pasa ponen la suite en rojo); `conftest.py` reúne lo compartido, una fuente
que anota los rangos que se le piden y la guarda que impide salir a la red. Hay pruebas de propiedad con Hypothesis
(`test_propiedades.py`) y una que compara lo instalado con `requirements.txt` (`test_entorno.py`). Para ver qué
líneas y ramas ejecutan las pruebas, y para saber si detectarían un error:

```bash
python -m pytest --cov=src --cov-branch --cov-report=term-missing
python scripts/mutantes.py
```

La primera mide la cobertura; la segunda cambia una línea a la vez, como lo haría un error, y dice qué prueba lo
detecta. Las seis pruebas sobre una base migrada llevan el marcador `migraciones`: `python -m pytest -m "not
migraciones"` las deja fuera.

Desde `cap-11` el servicio va en una imagen. El `Dockerfile` tiene tres etapas sobre la misma base, fijada por su
digest: `constructor` (el entorno virtual), `pruebas` (las herramientas y la suite) y `servicio` (la que se entrega: sin
herramientas y con un usuario sin privilegios). El contenedor migra la base al arrancar y la guarda en `/datos`. Las
dependencias quedan en tres archivos:

- `requirements.txt`: lo que el servicio necesita, escrito a mano;
- `requirements-dev.txt`: lo anterior y las herramientas;
- `requirements.lock`: cada paquete que termina instalado, con sus hashes. Es lo que instala la imagen, y se regenera con
  `uv pip compile --python-version 3.14 --universal --generate-hashes requirements.txt -o requirements.lock`.

El día de hoy es el de Colombia, no el del servidor (`hoy()`, en `src/dependencias.py`): un contenedor vive en UTC. Para
comprobar que dos servicios responden igual, los dos con la base vacía:

```bash
python scripts/comparar.py http://127.0.0.1:8001 http://127.0.0.1:8000
```

Desde `cap-12` cada push corre la CI (`.github/workflows/ci.yml`) en una máquina limpia: los tipos, la suite con SQLite,
las migraciones en PostgreSQL y la suite dentro de la imagen. `render.yaml` describe lo que Render crea: el servicio,
desde el mismo `Dockerfile`, y una base PostgreSQL gratuita, que vence a los 30 días. Render publica solo cuando la CI
termina bien. Para desplegar una copia: en Render, New > Blueprint, y elegir el repositorio.

El servicio escribe una línea por evento, en UTC, a la salida estándar (`src/registros.py`); `TRM_NIVEL_LOG` dice desde
qué nivel. `GET /` dice de dónde salen los datos y con qué licencia. Para correr las migraciones contra un PostgreSQL
local, como la CI (la base queda vacía al terminar):

```bash
URL_PRUEBAS=postgresql://trm:prueba@localhost:5432/trm python -m pytest -m migraciones
```

Desde `cap-13` el servicio predice. `train.py` ajusta una regresión lineal que dice cuánto se moverá la TRM en las
próximas cinco observaciones, según lo que se movió en la última semana, el último mes y el último trimestre. La guarda en
`artefactos/volatilidad-1.joblib`, con su ficha al lado (`.json`): los datos, las versiones, los errores de la validación
y el hash del archivo. Los dos van en git, y 2026 queda fuera del entrenamiento.

```bash
python train.py
python scripts/validacion.py
```

El segundo muestra cómo se eligió: la partición al azar frente a la partición en orden, y el error de cada año frente a
repetir el último mes. El servicio carga el modelo una vez, al arrancar, y no arranca si el archivo no es el de la ficha, si lo
guardó otra versión de scikit-learn o si no responde lo mismo. `POST /predict` recibe una fecha (`{"corte": "2026-03-13"}`,
o `{}` para hoy), calcula las variables con las mismas funciones que `train.py` y guarda la predicción en
`registro_prediccion`. `GET /predicciones/evaluacion` compara las que ya se cumplieron con lo que pasó, y dice que el modelo
aporta solo si la ventaja pasa de dos errores estándar. `/tablero/` lo muestra en una página. Para llenar la evaluación con
días que ya pasaron y que el modelo no vio:

```bash
python scripts/repasar.py http://127.0.0.1:8000 2025-12-30 2026-12-08
```

Cuándo reentrenar, decidido antes de mirar los resultados:

1. Se revisa dos veces al año, en fechas fijas, y además si cambia el régimen de la serie o su fuente.
2. Si la evaluación dice `no_aporta`, primero se comprueban los datos y las variables. Si están bien, se entrena otra versión.
3. La versión nueva reemplaza a la anterior solo si se equivoca claramente menos en las mismas semanas (otra vez, dos errores
   estándar), y ninguna de las dos las usó para entrenar. Por eso `--hasta` deja semanas libres.

Para servir otra versión, se entrena con otro nombre y se cambia `TRM_MODELO`:

```bash
python train.py --hasta 2026-06-30 --version volatilidad-2
TRM_MODELO=artefactos/volatilidad-2.joblib uvicorn app:app --app-dir src
```

## Datos
Superintendencia Financiera de Colombia, *Tasa de Cambio Representativa del Mercado- TRM*, Portal de Datos
Abiertos de Colombia (datos.gov.co), conjunto `32sa-8pi3`. Licencia
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Las tres muestras de `tests/datos/` son extractos de
ese conjunto, sin cambios, y se comparte con la misma licencia. Hasta `cap-05` la muestra no estaba versionada
(la excluía el `.gitignore`); llega con `cap-06`.

## Licencia
El código, MIT (`LICENSE`). Los datos de `tests/datos/`, CC BY-SA 4.0, como los publica su fuente.
