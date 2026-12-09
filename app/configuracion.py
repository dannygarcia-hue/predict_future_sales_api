"""Configuracion del servicio, leida del entorno.

Todo tiene un valor por defecto que funciona en desarrollo: ninguna variable
es obligatoria. Se usa `os.getenv` y una dataclass inmutable memorizada en
vez de `pydantic-settings`, porque no hace falta una dependencia mas para
leer seis variables.
"""

from dataclasses import dataclass
from functools import lru_cache
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Configuracion:
    """Valores de configuracion del servicio.

    Attributes:
        ruta_modelo: Ruta del `.pkl` del pipeline completo.
        maximo_de_filas: Tope de pares por peticion en el lote.
        carpeta_logs: Carpeta donde se escribe `api.log`.
        nivel_log: Nivel de registro.
        mes_por_defecto: Mes que se asume cuando no se envia.
        minimo_plausible: Limite inferior de la prediccion.
        maximo_plausible: Limite superior de la prediccion.
        tolerancia_rango: Cuanto puede salirse una prediccion del rango
            antes de que se registre como anomala.
    """

    ruta_modelo: Path
    maximo_de_filas: int
    carpeta_logs: Path
    nivel_log: str
    mes_por_defecto: int
    minimo_plausible: float
    maximo_plausible: float
    tolerancia_rango: float


def _entero(nombre: str, por_defecto: int) -> int:
    """Lee un entero del entorno y descarta un valor inservible.

    Args:
        nombre: Nombre de la variable de entorno.
        por_defecto: Valor a usar si falta o no es un entero valido.

    Returns:
        El entero leido, o el valor por defecto.
    """
    try:
        valor = int(os.getenv(nombre, ""))
    except ValueError:
        return por_defecto
    return valor if valor > 0 else por_defecto


@lru_cache(maxsize=1)
def obtener_configuracion() -> Configuracion:
    """Construye la configuracion una sola vez por proceso.

    Returns:
        La configuracion efectiva del servicio.
    """
    return Configuracion(
        ruta_modelo=Path(
            os.getenv(
                "RUTA_MODELO", RAIZ / "modelos" / "pipeline_completo.pkl"
            )
        ),
        maximo_de_filas=_entero("MAXIMO_DE_FILAS", 1000),
        carpeta_logs=Path(os.getenv("CARPETA_LOGS", RAIZ / "logs")),
        nivel_log=os.getenv("NIVEL_LOG", "INFO").upper(),
        mes_por_defecto=_entero("MES_POR_DEFECTO", 34),
        minimo_plausible=float(os.getenv("MINIMO_PLAUSIBLE", "0")),
        maximo_plausible=float(os.getenv("MAXIMO_PLAUSIBLE", "20")),
        tolerancia_rango=float(os.getenv("TOLERANCIA_RANGO", "0.5")),
    )
