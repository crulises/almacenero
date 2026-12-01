"""Parámetros del normalizador (corte 26): envases, marcas y abreviaturas.

La fuente de verdad es la base (tablas `tipos_envase`, `envases_codigos`, `marcas_alias`,
`marcas_prioritarias` y `abreviaturas`), que se edita desde el panel. El normalizador sigue siendo
una función pura: no lee la base, usa el `Parametros` que se le fijó con `fijar_parametros()`.
El ETL lo carga al conectarse (`etl.comun.catalogo.conectar`).
"""

import re
import unicodedata
from dataclasses import dataclass
from typing import Any


def clave(texto: str) -> str:
    """Minúsculas, sin acentos ni signos: «Nestlé.» y «NESTLE» dan la misma clave."""
    s = unicodedata.normalize("NFKD", texto)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]", "", s.lower())


@dataclass(frozen=True)
class Parametros:
    marcas: dict[str, str]  # clave del alias -> marca canónica
    claves_de_marca: dict[str, frozenset[str]]  # marca canónica -> claves de todos sus alias
    marcas_prioritarias: frozenset[str]
    envases: dict[str, str]  # código -> presentación
    envases_en_nombre: dict[str, str]  # palabra suelta en el nombre -> presentación
    envases_al_final: frozenset[str]  # palabras que se sacan del final aunque no haya tamaño
    abreviaturas: dict[str, str]  # inequívocas: token -> expansión
    # con contexto: token -> (expansión, grupos); se expande si TODOS los grupos tienen al menos
    # una de sus palabras en el nombre.
    abreviaturas_contexto: dict[str, tuple[str, tuple[frozenset[str], ...]]]
    ambiguas: frozenset[str]

    @classmethod
    def desde_filas(
        cls,
        *,
        marcas: list[tuple[str, str]],  # (alias, marca)
        prioritarias: list[str],
        envases: list[tuple[str, str, int]],  # (código, presentación, en_nombre)
        abreviaturas: list[
            tuple[str, str | None, str | None, bool]
        ],  # token, expansión, contexto, ambigua
    ) -> "Parametros":
        por_clave = {clave(a): m for a, m in marcas if clave(a)}
        por_marca: dict[str, set[str]] = {}
        for k, m in por_clave.items():
            por_marca.setdefault(m, set()).add(k)
        simples: dict[str, str] = {}
        contextuales: dict[str, tuple[str, tuple[frozenset[str], ...]]] = {}
        ambiguas: set[str] = set()
        for token, expansion, contexto, ambigua in abreviaturas:
            t = token.strip().lower()
            if ambigua:
                ambiguas.add(t)
            if not expansion:
                continue
            if contexto:
                grupos = tuple(
                    frozenset(clave(w) for w in g.split("|")) for g in contexto.split("+")
                )
                contextuales[t] = (expansion.strip(), grupos)
            else:
                simples[t] = expansion.strip()
        return cls(
            marcas=por_clave,
            claves_de_marca={m: frozenset(v) for m, v in por_marca.items()},
            marcas_prioritarias=frozenset(p.strip() for p in prioritarias),
            envases={c: p for c, p, _ in envases},
            envases_en_nombre={c: p for c, p, e in envases if e in (1, 2)},
            envases_al_final=frozenset(c for c, _, e in envases if e == 2),
            abreviaturas=simples,
            abreviaturas_contexto=contextuales,
            ambiguas=frozenset(ambiguas),
        )


_actuales: Parametros | None = None


def fijar_parametros(p: Parametros | None) -> None:
    global _actuales
    _actuales = p


def parametros() -> Parametros:
    if _actuales is None:
        raise RuntimeError(
            "Parámetros del normalizador sin cargar: llamá a `await cargar_parametros(conn)` "
            "(el ETL lo hace al conectarse) o a `fijar_parametros()`."
        )
    return _actuales


async def leer_parametros(conn: Any) -> Parametros:
    """Lee los parámetros vigentes de la base (conexión asyncpg), sin fijarlos."""
    marcas = await conn.fetch("select alias, marca from marcas_alias")
    prior = await conn.fetch("select marca from marcas_prioritarias")
    envases = await conn.fetch(
        "select c.codigo, t.nombre, c.en_nombre from envases_codigos c "
        "join tipos_envase t on t.id = c.tipo_envase_id"
    )
    abrev = await conn.fetch("select token, expansion, contexto, ambigua from abreviaturas")
    return Parametros.desde_filas(
        marcas=[(r["alias"], r["marca"]) for r in marcas],
        prioritarias=[r["marca"] for r in prior],
        envases=[(r["codigo"], r["nombre"], r["en_nombre"]) for r in envases],
        abreviaturas=[(r["token"], r["expansion"], r["contexto"], r["ambigua"]) for r in abrev],
    )


async def cargar_parametros(conn: Any) -> Parametros:
    """Lee los parámetros de la base y los deja fijados para el normalizador."""
    p = await leer_parametros(conn)
    fijar_parametros(p)
    return p
