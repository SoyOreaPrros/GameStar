"""Registro y despacho de servicios de negocio.

Cada módulo (rama feature/*) registra sus funciones con el decorador ``@servicio``.
El despachador valida la sesión, aplica el control de acceso por rol (RNF03) y
ejecuta cada servicio dentro de una transacción (RNF02). El mismo despachador se
usa desde el servidor central (red) o en el mismo equipo (modo local).
"""

from __future__ import annotations

import importlib
import inspect
import pkgutil
import secrets
import threading
from dataclasses import dataclass, field
from typing import Callable

from . import db, esquema
from .errores import ErrorGameStar, ErrorPermiso, ErrorSesion, ErrorValidacion

EMPLEADO = "EMPLEADO"
ADMINISTRADOR = "ADMINISTRADOR"
AMBOS = (EMPLEADO, ADMINISTRADOR)


@dataclass
class Servicio:
    nombre: str
    funcion: Callable
    roles: tuple
    escritura: bool
    publico: bool


SERVICIOS: dict[str, Servicio] = {}


def servicio(nombre: str, roles=AMBOS, escritura: bool = False, publico: bool = False):
    """Registra una función de negocio. ``roles`` indica qué perfiles pueden usarla."""

    def decorar(funcion):
        SERVICIOS[nombre] = Servicio(nombre, funcion, tuple(roles), escritura, publico)
        return funcion

    return decorar


def cargar_modulos() -> list[str]:
    """Importa los servicios de cada módulo presente en ``gamestar.modulos``."""
    import gamestar.modulos as paquete

    cargados = []
    for info in sorted(pkgutil.iter_modules(paquete.__path__), key=lambda m: m.name):
        try:
            importlib.import_module(f"gamestar.modulos.{info.name}.servicios")
        except ModuleNotFoundError as e:
            if e.name != f"gamestar.modulos.{info.name}.servicios":
                raise
            continue
        cargados.append(info.name)
    return cargados


@dataclass
class Contexto:
    con: object
    usuario: dict | None
    despachador: "Despachador"
    token: str | None = None
    extras: dict = field(default_factory=dict)

    @property
    def id_usuario(self) -> int:
        return self.usuario["idUsuario"]

    @property
    def id_sucursal(self) -> int:
        return self.usuario["idSucursal"]

    def abrir_sesion(self, id_usuario: int, id_sucursal: int | None = None) -> str:
        return self.despachador._abrir_sesion(id_usuario, id_sucursal)

    def cerrar_sesion(self) -> None:
        self.despachador._cerrar_sesion(self.token)


def usuario_en_terminal(con, id_usuario: int, id_terminal: int | None) -> dict | None:
    """Datos del usuario con la sucursal en la que está trabajando.

    ``idSucursal``/``sucursal`` son los de la computadora desde la que inició sesión (local
    1 o local 2); ``idSucursalBase``/``sucursalBase`` son los de su registro. Si la
    computadora no tiene sucursal configurada se usa la del usuario."""
    u = db.fila(con.execute(
        "SELECT u.idUsuario, u.nombre, u.usuarioAcceso, u.rol, u.activo, u.idSucursal AS idSucursalBase, "
        "s.nombre AS sucursalBase FROM usuario u JOIN sucursal s ON s.idSucursal = u.idSucursal "
        "WHERE u.idUsuario = ?", (id_usuario,)))
    if u is None:
        return None
    terminal = None
    if id_terminal:
        terminal = db.fila(con.execute("SELECT idSucursal, nombre FROM sucursal WHERE idSucursal = ?", (id_terminal,)))
    u["idSucursal"] = terminal["idSucursal"] if terminal else u["idSucursalBase"]
    u["sucursal"] = terminal["nombre"] if terminal else u["sucursalBase"]
    u["activo"] = bool(u["activo"])
    return u


class Despachador:
    def __init__(self, ruta_db: str):
        self.ruta_db = ruta_db
        esquema.inicializar(ruta_db)
        cargar_modulos()
        # token -> (idUsuario, idSucursal de la computadora desde la que se inició sesión)
        self._sesiones: dict[str, tuple[int, int | None]] = {}
        self._lock = threading.Lock()

    # -- sesiones -----------------------------------------------------------
    def _abrir_sesion(self, id_usuario: int, id_sucursal: int | None = None) -> str:
        token = secrets.token_urlsafe(32)
        with self._lock:
            self._sesiones[token] = (id_usuario, id_sucursal)
        return token

    def _cerrar_sesion(self, token: str | None) -> None:
        with self._lock:
            self._sesiones.pop(token or "", None)

    def _usuario_de(self, con, token: str | None) -> dict:
        with self._lock:
            sesion = self._sesiones.get(token or "")
        if sesion is None:
            raise ErrorSesion("La sesión no está activa. Inicia sesión de nuevo.")
        id_usuario, id_terminal = sesion
        # Se lee el usuario en cada llamada para que un cambio de rol (CU-12) o una baja
        # apliquen de inmediato a sus permisos.
        usuario = usuario_en_terminal(con, id_usuario, id_terminal)
        if usuario is None or not usuario["activo"]:
            self._cerrar_sesion(token)
            raise ErrorSesion("La sesión no está activa. Inicia sesión de nuevo.")
        return usuario

    # -- ejecución ----------------------------------------------------------
    def ejecutar(self, nombre: str, token: str | None = None, args: dict | None = None):
        srv = SERVICIOS.get(nombre)
        if srv is None:
            raise ErrorGameStar(f"La función '{nombre}' no está disponible en el servidor.")
        args = dict(args or {})
        with db.transaccion(self.ruta_db, srv.escritura) as con:
            usuario = None
            if not srv.publico:
                usuario = self._usuario_de(con, token)
                if usuario["rol"] not in srv.roles:
                    raise ErrorPermiso("Tu rol no tiene permiso para usar esta función.")
            ctx = Contexto(con, usuario, self, token)
            try:
                inspect.signature(srv.funcion).bind(ctx, **args)
            except TypeError:
                raise ErrorValidacion(f"Datos incompletos o no reconocidos para '{nombre}'.") from None
            return srv.funcion(ctx, **args)
