"""Modelo de clientes (RF13).

Al registrar una reparación (CU-04) el cliente se toma del catálogo o se da de alta en
ese momento; así sus datos quedan almacenados una sola vez y se puede consultar su
historial de equipos. La reparación guarda además una copia del nombre y teléfono para
que los reportes y comprobantes conserven lo que se capturó.
"""

from __future__ import annotations

from gamestar.modulos.inventario.servicios import normalizar
from gamestar.modulos.reportes_bitacora.bitacora import registrar as bitacora
from gamestar.nucleo import db
from gamestar.nucleo.errores import ErrorValidacion
from gamestar.nucleo.reglas import NOMBRE_ESTADO
from gamestar.nucleo.servicios import ADMINISTRADOR, AMBOS, servicio

CAMPOS = ("c.idCliente, c.nombre, c.telefono, c.correo, c.notas, c.fechaRegistro, "
          "(SELECT COUNT(*) FROM reparacion r WHERE r.idCliente = c.idCliente) AS reparaciones, "
          "(SELECT MAX(r.fechaIngreso) FROM reparacion r WHERE r.idCliente = c.idCliente) AS ultimaVisita")


def _solo_digitos(texto: str) -> str:
    return "".join(ch for ch in str(texto or "") if ch.isdigit())


def _datos(nombre, telefono, correo="", notas=""):
    nombre = db.texto(nombre, "Nombre del cliente", 100)
    telefono = db.texto(telefono, "Teléfono de contacto", 20)
    if not _solo_digitos(telefono):
        raise ErrorValidacion("Teléfono de contacto: escribe al menos un número.")
    correo = db.texto(correo, "Correo", 100, obligatorio=False)
    if correo and ("@" not in correo or correo.startswith("@") or correo.endswith("@")):
        raise ErrorValidacion("Correo: escribe una dirección válida (ejemplo@dominio.com) o déjalo vacío.")
    notas = db.texto(notas, "Notas", 300, obligatorio=False)
    return nombre, telefono, correo, notas


def obtener_cliente(con, id_cliente) -> dict:
    c = db.fila(con.execute(f"SELECT {CAMPOS} FROM cliente c WHERE c.idCliente = ?",
                            (db.entero(id_cliente, "Cliente", 1),)))
    if not c:
        raise ErrorValidacion("El cliente seleccionado no existe.")
    return c


def resolver_cliente(con, id_cliente, nombre: str, telefono: str) -> int:
    """Cliente de una reparación nueva: el elegido del catálogo o uno con el mismo nombre y
    teléfono; si no hay, se registra."""
    if id_cliente not in (None, "", 0):
        return obtener_cliente(con, id_cliente)["idCliente"]
    tel = _solo_digitos(telefono)
    for c in con.execute("SELECT idCliente, nombre, telefono FROM cliente"):
        if _solo_digitos(c["telefono"]) == tel and normalizar(c["nombre"]) == normalizar(nombre):
            return c["idCliente"]
    return con.execute("INSERT INTO cliente (nombre, telefono, fechaRegistro) VALUES (?,?,?)",
                       (nombre, telefono, db.ahora())).lastrowid


def _filtrar(filas, texto):
    buscado = normalizar(texto)
    if not buscado:
        return filas
    digitos = _solo_digitos(buscado)
    return [c for c in filas if buscado in normalizar(c["nombre"]) or buscado in normalizar(c["correo"])
            or (digitos and digitos in _solo_digitos(c["telefono"]))]


@servicio("clientes.buscar", roles=AMBOS)
def buscar(ctx, texto="", limite=8):
    """Sugerencias por nombre, teléfono o correo (cliente frecuente al registrar reparación)."""
    filas = db.filas(ctx.con.execute(f"SELECT {CAMPOS} FROM cliente c ORDER BY c.nombre COLLATE NOCASE"))
    return _filtrar(filas, texto)[:max(1, min(200, db.entero(limite, "Límite", 1)))]


@servicio("clientes.listar", roles=[ADMINISTRADOR])
def listar(ctx, texto=""):
    filas = db.filas(ctx.con.execute(f"SELECT {CAMPOS} FROM cliente c ORDER BY c.nombre COLLATE NOCASE"))
    return _filtrar(filas, texto)


@servicio("clientes.obtener", roles=AMBOS)
def obtener(ctx, idCliente):
    """Datos del cliente y su historial de reparaciones (equipos recibidos)."""
    c = obtener_cliente(ctx.con, idCliente)
    c["historial"] = db.filas(ctx.con.execute(
        "SELECT r.idReparacion, r.equipo, r.falla, r.estado, r.fechaIngreso, r.fechaEntrega, s.nombre AS sucursal "
        "FROM reparacion r JOIN sucursal s ON s.idSucursal = r.idSucursal WHERE r.idCliente = ? "
        "ORDER BY r.fechaIngreso DESC, r.idReparacion DESC", (c["idCliente"],)))
    for r in c["historial"]:
        r["nombreEstado"] = NOMBRE_ESTADO[r["estado"]]
    return c


@servicio("clientes.registrar", roles=AMBOS, escritura=True)
def registrar(ctx, nombre, telefono, correo="", notas=""):
    nombre, telefono, correo, notas = _datos(nombre, telefono, correo, notas)
    cur = ctx.con.execute("INSERT INTO cliente (nombre, telefono, correo, notas, fechaRegistro) VALUES (?,?,?,?,?)",
                          (nombre, telefono, correo, notas, db.ahora()))
    bitacora(ctx.con, ctx.id_usuario, f"Registrar cliente #{cur.lastrowid} ({nombre})", "Cliente")
    return obtener_cliente(ctx.con, cur.lastrowid)


@servicio("clientes.modificar", roles=[ADMINISTRADOR], escritura=True)
def modificar(ctx, idCliente, nombre, telefono, correo="", notas=""):
    """Actualiza el cliente y la copia de nombre/teléfono de sus reparaciones, para que la
    consulta de reparaciones muestre el contacto vigente."""
    c = obtener_cliente(ctx.con, idCliente)
    nombre, telefono, correo, notas = _datos(nombre, telefono, correo, notas)
    ctx.con.execute("UPDATE cliente SET nombre = ?, telefono = ?, correo = ?, notas = ? WHERE idCliente = ?",
                    (nombre, telefono, correo, notas, c["idCliente"]))
    ctx.con.execute("UPDATE reparacion SET cliente = ?, telefono = ? WHERE idCliente = ?",
                    (nombre, telefono, c["idCliente"]))
    bitacora(ctx.con, ctx.id_usuario, f"Modificar cliente #{c['idCliente']} ({nombre})", "Cliente")
    return obtener_cliente(ctx.con, c["idCliente"])


@servicio("clientes.eliminar", roles=[ADMINISTRADOR], escritura=True)
def eliminar(ctx, idCliente):
    """Solo se elimina un cliente sin reparaciones: el historial de reparaciones se conserva."""
    c = obtener_cliente(ctx.con, idCliente)
    if c["reparaciones"]:
        raise ErrorValidacion(f"No se puede eliminar a «{c['nombre']}»: tiene {c['reparaciones']} reparación(es) "
                              "registradas y su historial se conserva.")
    ctx.con.execute("DELETE FROM cliente WHERE idCliente = ?", (c["idCliente"],))
    bitacora(ctx.con, ctx.id_usuario, f"Eliminar cliente #{c['idCliente']} ({c['nombre']})", "Cliente")
    return {"idCliente": c["idCliente"]}
