"""Los dos endpoints de prediccion.

La diferencia de trato entre los dos no es una inconsistencia, es el inciso
1.g del enunciado: en el lote, **una fila invalida no detiene las demas**.
Una fila mal formada vuelve con su motivo en `error` y las otras 999 se
predicen igual, porque tirar un lote entero por una fila rara no ayuda a
nadie. En la peticion de una sola fila no hay nada que salvar, asi que el
contrato se valida de la forma habitual y el fallo es un 422.
"""

from datetime import datetime
import math
from typing import Annotated, Any
from uuid import uuid4

from fastapi import APIRouter, Body, HTTPException, Request, status
from pydantic import ValidationError

from app.configuracion import Configuracion, obtener_configuracion
from app.esquemas import (
    PeticionPrediccion,
    RespuestaPrediccion,
    ResultadoLote,
)
from app.modelo import Motor
from app.observabilidad import obtener

router = APIRouter(tags=["predicciones"])

# El cuerpo del lote se declara en OpenAPI con el contrato real, aunque en
# ejecucion se acepte cualquier arreglo: asi `/docs` ensena que se espera, y
# una fila mal formada sigue pudiendo responderse con su motivo en vez de
# tumbar la peticion entera.
ESQUEMA_DEL_LOTE: dict[str, Any] = {
    "requestBody": {
        "required": True,
        "content": {
            "application/json": {
                "schema": {
                    "type": "array",
                    "minItems": 1,
                    "items": {
                        "$ref": "#/components/schemas/PeticionPrediccion"
                    },
                }
            }
        },
    }
}


def _ahora() -> str:
    """Devuelve la fecha y hora actuales en el formato del enunciado.

    Returns:
        La marca de tiempo como `YYYY-MM-DD HH:MM:SS`.
    """
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _motor(request: Request) -> Motor:
    """Recupera el motor cargado al arrancar.

    Args:
        request: Peticion en curso.

    Returns:
        El motor de prediccion.

    Raises:
        HTTPException: 503 si el modelo no esta cargado.
    """
    motor = getattr(request.app.state, "motor", None)
    if motor is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="El modelo no esta cargado; el servicio no puede predecir",
        )
    return motor


def _acotar(valor: float, config: Configuracion) -> tuple[float, str | None]:
    """Lleva la prediccion al rango con el que se entreno el modelo.

    La competencia recorta el objetivo real a [0, 20] y el Proyecto #2
    entreno contra ese objetivo recortado. Devolver unidades negativas seria
    incoherente con el modelo que las produjo, asi que se acota y **se deja
    constancia en el registro**, que es lo que pide el inciso 1.i.

    Args:
        valor: Prediccion cruda del pipeline.
        config: Configuracion con los limites plausibles.

    El recorte se aplica siempre, pero **solo se advierte cuando el desvio
    es material**. La mayor parte de los pares no tiene historial y el modelo
    devuelve para ellos valores minusculos a ambos lados del cero: registrar
    un -0.0016 como anomalia llenaria el archivo de ruido y escondería las
    desviaciones que si importan.

    Args:
        valor: Prediccion cruda del pipeline.
        config: Configuracion con los limites y la tolerancia.

    Returns:
        El valor acotado y, si el desvio supera la tolerancia, la advertencia.
    """
    acotado = min(max(valor, config.minimo_plausible), config.maximo_plausible)
    desvio = abs(acotado - valor)
    if desvio > config.tolerancia_rango:
        return acotado, (
            f"prediccion {valor:.4f} fuera del rango "
            f"[{config.minimo_plausible:g}, {config.maximo_plausible:g}]"
        )
    return acotado, None


def _resumir(error: ValidationError) -> str:
    """Convierte un error de validacion en una frase corta.

    Args:
        error: Error levantado por Pydantic.

    Returns:
        Las causas, separadas por punto y coma.
    """
    partes = []
    for detalle in error.errors():
        campo = ".".join(str(p) for p in detalle["loc"]) or "cuerpo"
        partes.append(f"{campo}: {detalle['msg']}")
    return "; ".join(partes)


@router.post(
    "/predict_one_row",
    response_model=RespuestaPrediccion,
    summary="Predice la venta mensual de un par tienda-producto",
)
def predecir_una_fila(
    request: Request, peticion: PeticionPrediccion
) -> RespuestaPrediccion:
    """Predice las unidades que vendera un producto en una tienda.

    Args:
        request: Peticion en curso.
        peticion: El par tienda-producto.

    Returns:
        La prediccion, con su identificador y su marca de tiempo.

    Raises:
        HTTPException: 500 si la prediccion no es un numero finito; 503 si el
            modelo no esta cargado.
    """
    motor = _motor(request)
    config = obtener_configuracion()
    registro = obtener()
    fila = peticion.model_dump()
    identificador = str(uuid4())

    avisos = motor.advertencias(fila)
    if fila.get("date_block_num") is None:
        avisos.append(
            f"date_block_num ausente: se asume {config.mes_por_defecto}"
        )
    valor = float(motor.predecir([fila], config.mes_por_defecto)[0])
    if not math.isfinite(valor):
        registro.error(f"{identificador} | prediccion no finita | {fila}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="El modelo genero un valor no numerico o infinito",
        )

    valor, aviso = _acotar(valor, config)
    if aviso:
        avisos.append(aviso)
    registro.info(
        f"{identificador} | /predict_one_row | shop={fila['shop_id']} "
        f"item={fila['item_id']} | item_cnt_month={valor:.4f}"
    )
    for texto in avisos:
        registro.warning(f"{identificador} | {texto}")

    return RespuestaPrediccion(
        uuid=identificador,
        item_cnt_month=round(valor, 4),
        timestamp=_ahora(),
    )


@router.post(
    "/predict_multiple_rows",
    response_model=list[ResultadoLote],
    summary="Predice la venta mensual de 1 a 1000 pares",
    openapi_extra=ESQUEMA_DEL_LOTE,
)
def predecir_varias_filas(
    request: Request, cuerpo: Annotated[list[Any], Body()]
) -> list[ResultadoLote]:
    """Predice un lote de pares tienda-producto.

    Args:
        request: Peticion en curso.
        cuerpo: Arreglo JSON con un par por elemento.

    Returns:
        Un resultado por fila enviada y en el mismo orden.

    Raises:
        HTTPException: 422 si el lote esta vacio o excede el maximo; 503 si
            el modelo no esta cargado.
    """
    motor = _motor(request)
    config = obtener_configuracion()
    registro = obtener()

    if not cuerpo:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="El lote esta vacio: envie al menos un par",
        )
    if len(cuerpo) > config.maximo_de_filas:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                f"El lote trae {len(cuerpo)} pares y el maximo es "
                f"{config.maximo_de_filas}"
            ),
        )

    marca = _ahora()
    # Un solo identificador para todo el lote. El inciso 1.i pide registrar
    # "cada solicitud con su uuid", y la solicitud es la peticion, no la
    # fila: con un uuid por fila, mil filas serian mil lineas de registro y
    # el uuid que ve el usuario no se podria rastrear sin leerlas todas. Las
    # advertencias llevan ademas el indice de la fila que las provoco.
    identificador = str(uuid4())
    filas: list[dict[str, Any] | None] = []
    errores: list[str | None] = []
    for elemento in cuerpo:
        if not isinstance(elemento, dict):
            filas.append(None)
            errores.append("la fila no es un objeto JSON")
            continue
        try:
            validada = PeticionPrediccion.model_validate(elemento)
            filas.append(validada.model_dump())
            errores.append(None)
        except ValidationError as error:
            filas.append(None)
            errores.append(_resumir(error))

    validas = [f for f in filas if f is not None]
    predichas = (
        motor.predecir(validas, config.mes_por_defecto) if validas else []
    )

    resultados: list[ResultadoLote] = []
    siguiente = 0
    rechazadas = 0
    for indice, (fila, error) in enumerate(zip(filas, errores, strict=True)):
        if fila is None:
            rechazadas += 1
            registro.warning(
                f"{identificador} | fila {indice} rechazada | {error}"
            )
            resultados.append(
                ResultadoLote(
                    uuid=identificador,
                    item_cnt_month=None,
                    timestamp=marca,
                    error=error,
                )
            )
            continue

        valor = float(predichas[siguiente])
        siguiente += 1
        if not math.isfinite(valor):
            registro.error(
                f"{identificador} | fila {indice} | prediccion no finita"
            )
            resultados.append(
                ResultadoLote(
                    uuid=identificador,
                    item_cnt_month=None,
                    timestamp=marca,
                    error="el modelo genero un valor no numerico o infinito",
                )
            )
            continue

        avisos = motor.advertencias(fila)
        valor, aviso = _acotar(valor, config)
        if aviso:
            avisos.append(aviso)
        for texto in avisos:
            registro.warning(f"{identificador} | fila {indice} | {texto}")
        resultados.append(
            ResultadoLote(
                uuid=identificador,
                item_cnt_month=round(valor, 4),
                timestamp=marca,
                error=None,
            )
        )

    sin_mes = sum(1 for f in validas if f.get("date_block_num") is None)
    if sin_mes:
        registro.warning(
            f"{identificador} | {sin_mes} filas sin date_block_num: se "
            f"asume {config.mes_por_defecto}"
        )
    registro.info(
        f"{identificador} | /predict_multiple_rows | "
        f"recibidas={len(cuerpo)} predichas={len(validas)} "
        f"rechazadas={rechazadas}"
    )
    return resultados
