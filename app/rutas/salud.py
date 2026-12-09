"""Comprobacion de estado del servicio."""

from fastapi import APIRouter, Request, Response, status

from app import __version__
from app.esquemas import RespuestaSalud

router = APIRouter(tags=["operacion"])


@router.get("/health", response_model=RespuestaSalud)
def salud(request: Request, response: Response) -> RespuestaSalud:
    """Indica si el servicio esta activo y si el modelo quedo cargado.

    Devuelve 503 cuando el pipeline no pudo deserializarse: el proceso esta
    vivo, pero no puede predecir, y un 200 en ese estado seria enganoso.

    Args:
        request: Peticion, de la que se lee el estado de la aplicacion.
        response: Respuesta, para ajustar el codigo cuando hay degradacion.

    Returns:
        El estado del servicio y del modelo.
    """
    motor = getattr(request.app.state, "motor", None)
    if motor is None:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return RespuestaSalud(
            estado="degradado",
            modelo_cargado=False,
            version=__version__,
            detalle=getattr(request.app.state, "error_modelo", None),
        )
    return RespuestaSalud(
        estado="ok", modelo_cargado=True, version=__version__
    )
