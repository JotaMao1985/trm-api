"""Lo que publica /openapi.json: el contrato que leen Swagger UI y Redoc."""
import pytest


@pytest.fixture
def esquema(cliente):
    return cliente.get("/openapi.json").json()


def test_publica_los_modelos(esquema):
    assert {"ObservacionTRM", "Exposicion", "ExposicionNueva", "RespuestaVaR", "Muestra", "Metodo", "Rechazos", "Error"} <= set(
        esquema["components"]["schemas"])


def test_los_parametros_de_rango(esquema):
    assert [p["name"] for p in esquema["paths"]["/trm"]["get"]["parameters"]] == ["desde", "hasta"]


@pytest.mark.parametrize("ruta, metodo, codigos", [
    ("/health", "get", {"200"}),
    ("/trm", "get", {"200", "422", "502"}),
    ("/trm/ultima", "get", {"200", "404", "502"}),
    ("/exposiciones", "post", {"201", "409", "422"}),
    ("/exposiciones/{exposicion_id}", "delete", {"204", "404", "422"}),
    ("/exposiciones/{exposicion_id}/var", "get", {"200", "404", "422", "502"}),
    ("/predict", "post", {"201", "422", "502"}),
    ("/predicciones/evaluacion", "get", {"200", "502"}),
])
def test_cada_ruta_documenta_sus_codigos(esquema, ruta, metodo, codigos):
    assert set(esquema["paths"][ruta][metodo]["responses"]) == codigos


def test_las_rutas_se_agrupan_por_router(esquema):
    assert esquema["paths"]["/trm/ultima"]["get"]["tags"] == ["trm"]
    assert esquema["paths"]["/exposiciones"]["post"]["tags"] == ["exposiciones"]


def test_redoc_y_swagger_responden(cliente):
    assert cliente.get("/docs").status_code == 200
    assert cliente.get("/redoc").status_code == 200


@pytest.mark.parametrize("ruta, metodo", [
    ("/trm", "get"), ("/trm/revision", "get"), ("/exposiciones", "post"), ("/exposiciones/{exposicion_id}/var", "get"),
    ("/predict", "post"),
])
def test_el_422_publicado_es_el_propio(esquema, ruta, metodo):
    """Capítulo 7: el manejador cambia el cuerpo del 422, y responses= lo lleva a /docs."""
    contenido = esquema["paths"][ruta][metodo]["responses"]["422"]["content"]["application/json"]
    assert contenido["schema"] == {"$ref": "#/components/schemas/Rechazos"}


def test_el_nivel_lleva_su_descripcion(esquema):
    """Capítulo 8: el nivel es opcional; si no llega, vale el de la configuración."""
    nivel = next(p for p in esquema["paths"]["/exposiciones/{exposicion_id}/var"]["get"]["parameters"]
                 if p["name"] == "nivel")
    numero, nulo = nivel["schema"]["anyOf"]
    assert numero["exclusiveMinimum"] == 0.5 and numero["exclusiveMaximum"] == 1 and nulo == {"type": "null"}
    assert not nivel["required"]
    assert nivel["description"].startswith("Nivel de confianza del VaR") and "TRM_NIVEL_VAR" in nivel["description"]
