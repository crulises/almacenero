"""Los parámetros del normalizador (corte 26) vienen de la base, no de archivos."""

import pytest

from etl.comun.normalizar import Entrada, normalizar
from etl.comun.parametros import Parametros, fijar_parametros, parametros


def test_sin_parametros_cargados_falla_con_un_error_claro():
    vigentes = parametros()
    fijar_parametros(None)
    try:
        with pytest.raises(RuntimeError, match="sin cargar"):
            normalizar(Entrada("Aceite Girasol 1 l"))
    finally:
        fijar_parametros(vigentes)


def test_la_carga_inicial_trae_lo_que_estaba_en_los_archivos():
    p = parametros()
    assert p.marcas["nestle"] == "Nestlé" or "nestle" in p.marcas
    assert p.envases["bot"] == "botella"
    assert "spray" in p.envases_en_nombre and "pet" in p.envases_al_final
    assert p.abreviaturas["p/"] == "para"
    assert "cep" in p.abreviaturas_contexto and "cep" in p.ambiguas  # contextual y ambigua
    assert "desc" in p.ambiguas and "desc" not in p.abreviaturas
    assert "Lysoform" in p.marcas_prioritarias


def test_un_parametro_editado_cambia_el_resultado():
    vigentes = parametros()
    sin = normalizar(Entrada("Cafe xyzq 500 g"))
    p = Parametros.desde_filas(
        marcas=[],
        prioritarias=[],
        envases=[],
        abreviaturas=[("xyzq", "molido", None, False)],
    )
    fijar_parametros(p)
    try:
        con = normalizar(Entrada("Cafe xyzq 500 g"))
    finally:
        fijar_parametros(vigentes)
    assert "xyzq" in sin.nombre.lower() and "molido" not in sin.nombre.lower()
    assert "molido" in con.nombre.lower() and "xyzq" not in con.nombre.lower()


def test_ambigua_sin_expansion_marca_abreviado():
    vigentes = parametros()
    fijar_parametros(
        Parametros.desde_filas(
            marcas=[],
            prioritarias=[],
            envases=[],
            abreviaturas=[("zzz", None, None, True), ("yyy", None, None, True)],
        )
    )
    try:
        s = normalizar(Entrada("Producto zzz yyy 1 kg"))
    finally:
        fijar_parametros(vigentes)
    assert "abreviado" in s.motivos
