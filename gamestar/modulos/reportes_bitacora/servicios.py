"""Modelo de reportes (CU-15, RF22–RF24), estadística de productos más vendidos y
consulta de la bitácora de auditoría (RNF04).

Los reportes aceptan filtros opcionales por sucursal (local 1 / local 2) y, en ventas y
reparaciones, por rango de fechas.
"""

from __future__ import annotations

from gamestar.nucleo import db
from gamestar.nucleo.errores import ErrorValidacion
from gamestar.nucleo.reglas import NOMBRE_ESTADO, es_stock_bajo
from gamestar.nucleo.servicios import ADMINISTRADOR, servicio

TIPOS_REPORTE = ("INVENTARIO", "VENTAS", "REPARACIONES")


def _sucursales(con, id_sucursal=None):
    sql, params = "SELECT idSucursal, nombre FROM sucursal", []
    if id_sucursal:
        sql += " WHERE idSucursal = ?"
        params.append(id_sucursal)
    return db.filas(con.execute(sql + " ORDER BY idSucursal", params))


def _inventario(con, id_sucursal=None, desde="", hasta=""):
    sucursales = _sucursales(con, id_sucursal)
    productos = db.filas(con.execute(
        "SELECT p.idProducto, p.nombre, c.nombre AS categoria, p.precio, p.stockMinimo FROM producto p "
        "JOIN categoria c ON c.idCategoria = p.idCategoria ORDER BY p.nombre COLLATE NOCASE"))
    existencias = {(r["idProducto"], r["idSucursal"]): r["existencia"]
                   for r in db.filas(con.execute("SELECT idProducto, idSucursal, existencia FROM inventario"))}
    columnas = (["Producto", "Categoría", "Precio"] + [f"Existencia · {s['nombre']}" for s in sucursales]
                + ["Stock mínimo", "Estado"])
    filas, bajos, unidades, valor = [], 0, 0, 0
    for p in productos:
        exis = [existencias.get((p["idProducto"], s["idSucursal"]), 0) for s in sucursales]
        bajo = any(es_stock_bajo(e, p["stockMinimo"]) for e in exis)
        bajos += bajo
        unidades += sum(exis)
        valor += sum(exis) * p["precio"]
        filas.append([p["nombre"], p["categoria"], db.de_centavos(p["precio"]), *exis, p["stockMinimo"],
                      "Stock bajo" if bajo else "—"])
    resumen = [("Productos", str(len(productos))), ("Con stock bajo", str(bajos)),
               ("Unidades en existencia", str(unidades)), ("Valor del inventario", db.de_centavos(valor))]
    return columnas, filas, resumen


def _ventas(con, id_sucursal=None, desde="", hasta=""):
    where, params = " WHERE 1 = 1", []
    if id_sucursal:
        where += " AND v.idSucursal = ?"
        params.append(id_sucursal)
    extra, p = db.rango_fechas(desde, hasta, "v.fecha")
    ventas = db.filas(con.execute(
        "SELECT v.idVenta, v.fecha, u.nombre AS usuario, s.idSucursal, s.nombre AS sucursal, v.total, "
        "(SELECT SUM(cantidad) FROM detalleventa d WHERE d.idVenta = v.idVenta) AS unidades "
        "FROM venta v JOIN usuario u ON u.idUsuario = v.idUsuario JOIN sucursal s ON s.idSucursal = v.idSucursal"
        f"{where}{extra} ORDER BY v.fecha DESC, v.idVenta DESC", params + p))
    columnas = ["Folio", "Fecha", "Usuario", "Sucursal", "Unidades", "Total"]
    filas = [[v["idVenta"], v["fecha"], v["usuario"], v["sucursal"], v["unidades"] or 0, db.de_centavos(v["total"])]
             for v in ventas]
    total = sum(v["total"] for v in ventas)
    resumen = [("Ventas", str(len(ventas))), ("Unidades vendidas", str(sum(v["unidades"] or 0 for v in ventas))),
               ("Total vendido", db.de_centavos(total)),
               ("Ticket promedio", db.de_centavos(total // len(ventas)) if ventas else "0.00")]
    if not id_sucursal:  # desempeño por local (RF23)
        for s in _sucursales(con):
            suma = sum(v["total"] for v in ventas if v["idSucursal"] == s["idSucursal"])
            resumen.append((f"Total · {s['nombre']}", db.de_centavos(suma)))
    return columnas, filas, resumen


def _reparaciones(con, id_sucursal=None, desde="", hasta=""):
    where, params = " WHERE 1 = 1", []
    if id_sucursal:
        where += " AND r.idSucursal = ?"
        params.append(id_sucursal)
    extra, p = db.rango_fechas(desde, hasta, "r.fechaIngreso")
    reps = db.filas(con.execute(
        "SELECT r.idReparacion, r.cliente, r.telefono, r.equipo, r.estado, r.fechaIngreso, r.fechaEntrega, "
        "s.nombre AS sucursal FROM reparacion r JOIN sucursal s ON s.idSucursal = r.idSucursal"
        f"{where}{extra} ORDER BY r.fechaIngreso DESC, r.idReparacion DESC", params + p))
    columnas = ["Folio", "Cliente", "Teléfono", "Equipo", "Estado", "Sucursal", "Ingreso", "Entrega"]
    filas = [[r["idReparacion"], r["cliente"], r["telefono"], r["equipo"], NOMBRE_ESTADO[r["estado"]], r["sucursal"],
              r["fechaIngreso"], r["fechaEntrega"] or "—"] for r in reps]
    conteo = {e: sum(1 for r in reps if r["estado"] == e) for e in NOMBRE_ESTADO}
    resumen = [("Reparaciones", str(len(reps)))] + [(NOMBRE_ESTADO[e], str(n)) for e, n in conteo.items()] + \
              [("Entregadas", str(sum(1 for r in reps if r["fechaEntrega"]))),
               ("Por entregar", str(sum(1 for r in reps if r["estado"] == "TERMINADA" and not r["fechaEntrega"])))]
    return columnas, filas, resumen


GENERADORES = {"INVENTARIO": _inventario, "VENTAS": _ventas, "REPARACIONES": _reparaciones}


@servicio("reportes.generar", roles=[ADMINISTRADOR], escritura=True)
def generar(ctx, tipo, idSucursal=None, desde="", hasta=""):
    tipo = str(tipo or "").strip().upper()
    if tipo not in TIPOS_REPORTE:
        raise ErrorValidacion("Elige el tipo de reporte: inventario, ventas o reparaciones.")
    id_sucursal = None
    if idSucursal not in (None, "", 0):
        id_sucursal = db.entero(idSucursal, "Sucursal", 1)
        if not _sucursales(ctx.con, id_sucursal):
            raise ErrorValidacion("Sucursal: selecciona una sucursal registrada.")
    columnas, filas, resumen = GENERADORES[tipo](ctx.con, id_sucursal, desde, hasta)
    fecha = db.ahora()
    # RFBD09: el reporte queda vinculado a quien lo solicitó y a su fecha de generación.
    cur = ctx.con.execute("INSERT INTO reporte (tipo, fechaGeneracion, idUsuario) VALUES (?,?,?)",
                          (tipo, fecha, ctx.id_usuario))
    filtros = []
    if id_sucursal:
        filtros.append(_sucursales(ctx.con, id_sucursal)[0]["nombre"])
    else:
        filtros.append("Todas las sucursales")
    if tipo != "INVENTARIO" and (desde or hasta):
        filtros.append(f"{db.fecha(desde) or 'inicio'} a {db.fecha(hasta) or 'hoy'}")
    return {
        "idReporte": cur.lastrowid, "tipo": tipo, "fechaGeneracion": fecha, "solicitadoPor": ctx.usuario["nombre"],
        "columnas": columnas, "filas": filas, "resumen": resumen, "filtros": " · ".join(filtros),
        # Flujo alterno 3.1 del CU-15: sin datos se genera el reporte vacío con un aviso.
        "aviso": None if filas else "No hay datos registrados para este tipo de reporte.",
    }


@servicio("reportes.historial", roles=[ADMINISTRADOR])
def historial(ctx, limite=50):
    """Reportes generados (RFBD09): tipo, fecha y quién lo solicitó."""
    limite = max(1, min(1000, db.entero(limite, "Límite", 1)))
    return db.filas(ctx.con.execute(
        "SELECT r.idReporte, r.tipo, r.fechaGeneracion, u.nombre AS usuario FROM reporte r "
        "JOIN usuario u ON u.idUsuario = r.idUsuario ORDER BY r.idReporte DESC LIMIT ?", (limite,)))


@servicio("reportes.mas_vendidos", roles=[ADMINISTRADOR])
def mas_vendidos(ctx, limite=10, idSucursal=None):
    limite = max(1, min(100, db.entero(limite, "Límite", 1)))
    where, params = "", []
    if idSucursal not in (None, "", 0):
        where = " WHERE d.idVenta IN (SELECT idVenta FROM venta WHERE idSucursal = ?)"
        params.append(db.entero(idSucursal, "Sucursal", 1))
    return db.filas(ctx.con.execute(
        "SELECT p.idProducto, p.nombre, c.nombre AS categoria, SUM(d.cantidad) AS unidades "
        "FROM detalleventa d JOIN producto p ON p.idProducto = d.idProducto "
        f"JOIN categoria c ON c.idCategoria = p.idCategoria{where} "
        "GROUP BY p.idProducto ORDER BY unidades DESC, p.nombre COLLATE NOCASE LIMIT ?", params + [limite]))


@servicio("bitacora.consultar", roles=[ADMINISTRADOR])
def consultar_bitacora(ctx, texto="", entidad=None, desde="", hasta="", limite=500):
    """Solo lectura (RNF04): quién hizo qué y cuándo."""
    limite = max(1, min(5000, db.entero(limite, "Límite", 1)))
    sql, params = ("SELECT b.idBitacora, b.fecha, u.nombre AS usuario, u.usuarioAcceso, b.entidad, b.accion "
                   "FROM bitacora b JOIN usuario u ON u.idUsuario = b.idUsuario WHERE 1 = 1"), []
    if entidad not in (None, ""):
        sql += " AND b.entidad = ?"
        params.append(str(entidad))
    extra, p = db.rango_fechas(desde, hasta, "b.fecha")
    filas = db.filas(ctx.con.execute(sql + extra + " ORDER BY b.idBitacora DESC LIMIT ?", params + p + [limite]))
    buscado = str(texto or "").strip().lower()
    if buscado:
        filas = [f for f in filas if buscado in f["accion"].lower() or buscado in f["usuario"].lower()]
    return filas


@servicio("bitacora.entidades", roles=[ADMINISTRADOR])
def entidades_bitacora(ctx):
    return [f[0] for f in ctx.con.execute("SELECT DISTINCT entidad FROM bitacora ORDER BY entidad")]
