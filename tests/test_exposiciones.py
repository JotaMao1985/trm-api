"""El CRUD de exposiciones: cada código de estado, provocado a propósito."""

IMPORTACION = {"nombre": "importación de equipos", "monto_usd": 120000}


def test_crear_da_201_con_location(cliente):
    r = cliente.post("/exposiciones", json=IMPORTACION)
    assert r.status_code == 201
    assert r.json() == {**IMPORTACION, "id": 1}
    assert r.headers["location"] == "/exposiciones/1"


def test_el_id_lo_asigna_el_servidor(cliente):
    r = cliente.post("/exposiciones", json={**IMPORTACION, "id": 99})
    assert r.status_code == 201 and r.json()["id"] == 1  # el id del cuerpo se ignora


def test_monto_no_positivo_da_422(cliente):
    r = cliente.post("/exposiciones", json={**IMPORTACION, "monto_usd": 0})
    assert r.status_code == 422 and r.json()["detail"][0]["type"] == "greater_than"


def test_nombre_repetido_da_409(cliente):
    cliente.post("/exposiciones", json=IMPORTACION)
    assert cliente.post("/exposiciones", json=IMPORTACION).status_code == 409


def test_listar_y_obtener(cliente):
    cliente.post("/exposiciones", json=IMPORTACION)
    assert [e["id"] for e in cliente.get("/exposiciones").json()] == [1]
    assert cliente.get("/exposiciones/1").json()["nombre"] == IMPORTACION["nombre"]


def test_obtener_lo_que_no_existe_da_404(cliente):
    r = cliente.get("/exposiciones/9")
    assert r.status_code == 404 and r.json() == {"detail": "no hay una exposición con id 9"}


def test_put_reemplaza_y_es_idempotente(cliente):
    cliente.post("/exposiciones", json=IMPORTACION)
    nueva = {"nombre": "importación de equipos", "monto_usd": 80000}
    primera = cliente.put("/exposiciones/1", json=nueva)
    segunda = cliente.put("/exposiciones/1", json=nueva)
    assert primera.status_code == segunda.status_code == 200
    assert primera.json() == segunda.json() == {**nueva, "id": 1}


def test_put_con_el_nombre_de_otra_da_409(cliente):
    cliente.post("/exposiciones", json=IMPORTACION)
    cliente.post("/exposiciones", json={"nombre": "deuda en dólares", "monto_usd": 50000})
    assert cliente.put("/exposiciones/2", json=IMPORTACION).status_code == 409


def test_borrar_da_204_y_la_segunda_vez_404(cliente):
    cliente.post("/exposiciones", json=IMPORTACION)
    r = cliente.delete("/exposiciones/1")
    assert r.status_code == 204 and r.content == b""
    assert cliente.delete("/exposiciones/1").status_code == 404


def test_un_id_borrado_no_se_reusa(cliente):
    cliente.post("/exposiciones", json=IMPORTACION)
    cliente.delete("/exposiciones/1")
    assert cliente.post("/exposiciones", json=IMPORTACION).json()["id"] == 2
