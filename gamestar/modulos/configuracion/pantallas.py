"""Vista «Configuración» (menú del administrador).

Una barra lateral con los apartados y, a la derecha, el apartado elegido:

- Usuarios ............ registrar, modificar, asignar rol, dar de baja (RF19–RF21)
- Roles y permisos .... qué funciones ve cada rol (RNF03)
- Clientes ............ catálogo de clientes del taller (RF13)
- Sucursales .......... nombre y dirección de local 1 y local 2
- Esta computadora .... sucursal en la que está instalada, conexión y servidor
- Bitácora ............ registro de auditoría inalterable (RNF04)
"""

from __future__ import annotations

import tkinter as tk

from gamestar import __version__, config
from gamestar.modulos.clientes.pantallas import PanelClientes
from gamestar.ui import tema as t
from gamestar.ui import widgets as w
from gamestar.ui.app import ROL_ADMINISTRADOR, SOLO_ADMIN, Dialogo, Panel, Pantalla, TarjetaMenu


class PanelSucursales(Panel):
    def construir(self):
        tarjeta = w.Tarjeta(self, pad=24, modo="xy")
        tarjeta.pack(fill="both", expand=True)
        c = tarjeta.cuerpo
        w.titulo_tarjeta(c, "Sucursales", "Datos de cada local y su actividad del día.")
        self.tabla = w.Tabla(c, [("Sucursal", 18), ("Dirección", 30), ("Usuarios activos", 13), ("Ventas hoy", 11),
                                 ("Reparaciones abiertas", 15), ("", 13)], vacio="No hay sucursales registradas.")
        self.tabla.pack(fill="both", expand=True)
        self.cargar()

    def cargar(self):
        r = self.llamar("configuracion.resumen")
        if not r:
            return
        filas = [[s["nombre"], s["direccion"] or "—", s["usuarios"], s["ventasHoy"], s["reparacionesAbiertas"],
                  lambda padre, s=s: w.enlace(padre, "Modificar", lambda: self.modificar(s), bg=padre.cget("bg"))]
                 for s in r["sucursales"]]
        self.tabla.cargar(filas, r["sucursales"])

    def modificar(self, s):
        d = Dialogo(self.app, "Modificar sucursal", ancho=480)
        nombre = w.campo_con_titulo(d.cuerpo, "Nombre", lambda m: w.Campo(m, "Nombre de la sucursal", valor=s["nombre"], ancho=420))
        direccion = w.campo_con_titulo(d.cuerpo, "Dirección", lambda m: w.Campo(m, "Calle, número, colonia", valor=s["direccion"]))

        def guardar():
            r = self.llamar("sucursales.modificar", idSucursal=s["idSucursal"], nombre=nombre.valor(),
                            direccion=direccion.valor())
            if r:
                d.resultado = r
                d.destroy()

        d.botones("Guardar", guardar)
        r = d.mostrar()
        if r:
            if r["idSucursal"] == self.app.usuario["idSucursal"]:
                self.app.usuario["sucursal"] = r["nombre"]
            self.cargar()


class PanelTerminal(Panel):
    """Sucursal de esta computadora (local 1 o local 2) y datos de conexión."""

    def construir(self):
        cfg = self.app.cfg
        izq, der = w.columnas_tarjetas(self, (6, 5), margen=(0, 0, 0, 0), pad=24)
        w.titulo_tarjeta(izq, "Esta computadora", "Cada caja se identifica con la sucursal donde está instalada.")
        sucursales = self.llamar("usuarios.sucursales") or []
        nombre_suc = next((s["nombre"] for s in sucursales if s["idSucursal"] == cfg.sucursal), None)
        conexion = "Servidor central " + self.app.conexion.describir() if cfg.modo == "red" else "Base de datos en este equipo"
        w.resumen(izq, [("Sucursal configurada", nombre_suc or "Sin sucursal fija (la de cada usuario)"),
                        ("Nombre de la caja", cfg.nombre_terminal or "—"),
                        ("Trabajando ahora en", self.app.usuario["sucursal"]),
                        ("Conexión", conexion),
                        ("Archivo de configuración", cfg.archivo or "config.ini"),
                        ("Versión", __version__)], columnas=2).pack(fill="x", pady=(0, 22))

        w.etiqueta(izq, "Cambiar la sucursal de esta computadora", "cuerpo_negrita", bg=t.BLANCO).pack(anchor="w")
        w.etiqueta(izq, "Se guarda en config.ini y aplica desde el siguiente inicio de sesión.", "tenue",
                   bg=t.BLANCO).pack(anchor="w", pady=(2, 12))
        fila = tk.Frame(izq, bg=t.BLANCO)
        fila.pack(fill="x")
        for i in (0, 1):
            fila.columnconfigure(i, weight=1, uniform="f")
        c1, c2 = tk.Frame(fila, bg=t.BLANCO), tk.Frame(fila, bg=t.BLANCO)
        c1.grid(row=0, column=0, sticky="ew", padx=(0, 9))
        c2.grid(row=0, column=1, sticky="ew", padx=(9, 0))
        opciones = [(None, "Sin sucursal fija")] + [(s["idSucursal"], s["nombre"]) for s in sucursales]
        self.sucursal = w.campo_con_titulo(c1, "Sucursal", lambda m: w.Selector(m, opciones, width=14))
        self.sucursal.current(0)
        if cfg.sucursal:
            self.sucursal.seleccionar(cfg.sucursal)
        self.nombre = w.campo_con_titulo(c2, "Nombre de la caja", lambda m: w.Campo(m, "Caja Local 1", valor=cfg.nombre_terminal))
        w.Boton(izq, "Guardar y volver a iniciar sesión", self.guardar).pack(anchor="e")

        w.titulo_tarjeta(der, "Instalación en dos locales", "Una base de datos central compartida por ambas cajas.")
        pasos = (
            ("Local 1 (servidor + caja)", "Ejecuta «iniciar_local1.bat»: inicia el servidor y la caja de la Sucursal 1 "
                                          "(config.local1.ini, sucursal = 1)."),
            ("Local 2 (caja)", "En config.local2.ini escribe en «servidor» la IP de la computadora del local 1 y "
                               "ejecuta «iniciar_local2.bat» (sucursal = 2)."),
            ("Mismo inventario", "Las dos cajas ven las existencias de ambas sucursales en tiempo real; cada venta "
                                 "descuenta solo del local donde se hizo."),
            ("Si se cae la red", "La operación no se guarda a medias: se avisa y se puede reintentar sin duplicar."),
        )
        for titulo, texto in pasos:
            w.etiqueta(der, titulo, "cuerpo_negrita", bg=t.BLANCO).pack(anchor="w", pady=(0, 2))
            w.etiqueta_ajustable(der, texto, "tenue", bg=t.BLANCO).pack(fill="x", pady=(0, 14))

    def guardar(self):
        suc = self.sucursal.valor()
        try:
            config.guardar_terminal(suc, self.nombre.valor(), self.app.cfg.archivo or None)
        except OSError as e:
            self.app.aviso(f"No se pudo guardar config.ini: {e}")
            return
        self.app.cfg.sucursal = suc
        self.app.cfg.nombre_terminal = self.nombre.valor().strip()
        self.app.aviso("Configuración guardada. Inicia sesión de nuevo para trabajar con la sucursal elegida.")
        self.app.cerrar_sesion()


# Los apartados Usuarios / Roles y permisos llegan con la rama feature/usuarios-acceso y
# Bitácora con feature/reportes-bitacora: se muestran cuando su módulo ya está integrado.
try:
    from gamestar.modulos.usuarios_acceso.pantallas import PanelRoles, PanelUsuarios
except ImportError:
    PanelUsuarios = PanelRoles = None
try:
    from gamestar.modulos.reportes_bitacora.pantallas import PanelBitacora
except ImportError:
    PanelBitacora = None

SECCIONES = tuple(s for s in (
    ("usuarios", "Usuarios", "usuario", PanelUsuarios),
    ("roles", "Roles y permisos", "escudo", PanelRoles),
    ("clientes", "Clientes", "personas", PanelClientes),
    ("sucursales", "Sucursales", "tienda", PanelSucursales),
    ("terminal", "Esta computadora", "monitor", PanelTerminal),
    ("bitacora", "Bitácora", "documento", PanelBitacora),
) if s[3] is not None)


class Configuracion(Pantalla):
    titulo = "Configuración"
    roles = (ROL_ADMINISTRADOR,)

    def construir(self, seccion="usuarios"):
        cont = tk.Frame(self, bg=t.FONDO)
        cont.pack(fill="both", expand=True, padx=35, pady=(26, 26))
        nav = w.Tarjeta(cont, pad=14, modo="xy", width=250)
        nav.pack(side="left", fill="y")
        self.items = {}
        for clave, texto, icono, _ in SECCIONES:
            self.items[clave] = self._item(nav.cuerpo, clave, texto, icono)
        self.zona = tk.Frame(cont, bg=t.FONDO)
        self.zona.pack(side="left", fill="both", expand=True, padx=(26, 0))
        self.panel = None
        self.abrir(seccion)

    def _item(self, padre, clave, texto, icono):
        fila = tk.Frame(padre, bg=t.BLANCO, cursor="hand2")
        fila.pack(fill="x", pady=(0, 4))
        ic = w.icono(fila, icono, tam=22)
        ic.pack(side="left", padx=(12, 12), pady=11)
        lbl = w.etiqueta(fila, texto, "cuerpo", bg=t.BLANCO)
        lbl.pack(side="left", fill="x", expand=True)
        for wid in (fila, ic, lbl):
            wid.configure(cursor="hand2")
            wid.bind("<Button-1>", lambda e, c=clave: self.abrir(c))
        fila.partes = (ic, lbl)
        return fila

    def abrir(self, clave):
        if clave not in self.items:
            clave = SECCIONES[0][0]
        for k, fila in self.items.items():
            activo = k == clave
            color = t.ROJO_SUAVE if activo else t.BLANCO
            fila.configure(bg=color)
            ic, lbl = fila.partes
            ic.configure(bg=color)
            lbl.configure(bg=color, font=t.fuente("cuerpo_negrita" if activo else "cuerpo"),
                          fg=t.ROJO_TEXTO if activo else t.TEXTO)
        if self.panel is not None:
            self.panel.destroy()
        clase = next(c for k, _, _, c in SECCIONES if k == clave)
        self.panel = clase(self.zona, self.app)
        self.panel.pack(fill="both", expand=True)


def registrar(app):
    app.registrar_pantalla("configuracion", Configuracion)
    app.registrar_tarjeta(TarjetaMenu("configuracion", "Configuración",
                                      "Usuarios y roles · clientes · sucursales · esta computadora · bitácora",
                                      "engrane", (ROL_ADMINISTRADOR,), SOLO_ADMIN, {ROL_ADMINISTRADOR: 3}))
