"""Modelo de configuración: datos de las sucursales (SUCURSAL: nombre y dirección en el
modelo de dominio 1.3.2) e información general del sistema."""

from __future__ import annotations

from gamestar.modulos.reportes_bitacora.bitacora import registrar as bitacora
from gamestar.nucleo import db
from gamestar.nucleo.errores import ErrorValidacion
from gamestar.nucleo.servicios import ADMINISTRADOR, servicio


@servicio("sucursales.modificar", roles=[ADMINISTRADOR], escritura=True)
def modificar_sucursal(ctx, idSucursal, nombre, direccion=""):
    id_sucursal = db.entero(idSucursal, "Sucursal", 1)
    actual = db.fila(ctx.con.execute("SELECT idSucursal, nombre FROM sucursal WHERE idSucursal = ?", (id_sucursal,)))
    if not actual:
        raise ErrorValidacion("Sucursal: selecciona una sucursal registrada.")
    nombre = db.texto(nombre, "Nombre de la sucursal", 60)
    direccion = db.texto(direccion, "Dirección", 150, obligatorio=False)
    if ctx.con.execute("SELECT 1 FROM sucursal WHERE nombre = ? COLLATE NOCASE AND idSucursal <> ?",
                       (nombre, id_sucursal)).fetchone():
        raise ErrorValidacion("Ya existe otra sucursal con ese nombre.")
    ctx.con.execute("UPDATE sucursal SET nombre = ?, direccion = ? WHERE idSucursal = ?", (nombre, direccion, id_sucursal))
    bitacora(ctx.con, ctx.id_usuario, f"Modificar sucursal #{id_sucursal} ({actual['nombre']} -> {nombre})", "Sucursal")
    return db.fila(ctx.con.execute("SELECT idSucursal, nombre, direccion FROM sucursal WHERE idSucursal = ?",
                                   (id_sucursal,)))


@servicio("configuracion.resumen", roles=[ADMINISTRADOR])
def resumen(ctx):
    """Cifras generales por sucursal para el tablero de Configuración."""
    sucursales = db.filas(ctx.con.execute("SELECT idSucursal, nombre, direccion FROM sucursal ORDER BY idSucursal"))
    for s in sucursales:
        sid = s["idSucursal"]
        s["usuarios"] = ctx.con.execute("SELECT COUNT(*) FROM usuario WHERE idSucursal = ? AND activo = 1",
                                        (sid,)).fetchone()[0]
        s["ventasHoy"] = ctx.con.execute("SELECT COUNT(*) FROM venta WHERE idSucursal = ? AND substr(fecha,1,10) = ?",
                                         (sid, db.hoy())).fetchone()[0]
        s["reparacionesAbiertas"] = ctx.con.execute(
            "SELECT COUNT(*) FROM reparacion WHERE idSucursal = ? AND (estado <> 'TERMINADA' OR fechaEntrega IS NULL)",
            (sid,)).fetchone()[0]
    return {
        "sucursales": sucursales,
        "clientes": ctx.con.execute("SELECT COUNT(*) FROM cliente").fetchone()[0],
        "productos": ctx.con.execute("SELECT COUNT(*) FROM producto").fetchone()[0],
    }
