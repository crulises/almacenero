"""Filtros del catálogo del panel: los usa la lista de productos y la asignación en masa de
categorías (corte 25), así lo que el admin ve es exactamente lo que se asigna."""

from uuid import UUID

from pydantic import BaseModel, Field

from app.api.v1.admin.consulta import Consulta, escapar_like


class FiltrosProductos(BaseModel):
    q: str | None = Field(default=None, max_length=100)  # nombre, marca o EAN
    origen: str | None = Field(default=None, pattern="^(off|sepa|manual)$")
    con_conflictos: bool = False
    estado: str | None = Field(
        default=None, pattern="^(completo|parcial|dudoso|descartado|sin_evaluar)$"
    )
    # `sin_categoria` no está guardado en `calidad_motivos`: se calcula (corte 25).
    motivo: str | None = Field(default=None, max_length=40, pattern="^[a-z_]+$")
    marca: str | None = Field(default=None, max_length=100)
    sin_categoria: bool = False
    sin_esta_categoria: UUID | None = None


_SIN_CATEGORIA = "not exists (select 1 from productos_categorias pc where pc.producto_id = p.id)"


def construir(f: FiltrosProductos) -> Consulta:
    c = Consulta()
    if f.origen:
        c.donde("p.origen = {}", f.origen)
    if f.q and f.q.strip():
        t = c.param(f"%{escapar_like(f.q.strip().lower())}%")
        c.condiciones.append(
            f"(lower(p.nombre) like {t} or lower(coalesce(p.marca, '')) like {t} or p.ean like {t})"
        )
    if f.con_conflictos:
        c.condiciones.append(
            "exists (select 1 from conflictos_catalogo c "
            "where c.ean = p.ean and c.estado = 'pendiente')"
        )
    if f.estado == "sin_evaluar":
        c.condiciones.append("p.estado_calidad is null")
    elif f.estado:
        c.donde("p.estado_calidad = {}", f.estado)
    if f.motivo == "sin_categoria" or f.sin_categoria:
        c.condiciones.append(_SIN_CATEGORIA)
    if f.motivo and f.motivo != "sin_categoria":
        c.donde("{} = any (p.calidad_motivos)", f.motivo)
    if f.marca and f.marca.strip():
        c.donde("lower(p.marca) = {}", f.marca.strip().lower())
    if f.sin_esta_categoria:
        c.donde(
            "not exists (select 1 from productos_categorias pc "
            "where pc.producto_id = p.id and pc.categoria_id = {})",
            f.sin_esta_categoria,
        )
    return c
