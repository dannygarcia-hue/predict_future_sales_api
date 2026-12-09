"""Fabrica de la aplicacion y ciclo de vida del servicio.

El pipeline se carga **una sola vez, al arrancar** (inciso 1.c). Si la carga
falla, la aplicacion arranca igual y `/health` responde 503 con la causa: un
proceso en pie que se declara degradado es mas facil de diagnosticar que uno
que muere en bucle y no deja ver por que.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import __version__
from app.columnas import COLUMNAS
from app.configuracion import obtener_configuracion
from app.modelo import cargar
from app.observabilidad import configurar
from app.rutas import predicciones, salud

DESCRIPCION = """
Predice las ventas mensuales (`item_cnt_month`) de un par tienda-producto
con el modelo del Proyecto #2 (Predict Future Sales, 1C Company).

**El contrato de entrada son tres columnas**, no las ocho del ejemplo del
enunciado: el pipeline deriva por dentro la categoria, el calendario, los
rezagos y las medias moviles a partir de tablas que guardo al entrenarse.

| Columna | Tipo | Obligatoria | Que es |
|---|---|---|---|
""" + "\n".join(
    f"| `{c.nombre}` | {c.tipo} | {'si' if c.obligatoria else 'no'} "
    f"| {c.descripcion} |"
    for c in COLUMNAS
)


@asynccontextmanager
async def ciclo_de_vida(app: FastAPI) -> AsyncIterator[None]:
    """Carga el modelo al arrancar y lo deja disponible en el estado.

    Args:
        app: La aplicacion que arranca.

    Yields:
        Nada: cede el control mientras el servicio esta en pie.
    """
    config = obtener_configuracion()
    registro = configurar(config.carpeta_logs, config.nivel_log)
    try:
        app.state.motor = cargar(config.ruta_modelo)
        app.state.error_modelo = None
        registro.info(
            f"modelo cargado desde {config.ruta_modelo} | "
            f"tiendas conocidas={len(app.state.motor.tiendas)} "
            f"productos conocidos={len(app.state.motor.productos)}"
        )
    except Exception as error:  # noqa: BLE001
        app.state.motor = None
        app.state.error_modelo = f"{type(error).__name__}: {error}"
        registro.error(f"no se pudo cargar el modelo: {error}")
    yield


def crear_app() -> FastAPI:
    """Construye la aplicacion con sus rutas montadas.

    Se usa una fabrica, y no una instancia creada al importar, para que las
    pruebas puedan levantar aplicaciones con distinta configuracion sin
    pelear con el estado global.

    Returns:
        La aplicacion lista para servir.
    """
    app = FastAPI(
        title="Predict Future Sales - API de prediccion",
        description=DESCRIPCION,
        version=__version__,
        lifespan=ciclo_de_vida,
    )
    app.include_router(salud.router)
    app.include_router(predicciones.router)
    return app


app = crear_app()
