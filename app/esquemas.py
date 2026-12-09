"""Modelos de entrada y salida del servicio.

El esquema de entrada ignora las columnas que no conoce, como pide el inciso
1.e del enunciado: "las columnas adicionales se ignoran". El pipeline las
descartaria igual, y rechazarlas obligaria al cliente a limpiar el JSON antes
de enviarlo.
"""

from pydantic import BaseModel, ConfigDict, Field


class PeticionPrediccion(BaseModel):
    """Un par tienda-producto del que se quiere predecir la venta mensual.

    `date_block_num` es opcional porque el pipeline lo rellena con el mes de
    la competencia cuando falta. `shop_id` e `item_id` no lo son: no son
    caracteristicas que se puedan imputar, sino las **claves** con las que el
    pipeline cruza sus catalogos y su historial. Sin ellas no hay nada que
    predecir.
    """

    model_config = ConfigDict(extra="ignore")

    shop_id: int = Field(description="Identificador de la tienda.")
    item_id: int = Field(description="Identificador del producto.")
    date_block_num: int | None = Field(
        default=None,
        description=(
            "Mes consecutivo a predecir; 0 es enero de 2013. Si falta o "
            "viene nulo, se asume 34 (noviembre de 2015)."
        ),
    )


class RespuestaPrediccion(BaseModel):
    """Respuesta de `/predict_one_row`."""

    uuid: str = Field(description="Identificador unico de la solicitud.")
    item_cnt_month: float = Field(
        description="Unidades que se estima vender en el mes."
    )
    timestamp: str = Field(
        description="Fecha y hora de la solicitud, YYYY-MM-DD HH:MM:SS."
    )


class ResultadoLote(BaseModel):
    """Un elemento de la respuesta de `/predict_multiple_rows`.

    Hay exactamente uno por fila enviada y **en el mismo orden**, asi que se
    pueden emparejar por posicion. Una fila que no cumple el contrato no
    detiene el lote: vuelve con `item_cnt_month` nulo y el motivo en `error`.
    """

    uuid: str = Field(
        description="Identificador de la solicitud; igual en todo el lote."
    )
    item_cnt_month: float | None = Field(
        description="Unidades estimadas, o nulo si la fila fallo."
    )
    timestamp: str = Field(
        description="El mismo para todo el lote, YYYY-MM-DD HH:MM:SS."
    )
    error: str | None = Field(
        default=None, description="Motivo del fallo, o nulo si no lo hubo."
    )


class RespuestaSalud(BaseModel):
    """Respuesta de `/health`."""

    estado: str = Field(description="`ok` o `degradado`.")
    modelo_cargado: bool = Field(
        description="Si el pipeline se deserializo correctamente."
    )
    version: str = Field(description="Version del servicio.")
    detalle: str | None = Field(
        default=None, description="Causa, cuando el modelo no esta cargado."
    )
