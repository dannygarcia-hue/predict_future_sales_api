"""Pruebas del endpoint de estado."""


def test_health_dice_que_el_modelo_esta_cargado(cliente):
    """El inciso 1.d pide que informe de las dos cosas, no solo de que vive."""
    respuesta = cliente.get("/health")
    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo["estado"] == "ok"
    assert cuerpo["modelo_cargado"] is True


def test_health_devuelve_503_si_el_modelo_no_cargo(cliente_sin_modelo):
    """Un 200 con el modelo roto seria enganoso para un orquestador."""
    respuesta = cliente_sin_modelo.get("/health")
    assert respuesta.status_code == 503
    cuerpo = respuesta.json()
    assert cuerpo["modelo_cargado"] is False
    assert "FileNotFoundError" in cuerpo["detalle"]


def test_el_servicio_arranca_aunque_el_modelo_falle(cliente_sin_modelo):
    """Un proceso en pie que se declara degradado es diagnosticable."""
    assert cliente_sin_modelo.get("/openapi.json").status_code == 200


def test_predecir_sin_modelo_da_503(cliente_sin_modelo):
    """No puede predecir, y lo dice con el codigo que corresponde."""
    respuesta = cliente_sin_modelo.post(
        "/predict_one_row", json={"shop_id": 5, "item_id": 5037}
    )
    assert respuesta.status_code == 503
