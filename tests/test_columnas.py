"""Pruebas del contrato de entrada."""

from app.columnas import COLUMNAS, OBLIGATORIAS


def test_el_contrato_son_tres_columnas():
    """El pipeline recibe las claves y deriva el resto por dentro.

    Si alguna vez el pipeline pidiera mas columnas, esta prueba falla y
    obliga a actualizar la tabla del README, que es justo lo que el inciso
    1.e exige documentar.
    """
    assert [c.nombre for c in COLUMNAS] == [
        "shop_id",
        "item_id",
        "date_block_num",
    ]


def test_las_claves_del_cruce_son_obligatorias():
    """`date_block_num` se puede omitir; las dos claves, no.

    No son caracteristicas imputables: son las columnas con las que el
    pipeline cruza sus catalogos y su historial.
    """
    assert OBLIGATORIAS == ("shop_id", "item_id")


def test_cada_columna_esta_documentada():
    """La tabla del README se genera de aqui: no puede tener huecos."""
    for columna in COLUMNAS:
        assert columna.descripcion.strip()
        assert columna.valores.strip()
