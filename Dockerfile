# syntax=docker/dockerfile:1
# La etiqueta dice qué es; el digest, cuál exactamente. No recibe parches hasta que alguien cambie esta línea.
FROM python:3.14.10-slim-bookworm@sha256:e60ad028afdcdd14772a3d46decf0eaf616720f9102aeb4397a2045ff6718c3d AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PATH=/opt/venv/bin:$PATH
WORKDIR /srv/trm-api

# 1. constructor: el entorno virtual con lo que el servicio necesita, y nada más
FROM base AS constructor
RUN python -m venv /opt/venv
COPY requirements.lock .
RUN pip install --no-cache-dir --require-hashes -r requirements.lock

# 2. pruebas: agrega las herramientas y la suite. docker build --target pruebas -t trm-api:pruebas .
FROM constructor AS pruebas
COPY requirements.txt requirements-dev.txt ./
RUN pip install --no-cache-dir -r requirements-dev.txt
COPY . .
CMD ["python", "-m", "pytest", "-p", "no:cacheprovider"]

# 3. servicio: la última, la que se entrega
FROM base AS servicio
RUN useradd --uid 1001 --create-home trm && mkdir /datos && chown trm:trm /datos
COPY --from=constructor /opt/venv /opt/venv
COPY alembic.ini ./
COPY migraciones ./migraciones
COPY src ./src
COPY artefactos ./artefactos
# Sin el prefijo TRM_: es el nombre corriente para la URL de una base. Donde se despliegue, se define ahí
ENV DATABASE_URL=sqlite:////datos/trm.db
USER trm
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import os, urllib.request as u; u.urlopen(f\"http://127.0.0.1:{os.environ.get('PORT', '8000')}/health\", timeout=3)"]
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app:app --app-dir src --host 0.0.0.0 --port ${PORT:-8000}"]
