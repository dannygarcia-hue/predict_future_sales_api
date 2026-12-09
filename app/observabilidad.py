"""Registro de lo que hace el servicio.

El inciso 1.i del enunciado pide un archivo `logs/api.log` con cada solicitud
y sus advertencias. Se escribe **ademas** por la salida estandar, porque un
proceso dentro de un contenedor se lee desde ahi.
"""

import logging
from pathlib import Path
import sys

NOMBRE = "api"
FORMATO = "%(asctime)s | %(levelname)-8s | %(message)s"
FECHA = "%Y-%m-%d %H:%M:%S"


def configurar(carpeta: Path, nivel: str) -> logging.Logger:
    """Deja el registro escribiendo en el archivo y en la salida estandar.

    Args:
        carpeta: Carpeta donde crear `api.log`.
        nivel: Nivel de registro, por ejemplo `INFO`.

    Returns:
        El registrador del servicio.
    """
    carpeta.mkdir(parents=True, exist_ok=True)
    registro = logging.getLogger(NOMBRE)
    registro.setLevel(nivel)
    registro.handlers.clear()
    registro.propagate = False

    formato = logging.Formatter(FORMATO, datefmt=FECHA)
    archivo = logging.FileHandler(carpeta / "api.log", encoding="utf-8")
    archivo.setFormatter(formato)
    consola = logging.StreamHandler(sys.stdout)
    consola.setFormatter(formato)
    registro.addHandler(archivo)
    registro.addHandler(consola)
    return registro


def obtener() -> logging.Logger:
    """Devuelve el registrador ya configurado.

    Returns:
        El registrador del servicio.
    """
    return logging.getLogger(NOMBRE)
