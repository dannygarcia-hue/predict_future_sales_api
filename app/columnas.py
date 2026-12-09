"""Las columnas de entrada que acepta el servicio.

Se declaran aqui, en un solo sitio, porque alimentan tres cosas a la vez: el
esquema de Pydantic, la tabla del README (inciso 1.e del enunciado) y la
documentacion de OpenAPI. Mantenerlas en un unico lugar evita que las tres se
desincronicen.

Son **tres**, no las ocho del ejemplo ilustrativo del enunciado, y la razon
esta medida: el pipeline de este proyecto recibe `shop_id` e `item_id` y
deriva por dentro la categoria, el calendario, los rezagos y las medias
moviles, a partir de tablas que guardo al entrenarse. El enunciado ya lo
anticipa: "las columnas reales dependen del pipeline de cada grupo".
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Columna:
    """Una columna del contrato de entrada.

    Attributes:
        nombre: Nombre exacto que espera el pipeline.
        tipo: Tipo JSON admitido.
        obligatoria: Si debe venir en el cuerpo de la peticion.
        descripcion: Que representa, en lenguaje de negocio.
        valores: Valores validos u observados en el entrenamiento.
    """

    nombre: str
    tipo: str
    obligatoria: bool
    descripcion: str
    valores: str


COLUMNAS: tuple[Columna, ...] = (
    Columna(
        nombre="shop_id",
        tipo="entero",
        obligatoria=True,
        descripcion="Identificador de la tienda.",
        valores="0 a 59 en el entrenamiento; 42 de ellas aparecen en test.",
    ),
    Columna(
        nombre="item_id",
        tipo="entero",
        obligatoria=True,
        descripcion="Identificador del producto.",
        valores="0 a 22169 en el catalogo; 21807 con ventas registradas.",
    ),
    Columna(
        nombre="date_block_num",
        tipo="entero o nulo",
        obligatoria=False,
        descripcion=(
            "Mes consecutivo a predecir. 0 es enero de 2013, asi que 34 es "
            "noviembre de 2015, el mes de la competencia."
        ),
        valores="0 a 34. Si falta o viene nulo, se asume 34.",
    ),
)

OBLIGATORIAS: tuple[str, ...] = tuple(
    c.nombre for c in COLUMNAS if c.obligatoria
)
