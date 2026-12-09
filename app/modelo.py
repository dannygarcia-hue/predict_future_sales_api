"""Carga del pipeline y generacion de predicciones.

El `.pkl` se deserializa **una sola vez**, al arrancar el servicio (inciso
1.c del enunciado). Tarda 0.8 s y predecir 1 000 pares tarda 0.36 s, asi que
cargarlo en cada peticion seria el grueso del tiempo de respuesta.

El modelo no rechaza valores raros. El 48 % de los pares que hay que predecir
no tiene historial, asi que un producto que el pipeline nunca vio no es un
error del cliente: es el caso normal. Se **advierte en el registro** y se
responde igual, como pide el inciso 1.i.
"""

from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

# Orden canonico de las columnas que recibe el pipeline. No es cosmetico:
# cuando un operador declara sus nombres de salida, scikit-learn los reasigna
# POR POSICION. Con las columnas en otro orden el pipeline no falla, no avisa
# y devuelve predicciones plausibles y equivocadas. Le costo al Proyecto #2
# un modelo que predecia casi cero para todo.
ORDEN_CANONICO = ["date_block_num", "shop_id", "item_id"]


class Motor:
    """El pipeline cargado y lo que hace falta para auditar sus entradas.

    Attributes:
        pipeline: El pipeline completo, listo para predecir.
        tiendas: Identificadores de tienda vistos en el entrenamiento.
        productos: Identificadores de producto del catalogo aprendido.
    """

    def __init__(self, pipeline: Any) -> None:
        """Guarda el pipeline y extrae de el los catalogos aprendidos.

        Args:
            pipeline: Pipeline deserializado del `.pkl`.
        """
        self.pipeline = pipeline
        self.tiendas, self.productos = _catalogos(pipeline)

    def predecir(
        self, filas: list[dict[str, Any]], mes_por_defecto: int
    ) -> np.ndarray:
        """Predice las ventas mensuales de una lista de pares.

        Args:
            filas: Un diccionario por par, con `shop_id`, `item_id` y
                opcionalmente `date_block_num`.
            mes_por_defecto: Mes a usar cuando no se envia.

        Returns:
            Un arreglo con una prediccion por fila, en el mismo orden.
        """
        entrada = pd.DataFrame(
            [
                {
                    "date_block_num": (
                        mes_por_defecto
                        if fila.get("date_block_num") is None
                        else fila["date_block_num"]
                    ),
                    "shop_id": fila["shop_id"],
                    "item_id": fila["item_id"],
                }
                for fila in filas
            ]
        )[ORDEN_CANONICO].astype("int64")
        return np.asarray(self.pipeline.predict(entrada), dtype="float64")

    def advertencias(self, fila: dict[str, Any]) -> list[str]:
        """Enumera lo que merece quedar registrado sobre una fila.

        No son errores: son avisos. El servicio responde igual.

        Que falte `date_block_num` no entra aqui: es el caso normal, no
        una anomalia de la fila, y se registra una vez por peticion.

        Args:
            fila: El par tal como llego.

        Returns:
            Las advertencias encontradas, posiblemente ninguna.
        """
        avisos = []
        if self.tiendas and fila["shop_id"] not in self.tiendas:
            avisos.append(f"shop_id {fila['shop_id']} no visto en el ajuste")
        if self.productos and fila["item_id"] not in self.productos:
            avisos.append(f"item_id {fila['item_id']} no visto en el ajuste")
        return avisos


def cargar(ruta: Path) -> Motor:
    """Deserializa el pipeline y lo envuelve en un motor.

    Args:
        ruta: Ruta del `.pkl` del pipeline completo.

    Returns:
        El motor listo para predecir.

    Raises:
        FileNotFoundError: Si el archivo no existe.
    """
    if not ruta.is_file():
        raise FileNotFoundError(f"No existe el modelo en {ruta}")
    return Motor(joblib.load(ruta))


def _catalogos(pipeline: Any) -> tuple[set[int], set[int]]:
    """Saca del propio artefacto los identificadores que conoce.

    Se leen del paso `catalogos`, que guardo las tablas dentro del `.pkl` al
    ajustarse. Preguntarselas al artefacto evita mantener aqui una copia que
    se desincronizaria en cuanto se promoviera otro modelo.

    Args:
        pipeline: Pipeline deserializado.

    Returns:
        Los identificadores de tienda y de producto conocidos. Conjuntos
        vacios si la estructura del pipeline no es la esperada, en cuyo caso
        se pierden las advertencias pero el servicio sigue prediciendo.
    """
    try:
        paso = pipeline.named_steps["caracteristicas"].named_steps["catalogos"]
        return (
            set(paso.shops_["shop_id"].tolist()),
            set(paso.items_["item_id"].tolist()),
        )
    except (AttributeError, KeyError, TypeError):
        return set(), set()
