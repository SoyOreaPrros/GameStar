"""Lógica de negocio de reparaciones.

Las reparaciones no se borran: el historial se conserva (resultado 4 de la evaluación
del prototipo pide mantenerlo al menos una semana).
"""

from __future__ import annotations

from gamestar.modulos.clientes.servicios import obtener_cliente, resolver_cliente
from gamestar.modulos.inventario.servicios import normalizar, salida
from gamestar.modulos.reportes_bitacora.bitacora import registrar as bitacora
from gamestar.nucleo import db
from gamestar.nucleo.errores import ErrorValidacion
from gamestar.nucleo.reglas import ESTADOS_REPARACION, NOMBRE_ESTADO
from gamestar.nucleo.servicios import ADMINISTRADOR, AMBOS, EMPLEADO, servicio

CAMPOS = ("r.idReparacion, r.cliente, r.telefono, r.equipo, r.falla, r.estado, r.fechaIngreso, r.fechaEntrega, "
          "r.idUsuario, u.nombre AS usuario, r.idSucursal, s.nombre AS sucursal, r.idCliente")
DESDE = "FROM reparacion r JOIN usuario u ON u.idUsuario = r.idUsuario JOIN sucursal s ON s.idSucursal = r.idSucursal"


def _con_nombre_estado(r: dict) -> dict:
    r["nombreEstado"] = NOMBRE_ESTADO[r["estado"]]
    return r


def _reparacion(con, id_reparacion) -> dict:
    r = db.fila(con.execute(f"SELECT {CAMPOS} {DESDE} WHERE r.idReparacion = ?",
                            (db.entero(id_reparacion, "Reparación", 1),)))
    if not r:
        raise ErrorValidacion("La reparación seleccionada no existe.")
    r["refacciones"] = db.filas(con.execute(
        "SELECT ru.idRefaccionUsada, ru.idProducto, p.nombre, ru.cantidad FROM refaccionusada ru "
        "JOIN producto p ON p.idProducto = ru.idProducto WHERE ru.idReparacion = ? ORDER BY ru.idRefaccionUsada",
        (r["idReparacion"],)))
    return _con_nombre_estado(r)


def _de_mi_sucursal(ctx, r: dict) -> dict:
    """El empleado atiende las reparaciones recibidas en la sucursal de su computadora: las
    refacciones se descuentan de ese inventario y el equipo se entrega en ese local."""
    if ctx.usuario["rol"] == EMPLEADO and r["idSucursal"] != ctx.id_sucursal:
        raise ErrorValidacion(f"La reparación #{r['idReparacion']} se recibió en {r['sucursal']}; "
                              "atiéndela desde la computadora de esa sucursal.")
    return r


@servicio("reparaciones.registrar", roles=[EMPLEADO], escritura=True)
def registrar(ctx, cliente="", telefono="", equipo="", falla="", idCliente=None):
    """CU-04: datos del cliente (RF13), teléfono de contacto, equipo recibido (RF14) y falla
    reportada. Se guarda en estado PENDIENTE con su fecha de ingreso, ligada al usuario y a
    la sucursal de la computadora. Si se elige un cliente del catálogo (``idCliente``) se
    usan sus datos; si no, el cliente se reutiliza o se da de alta automáticamente."""
    if idCliente not in (None, "", 0):
        c = obtener_cliente(ctx.con, idCliente)
        cliente, telefono = c["nombre"], c["telefono"]
    faltan = [n for n, v in (("Datos del cliente", cliente), ("Teléfono de contacto", telefono),
                             ("Datos del equipo", equipo), ("Diagnóstico o falla", falla)) if not str(v or "").strip()]
    if faltan:  # excepción 5.1 del CU-04
        raise ErrorValidacion("Faltan datos obligatorios: " + ", ".join(faltan) + ".")
    cliente = db.texto(cliente, "Datos del cliente", 100)
    telefono = db.texto(telefono, "Teléfono de contacto", 20)
    equipo = db.texto(equipo, "Datos del equipo", 100)
    falla = db.texto(falla, "Diagnóstico o falla", 500)
    id_cliente = resolver_cliente(ctx.con, idCliente, cliente, telefono)
    cur = ctx.con.execute(
        "INSERT INTO reparacion (cliente, telefono, equipo, falla, estado, fechaIngreso, idUsuario, idSucursal, "
        "idCliente) VALUES (?,?,?,?,?,?,?,?,?)", (cliente, telefono, equipo, falla, "PENDIENTE", db.ahora(),
                                                  ctx.id_usuario, ctx.id_sucursal, id_cliente))
    bitacora(ctx.con, ctx.id_usuario, f"Registrar reparación #{cur.lastrowid}", "Reparacion")
    return _reparacion(ctx.con, cur.lastrowid)


@servicio("reparaciones.buscar", roles=AMBOS)
def buscar(ctx, texto="", limite=20):
    """Localizar una reparación por folio, cliente, teléfono o equipo (CU-05 y CU-06, paso 1).
    El empleado solo ve las reparaciones de la sucursal de su computadora."""
    sql, params = f"SELECT {CAMPOS} {DESDE}", []
    if ctx.usuario["rol"] == EMPLEADO:
        sql += " WHERE r.idSucursal = ?"
        params.append(ctx.id_sucursal)
    filas = [_con_nombre_estado(r) for r in db.filas(ctx.con.execute(
        sql + " ORDER BY r.fechaIngreso DESC, r.idReparacion DESC", params))]
    buscado = normalizar(texto)
    if buscado.startswith("#"):  # búsqueda por folio
        filas = [r for r in filas if buscado[1:].strip() == str(r["idReparacion"])]
    elif buscado:
        filas = [r for r in filas if buscado == str(r["idReparacion"]) or
                 any(buscado in normalizar(r[c]) for c in ("cliente", "telefono", "equipo"))]
    return filas[:max(1, min(200, db.entero(limite, "Límite", 1)))]


@servicio("reparaciones.obtener", roles=AMBOS)
def obtener(ctx, idReparacion):
    r = _reparacion(ctx.con, idReparacion)
    return _de_mi_sucursal(ctx, r) if ctx.usuario["rol"] == EMPLEADO else r


@servicio("reparaciones.listar", roles=[ADMINISTRADOR])
def listar(ctx, estado=None, idSucursal=None, texto="", pendientesEntrega=False):
    """CU-14 / RF16: reparaciones con cliente, teléfono, equipo, estado y fechas. Filtros
    opcionales por estado, sucursal (local 1 / local 2), texto y equipos por entregar."""
    sql, params = f"SELECT {CAMPOS} {DESDE} WHERE 1 = 1", []
    if estado not in (None, ""):
        estado = str(estado).strip().upper()
        if estado not in ESTADOS_REPARACION:
            raise ErrorValidacion("Estado no reconocido: elige pendiente, en proceso o terminada.")
        sql += " AND r.estado = ?"
        params.append(estado)
    if idSucursal not in (None, "", 0):
        sql += " AND r.idSucursal = ?"
        params.append(db.entero(idSucursal, "Sucursal", 1))
    if pendientesEntrega:
        sql += " AND r.estado = 'TERMINADA' AND r.fechaEntrega IS NULL"
    filas = [_con_nombre_estado(r) for r in db.filas(ctx.con.execute(
        sql + " ORDER BY r.fechaIngreso DESC, r.idReparacion DESC", params))]
    buscado = normalizar(texto)
    if buscado:
        filas = [r for r in filas if buscado.lstrip("#") == str(r["idReparacion"]) or
                 any(buscado in normalizar(r[c]) for c in ("cliente", "telefono", "equipo"))]
    return filas


@servicio("reparaciones.actualizar_estado", roles=[EMPLEADO], escritura=True)
def actualizar_estado(ctx, idReparacion, estado):
    """CU-05 / RF15: solo estados reconocidos (RFBD10); queda en la bitácora (RNF04)."""
    r = _de_mi_sucursal(ctx, _reparacion(ctx.con, idReparacion))
    estado = str(estado or "").strip().upper()
    if estado not in ESTADOS_REPARACION:  # excepción 3.1
        raise ErrorValidacion("Estado no reconocido: elige pendiente, en proceso o terminada.")
    ctx.con.execute("UPDATE reparacion SET estado = ? WHERE idReparacion = ?", (estado, r["idReparacion"]))
    bitacora(ctx.con, ctx.id_usuario,
             f"Cambiar estado de reparación #{r['idReparacion']}: {r['estado']} -> {estado}", "Reparacion")
    return _reparacion(ctx.con, r["idReparacion"])


@servicio("reparaciones.refacciones_disponibles", roles=[EMPLEADO])
def refacciones_disponibles(ctx, idReparacion, texto=""):
    """Productos con existencia en la sucursal que recibió el equipo."""
    r = _de_mi_sucursal(ctx, _reparacion(ctx.con, idReparacion))
    filas = db.filas(ctx.con.execute(
        "SELECT p.idProducto, p.nombre, i.existencia FROM inventario i JOIN producto p ON p.idProducto = i.idProducto "
        "WHERE i.idSucursal = ? AND i.existencia > 0 ORDER BY p.nombre COLLATE NOCASE", (r["idSucursal"],)))
    buscado = normalizar(texto)
    return [f for f in filas if buscado in normalizar(f["nombre"])] if buscado else filas


@servicio("reparaciones.registrar_refaccion", roles=[EMPLEADO], escritura=True)
def registrar_refaccion(ctx, idReparacion, idProducto, cantidad):
    """Flujo alterno 2.1 del CU-05: la pieza usada se descuenta del inventario de la sucursal
    de la reparación (RFBD08) y genera su movimiento de salida (RFBD07)."""
    r = _de_mi_sucursal(ctx, _reparacion(ctx.con, idReparacion))
    pid = db.entero(idProducto, "Producto", 1)
    cantidad = db.entero(cantidad, "Cantidad", 1)
    resultado = salida(ctx.con, pid, r["idSucursal"], cantidad)  # valida producto y existencias
    ctx.con.execute("INSERT INTO refaccionusada (idReparacion, idProducto, cantidad) VALUES (?,?,?)",
                    (r["idReparacion"], pid, cantidad))
    bitacora(ctx.con, ctx.id_usuario, f"Refacción usada en reparación #{r['idReparacion']}: "
                                      f"{cantidad} u. de producto #{pid}", "Inventario")
    return _reparacion(ctx.con, r["idReparacion"]) | {"existenciaRestante": resultado["existencia"],
                                                        "stockBajo": resultado["stockBajo"]}


def _fecha(valor) -> str:
    return db.fecha(valor, "Fecha de entrega", obligatorio=True)


@servicio("reparaciones.registrar_entrega", roles=[EMPLEADO], escritura=True)
def registrar_entrega(ctx, idReparacion, fechaEntrega):
    """CU-06 / RF17: solo se registra la entrega si la reparación está terminada."""
    r = _de_mi_sucursal(ctx, _reparacion(ctx.con, idReparacion))
    if r["estado"] != "TERMINADA":  # excepción 1.1
        raise ErrorValidacion("La entrega solo se registra si la reparación está terminada.")
    fecha = _fecha(fechaEntrega)
    if fecha < r["fechaIngreso"][:10]:
        raise ErrorValidacion(f"La fecha de entrega no puede ser anterior al ingreso ({r['fechaIngreso'][:10]}).")
    ctx.con.execute("UPDATE reparacion SET fechaEntrega = ? WHERE idReparacion = ?", (fecha, r["idReparacion"]))
    bitacora(ctx.con, ctx.id_usuario, f"Registrar entrega de reparación #{r['idReparacion']} ({fecha})", "Reparacion")
    return _reparacion(ctx.con, r["idReparacion"])
