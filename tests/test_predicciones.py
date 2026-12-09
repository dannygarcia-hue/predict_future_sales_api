"""Pruebas de los dos endpoints de prediccion.

Las que mas valen son las del lote: el inciso 1.g exige que **una fila
invalida no detenga las demas**, que es justo lo contrario de lo que hace el
comportamiento por omision de Pydantic cuando se tipa el cuerpo como una
lista de modelos. Si alguien lo "simplifica" algun dia, estas pruebas lo
paran.
"""

import re

from fastapi.testclient import TestClient
import pytest

from app.configuracion import obtener_configuracion
from app.main import crear_app

FORMATO_FECHA = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")
UN_PAR = {"shop_id": 5, "item_id": 5037}


# ------------------------------------------------------------- una sola fila
def test_predice_una_fila(cliente):
    """El camino feliz, con la forma de respuesta del inciso 1.f."""
    respuesta = cliente.post("/predict_one_row", json=UN_PAR)
    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert set(cuerpo) == {"uuid", "item_cnt_month", "timestamp"}
    assert isinstance(cuerpo["item_cnt_month"], float)
    assert FORMATO_FECHA.match(cuerpo["timestamp"])


def test_falta_una_columna_obligatoria(cliente):
    """422 con `detail`, que es la forma que pide el inciso 1.h."""
    respuesta = cliente.post("/predict_one_row", json={"shop_id": 5})
    assert respuesta.status_code == 422
    assert "detail" in respuesta.json()


def test_una_columna_numerica_con_texto(cliente):
    """El otro caso de 422 que nombra el inciso 1.h."""
    respuesta = cliente.post(
        "/predict_one_row", json={"shop_id": "cinco", "item_id": 5037}
    )
    assert respuesta.status_code == 422


def test_las_columnas_adicionales_se_ignoran(cliente):
    """El inciso 1.e lo pide: el pipeline las descartaria igual."""
    respuesta = cliente.post(
        "/predict_one_row", json={**UN_PAR, "item_price": 899.0, "lag_1": 3}
    )
    assert respuesta.status_code == 200


def test_el_mes_es_opcional_y_vale_lo_mismo_que_el_por_defecto(cliente):
    """Omitirlo, enviarlo nulo o enviar 34 deben dar el mismo numero."""
    sin_mes = cliente.post("/predict_one_row", json=UN_PAR).json()
    nulo = cliente.post(
        "/predict_one_row", json={**UN_PAR, "date_block_num": None}
    ).json()
    explicito = cliente.post(
        "/predict_one_row", json={**UN_PAR, "date_block_num": 34}
    ).json()
    assert sin_mes["item_cnt_month"] == nulo["item_cnt_month"]
    assert sin_mes["item_cnt_month"] == explicito["item_cnt_month"]


def test_un_id_no_visto_no_es_un_error(cliente):
    """El 48 % de los pares a predecir no tiene historial.

    El inciso 1.i es explicito: el API no rechaza valores raros, advierte en
    el registro y responde igual.
    """
    respuesta = cliente.post(
        "/predict_one_row", json={"shop_id": 5, "item_id": 999999}
    )
    assert respuesta.status_code == 200


def test_la_prediccion_cae_en_el_rango_de_la_competencia(cliente):
    """Kaggle recorta el objetivo a [0, 20] y el modelo entreno asi.

    Devolver unidades negativas seria incoherente con el modelo que las
    produjo, y un numero negativo de unidades no significa nada para negocio.
    """
    pares = [{"shop_id": 5, "item_id": 5037 + i} for i in range(50)]
    valores = [
        fila["item_cnt_month"]
        for fila in cliente.post("/predict_multiple_rows", json=pares).json()
    ]
    assert all(0.0 <= v <= 20.0 for v in valores)


# -------------------------------------------------------------------- lote
def test_el_lote_devuelve_uno_por_fila_y_en_orden(cliente):
    """Se pueden emparejar por posicion, como dice el inciso 1.g."""
    pares = [UN_PAR, {"shop_id": 5, "item_id": 5320}, UN_PAR]
    cuerpo = cliente.post("/predict_multiple_rows", json=pares).json()
    assert len(cuerpo) == 3
    assert cuerpo[0]["item_cnt_month"] == cuerpo[2]["item_cnt_month"]


def test_el_lote_comparte_una_sola_marca_de_tiempo(cliente):
    """El inciso 1.g lo pide explicitamente."""
    pares = [UN_PAR] * 3
    cuerpo = cliente.post("/predict_multiple_rows", json=pares).json()
    assert len({fila["timestamp"] for fila in cuerpo}) == 1


def test_una_fila_invalida_no_detiene_el_lote(cliente):
    """La prueba que define el endpoint.

    Tirar 999 predicciones buenas por una fila mal formada no ayuda a nadie.
    """
    pares = [UN_PAR, {"shop_id": 5}, UN_PAR]
    respuesta = cliente.post("/predict_multiple_rows", json=pares)
    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo[0]["item_cnt_month"] is not None
    assert cuerpo[1]["item_cnt_month"] is None
    assert "item_id" in cuerpo[1]["error"]
    assert cuerpo[2]["item_cnt_month"] is not None


def test_una_fila_que_no_es_un_objeto_tampoco_detiene_el_lote(cliente):
    """Un elemento suelto es un problema de esa fila, no del cuerpo."""
    cuerpo = cliente.post("/predict_multiple_rows", json=[UN_PAR, 42]).json()
    assert cuerpo[0]["item_cnt_month"] is not None
    assert cuerpo[1]["error"] == "la fila no es un objeto JSON"


def test_la_fila_buena_no_trae_error(cliente):
    """El campo `error` viene nulo cuando no lo hubo."""
    cuerpo = cliente.post("/predict_multiple_rows", json=[UN_PAR]).json()
    assert cuerpo[0]["error"] is None


def test_un_cuerpo_que_no_es_arreglo_da_422(cliente):
    """Primero de los tres casos de 422 global del inciso 1.g."""
    respuesta = cliente.post("/predict_multiple_rows", json=UN_PAR)
    assert respuesta.status_code == 422


def test_un_lote_vacio_da_422(cliente):
    """Segundo caso."""
    respuesta = cliente.post("/predict_multiple_rows", json=[])
    assert respuesta.status_code == 422


def test_un_lote_demasiado_grande_da_422(cliente):
    """Tercer caso: el enunciado fija el tope en 1 000 pares."""
    respuesta = cliente.post("/predict_multiple_rows", json=[UN_PAR] * 1001)
    assert respuesta.status_code == 422
    assert "1000" in respuesta.json()["detail"]


def test_el_tope_del_lote_se_puede_configurar(monkeypatch):
    """`MAXIMO_DE_FILAS` manda, para no tener que tocar codigo."""
    monkeypatch.setenv("MAXIMO_DE_FILAS", "2")
    obtener_configuracion.cache_clear()
    with TestClient(crear_app()) as cliente:
        assert (
            cliente.post(
                "/predict_multiple_rows", json=[UN_PAR] * 2
            ).status_code
            == 200
        )
        assert (
            cliente.post(
                "/predict_multiple_rows", json=[UN_PAR] * 3
            ).status_code
            == 422
        )
    obtener_configuracion.cache_clear()


# ------------------------------------------------------------ documentacion
@pytest.mark.parametrize("ruta", ["/openapi.json", "/docs"])
def test_la_documentacion_esta_publicada(cliente, ruta):
    """El inciso 1.c pide Swagger disponible en `/docs`."""
    assert cliente.get(ruta).status_code == 200


def test_el_lote_se_documenta_como_un_arreglo(cliente):
    """Quien lea `/docs` debe ver el contrato real, no un arreglo opaco."""
    esquema = cliente.get("/openapi.json").json()
    cuerpo = esquema["paths"]["/predict_multiple_rows"]["post"]["requestBody"]
    arreglo = cuerpo["content"]["application/json"]["schema"]
    assert arreglo["type"] == "array"
    assert arreglo["items"]["$ref"].endswith("PeticionPrediccion")
