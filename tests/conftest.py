"""Clientes de prueba del servicio.

El modelo viaja dentro del repositorio, asi que las pruebas lo cargan de
verdad: no hay nada que simular ni que saltarse. Tarda 0.8 s, por eso el
cliente tiene alcance de modulo.
"""

from fastapi.testclient import TestClient
import pytest

from app.configuracion import obtener_configuracion
from app.main import crear_app


@pytest.fixture(scope="module")
def cliente():
    """Un cliente contra el servicio con su modelo cargado.

    Yields:
        El cliente de pruebas.
    """
    obtener_configuracion.cache_clear()
    with TestClient(crear_app()) as c:
        yield c
    obtener_configuracion.cache_clear()


@pytest.fixture
def cliente_sin_modelo(monkeypatch, tmp_path):
    """Un cliente cuyo modelo no se pudo cargar.

    Sirve para comprobar que el servicio arranca igual y lo declara, en vez
    de morir en el arranque sin dejar ver por que.

    Yields:
        El cliente de pruebas degradado.
    """
    monkeypatch.setenv("RUTA_MODELO", str(tmp_path / "no_existe.pkl"))
    obtener_configuracion.cache_clear()
    with TestClient(crear_app()) as c:
        yield c
    obtener_configuracion.cache_clear()
