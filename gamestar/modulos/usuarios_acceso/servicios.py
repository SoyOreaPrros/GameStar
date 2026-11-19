"""Modelo de usuarios y acceso (RF18–RF21).

Además de los casos de uso CU-01 y CU-10 a CU-12, el administrador puede dar de baja
(desactivar) y reactivar usuarios desde Configuración → Usuarios y roles. Un usuario
inactivo no puede iniciar sesión y su sesión abierta se cierra en la siguiente llamada;
su historial (ventas, reparaciones, bitácora) se conserva.
"""

from __future__ import annotations

from gamestar.modulos.reportes_bitacora.bitacora import registrar as bitacora
from gamestar.nucleo import db, seguridad
from gamestar.nucleo.errores import ErrorValidacion
from gamestar.nucleo.servicios import ADMINISTRADOR, AMBOS, EMPLEADO, servicio, usuario_en_terminal

ROLES = (EMPLEADO, ADMINISTRADOR)  # RFBD02
NOMBRE_ROL = {EMPLEADO: "Empleado", ADMINISTRADOR: "Administrador"}
LARGO_MINIMO_CONTRASENA = 1  # el documento solo exige que sea obligatoria

CAMPOS = ("u.idUsuario, u.nombre, u.usuarioAcceso, u.rol, u.idSucursal, s.nombre AS sucursal, u.activo")
DESDE = "FROM usuario u JOIN sucursal s ON s.idSucursal = u.idSucursal"


def _usuario_publico(con, id_usuario: int) -> dict | None:
    u = db.fila(con.execute(f"SELECT {CAMPOS} {DESDE} WHERE u.idUsuario = ?", (id_usuario,)))
    if u:
        u["activo"] = bool(u["activo"])
    return u


def _validar_sucursal(con, id_sucursal) -> int:
    id_sucursal = db.entero(id_sucursal, "Sucursal", 1)
    if not con.execute("SELECT 1 FROM sucursal WHERE idSucursal = ?", (id_sucursal,)).fetchone():
        raise ErrorValidacion("Sucursal: selecciona una sucursal registrada.")
    return id_sucursal


def _validar_rol(rol) -> str:
    rol = str(rol or "").strip().upper()
    if rol not in ROLES:
        raise ErrorValidacion("Rol: solo se permite empleado o administrador.")
    return rol


def _validar_contrasena(contrasena) -> str:
    contrasena = db.texto(contrasena, "Contraseña", 255)
    if len(contrasena) < LARGO_MINIMO_CONTRASENA:
        raise ErrorValidacion(f"Contraseña: usa al menos {LARGO_MINIMO_CONTRASENA} caracteres.")
    return contrasena


def _validar_acceso_unico(con, usuario_acceso: str, excepto: int | None = None):
    fila = con.execute("SELECT idUsuario FROM usuario WHERE usuarioAcceso = ? COLLATE NOCASE", (usuario_acceso,)).fetchone()
    if fila and fila[0] != excepto:
        raise ErrorValidacion("El usuario de acceso ya existe. Elige otro.")


def _datos_usuario(con, nombre, usuario_acceso, id_sucursal):
    nombre = db.texto(nombre, "Nombre", 100)
    usuario_acceso = db.texto(usuario_acceso, "Usuario de acceso", 30)
    if any(c.isspace() for c in usuario_acceso):
        raise ErrorValidacion("Usuario de acceso: no debe contener espacios.")
    return nombre, usuario_acceso, _validar_sucursal(con, id_sucursal)


def _admins_activos(con) -> int:
    return con.execute("SELECT COUNT(*) FROM usuario WHERE rol = ? AND activo = 1", (ADMINISTRADOR,)).fetchone()[0]


def _sucursal_terminal(con, id_sucursal) -> int | None:
    """Sucursal configurada en la computadora que inicia sesión (local 1 o local 2)."""
    if id_sucursal in (None, "", 0, "0"):
        return None
    id_sucursal = db.entero(id_sucursal, "Sucursal de la terminal", 1)
    if not con.execute("SELECT 1 FROM sucursal WHERE idSucursal = ?", (id_sucursal,)).fetchone():
        raise ErrorValidacion(f"Esta computadora está configurada con la sucursal {id_sucursal}, que no existe. "
                              "Revisa la sección [terminal] de config.ini.")
    return id_sucursal


# ---------------------------------------------------------------------------
# Acceso (CU-01, RF18)
# ---------------------------------------------------------------------------
@servicio("usuarios.estado_inicial", publico=True)
def estado_inicial(ctx, idSucursal=None):
    """Indica si ya existe algún usuario (para la configuración del primer administrador) y
    el nombre de la sucursal de esta computadora."""
    hay = ctx.con.execute("SELECT COUNT(*) FROM usuario").fetchone()[0] > 0
    lista = sucursales(ctx)
    terminal = None
    if idSucursal not in (None, "", 0):
        terminal = next((s for s in lista if str(s["idSucursal"]) == str(idSucursal)), None)
    return {"hay_usuarios": hay, "sucursales": lista, "terminal": terminal}


@servicio("usuarios.crear_administrador_inicial", publico=True, escritura=True)
def crear_administrador_inicial(ctx, nombre, usuarioAcceso, contrasena, idSucursal):
    """Solo funciona cuando todavía no hay usuarios: crea la cuenta del dueño del local."""
    if ctx.con.execute("SELECT COUNT(*) FROM usuario").fetchone()[0] > 0:
        raise ErrorValidacion("El sistema ya tiene usuarios registrados.")
    nombre, usuarioAcceso, idSucursal = _datos_usuario(ctx.con, nombre, usuarioAcceso, idSucursal)
    contrasena = _validar_contrasena(contrasena)
    cur = ctx.con.execute("INSERT INTO usuario (nombre, usuarioAcceso, contrasena, rol, idSucursal) VALUES (?,?,?,?,?)",
                          (nombre, usuarioAcceso, seguridad.cifrar(contrasena), ADMINISTRADOR, idSucursal))
    return _usuario_publico(ctx.con, cur.lastrowid)


@servicio("usuarios.iniciar_sesion", publico=True)
def iniciar_sesion(ctx, usuarioAcceso, contrasena, idSucursal=None):
    """``idSucursal`` es la sucursal de la computadora (``[terminal]`` de config.ini): lo que
    se registre durante la sesión se asigna a ese local."""
    fila = db.fila(ctx.con.execute(
        "SELECT idUsuario, contrasena, activo FROM usuario WHERE usuarioAcceso = ? COLLATE NOCASE",
        (str(usuarioAcceso or "").strip(),)))
    if not fila or not seguridad.verificar(str(contrasena or ""), fila["contrasena"]):
        raise ErrorValidacion("Las credenciales ingresadas no son válidas.")  # excepción 4.1 del CU-01
    if not fila["activo"]:
        raise ErrorValidacion("Tu usuario está dado de baja. Pide al administrador que lo reactive.")
    terminal = _sucursal_terminal(ctx.con, idSucursal)
    usuario = usuario_en_terminal(ctx.con, fila["idUsuario"], terminal)
    return {"token": ctx.abrir_sesion(usuario["idUsuario"], terminal), "usuario": usuario}


@servicio("usuarios.cerrar_sesion")
def cerrar_sesion(ctx):
    ctx.cerrar_sesion()
    return True


@servicio("usuarios.sesion", roles=AMBOS)
def sesion(ctx):
    """Datos vigentes del usuario de la sesión (rol y sucursal de trabajo)."""
    return dict(ctx.usuario)


@servicio("usuarios.cambiar_contrasena", roles=AMBOS, escritura=True)
def cambiar_contrasena(ctx, actual, nueva):
    """Cualquier usuario puede cambiar su propia contraseña conociendo la actual."""
    guardada = ctx.con.execute("SELECT contrasena FROM usuario WHERE idUsuario = ?", (ctx.id_usuario,)).fetchone()[0]
    if not seguridad.verificar(str(actual or ""), guardada):
        raise ErrorValidacion("La contraseña actual no es correcta.")
    nueva = _validar_contrasena(nueva)
    ctx.con.execute("UPDATE usuario SET contrasena = ? WHERE idUsuario = ?", (seguridad.cifrar(nueva), ctx.id_usuario))
    bitacora(ctx.con, ctx.id_usuario, "Cambiar contraseña propia", "Usuario")
    return True


@servicio("usuarios.sucursales", publico=True)
def sucursales(ctx):
    return db.filas(ctx.con.execute("SELECT idSucursal, nombre, direccion FROM sucursal ORDER BY idSucursal"))


# ---------------------------------------------------------------------------
# Administración de usuarios (CU-10, CU-11, CU-12 · RF19, RF20, RF21)
# ---------------------------------------------------------------------------
@servicio("usuarios.listar", roles=[ADMINISTRADOR])
def listar(ctx, texto="", rol=None, idSucursal=None, incluirInactivos=True):
    sql, params = f"SELECT {CAMPOS} {DESDE} WHERE 1 = 1", []
    if rol not in (None, ""):
        sql += " AND u.rol = ?"
        params.append(_validar_rol(rol))
    if idSucursal not in (None, "", 0):
        sql += " AND u.idSucursal = ?"
        params.append(db.entero(idSucursal, "Sucursal", 1))
    if not incluirInactivos:
        sql += " AND u.activo = 1"
    filas = db.filas(ctx.con.execute(sql + " ORDER BY u.activo DESC, u.nombre COLLATE NOCASE", params))
    buscado = str(texto or "").strip().lower()
    if buscado:
        filas = [u for u in filas if buscado in u["nombre"].lower() or buscado in u["usuarioAcceso"].lower()]
    for u in filas:
        u["activo"] = bool(u["activo"])
    return filas


@servicio("usuarios.resumen_roles", roles=[ADMINISTRADOR])
def resumen_roles(ctx):
    """Conteo de usuarios activos por rol y sucursal (tablero de Configuración)."""
    filas = db.filas(ctx.con.execute(
        "SELECT s.idSucursal, s.nombre AS sucursal, "
        "SUM(CASE WHEN u.rol = 'ADMINISTRADOR' AND u.activo = 1 THEN 1 ELSE 0 END) AS administradores, "
        "SUM(CASE WHEN u.rol = 'EMPLEADO' AND u.activo = 1 THEN 1 ELSE 0 END) AS empleados, "
        "SUM(CASE WHEN u.activo = 0 THEN 1 ELSE 0 END) AS inactivos "
        "FROM sucursal s LEFT JOIN usuario u ON u.idSucursal = s.idSucursal "
        "GROUP BY s.idSucursal ORDER BY s.idSucursal"))
    for f in filas:
        for k in ("administradores", "empleados", "inactivos"):
            f[k] = f[k] or 0
    return filas


@servicio("usuarios.registrar", roles=[ADMINISTRADOR], escritura=True)
def registrar(ctx, nombre, usuarioAcceso, contrasena, rol, idSucursal):
    nombre, usuarioAcceso, idSucursal = _datos_usuario(ctx.con, nombre, usuarioAcceso, idSucursal)
    contrasena = _validar_contrasena(contrasena)
    rol = _validar_rol(rol)
    _validar_acceso_unico(ctx.con, usuarioAcceso)  # excepción 3.1 del CU-10
    cur = ctx.con.execute("INSERT INTO usuario (nombre, usuarioAcceso, contrasena, rol, idSucursal) VALUES (?,?,?,?,?)",
                          (nombre, usuarioAcceso, seguridad.cifrar(contrasena), rol, idSucursal))
    bitacora(ctx.con, ctx.id_usuario, f"Registrar usuario #{cur.lastrowid} ({usuarioAcceso}, {NOMBRE_ROL[rol]})", "Usuario")
    return _usuario_publico(ctx.con, cur.lastrowid)


def _existente(con, id_usuario) -> dict:
    u = _usuario_publico(con, db.entero(id_usuario, "Usuario", 1))
    if not u:
        raise ErrorValidacion("El usuario seleccionado no existe.")
    return u


@servicio("usuarios.modificar", roles=[ADMINISTRADOR], escritura=True)
def modificar(ctx, idUsuario, nombre, usuarioAcceso, idSucursal, contrasena=""):
    """CU-11: nombre, usuario de acceso, contraseña (opcional) o sucursal."""
    u = _existente(ctx.con, idUsuario)
    nombre, usuarioAcceso, idSucursal = _datos_usuario(ctx.con, nombre, usuarioAcceso, idSucursal)
    _validar_acceso_unico(ctx.con, usuarioAcceso, excepto=u["idUsuario"])  # excepción 3.1 del CU-11
    ctx.con.execute("UPDATE usuario SET nombre = ?, usuarioAcceso = ?, idSucursal = ? WHERE idUsuario = ?",
                    (nombre, usuarioAcceso, idSucursal, u["idUsuario"]))
    if str(contrasena or "").strip():
        ctx.con.execute("UPDATE usuario SET contrasena = ? WHERE idUsuario = ?",
                        (seguridad.cifrar(_validar_contrasena(contrasena)), u["idUsuario"]))
    bitacora(ctx.con, ctx.id_usuario, f"Modificar usuario #{u['idUsuario']} ({usuarioAcceso})", "Usuario")
    return _usuario_publico(ctx.con, u["idUsuario"])


@servicio("usuarios.asignar_rol", roles=[ADMINISTRADOR], escritura=True)
def asignar_rol(ctx, idUsuario, rol):
    u = _existente(ctx.con, idUsuario)
    rol = _validar_rol(rol)  # excepción 3.1 del CU-12
    if u["rol"] == ADMINISTRADOR and rol != ADMINISTRADOR and u["activo"] and _admins_activos(ctx.con) <= 1:
        raise ErrorValidacion("Debe quedar al menos un administrador activo en el sistema.")
    ctx.con.execute("UPDATE usuario SET rol = ? WHERE idUsuario = ?", (rol, u["idUsuario"]))
    if rol != u["rol"]:
        bitacora(ctx.con, ctx.id_usuario,
                 f"Asignar rol a usuario #{u['idUsuario']}: {NOMBRE_ROL[u['rol']]} -> {NOMBRE_ROL[rol]}", "Usuario")
    return _usuario_publico(ctx.con, u["idUsuario"])


@servicio("usuarios.cambiar_estado", roles=[ADMINISTRADOR], escritura=True)
def cambiar_estado(ctx, idUsuario, activo):
    """Dar de baja o reactivar a un usuario. No se puede desactivar la propia cuenta ni al
    último administrador activo."""
    u = _existente(ctx.con, idUsuario)
    activo = bool(activo) if not isinstance(activo, str) else activo.strip().lower() in ("1", "true", "si", "sí")
    if not activo:
        if u["idUsuario"] == ctx.id_usuario:
            raise ErrorValidacion("No puedes dar de baja tu propia cuenta.")
        if u["rol"] == ADMINISTRADOR and u["activo"] and _admins_activos(ctx.con) <= 1:
            raise ErrorValidacion("Debe quedar al menos un administrador activo en el sistema.")
    ctx.con.execute("UPDATE usuario SET activo = ? WHERE idUsuario = ?", (int(activo), u["idUsuario"]))
    if activo != u["activo"]:
        bitacora(ctx.con, ctx.id_usuario,
                 f"{'Reactivar' if activo else 'Dar de baja'} usuario #{u['idUsuario']} ({u['usuarioAcceso']})", "Usuario")
    return _usuario_publico(ctx.con, u["idUsuario"])
