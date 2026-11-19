"""Vistas de acceso (2.2.2.B) y los apartados «Usuarios» y «Roles y permisos» de Configuración."""

from __future__ import annotations

import tkinter as tk

from gamestar import SUBTITULO_SISTEMA
from gamestar.ui import tema as t
from gamestar.ui import widgets as w
from gamestar.ui.app import (ESTILO_ROL, NOMBRE_ROL, ROL_ADMINISTRADOR, ROL_EMPLEADO, TIPO_FUNCION, Dialogo, Panel,
                             Pantalla)
from gamestar.nucleo.errores import ErrorGameStar


class InicioSesion(Pantalla):
    """CU-01. Muestra el aviso "Acceso denegado" cuando las credenciales no son válidas
    (excepción 4.1) y permite intentar de nuevo. Si todavía no existe ningún usuario,
    solicita crear la cuenta del administrador (dueño del local)."""

    con_encabezado = False

    def construir(self, denegado=False):
        centro = tk.Frame(self, bg=t.FONDO)
        centro.place(relx=0.5, rely=0.47, anchor="center")
        self.tarjeta = w.Tarjeta(centro, padx=44, pady=40, radio=14, modo="contenido")
        self.tarjeta.pack()
        c = self.tarjeta.cuerpo
        tk.Label(c, image=self.app.logo_login, bg=t.BLANCO, bd=0).pack(pady=(4, 10))
        w.etiqueta(c, SUBTITULO_SISTEMA, "dato", color=t.TEXTO_TENUE, bg=t.BLANCO).pack(pady=(0, 10))
        self.zona_terminal = tk.Frame(c, bg=t.BLANCO)
        self.zona_terminal.pack(pady=(0, 18))
        self.zona_error = tk.Frame(c, bg=t.BLANCO)
        self.zona_error.pack(fill="x")
        self.formulario = tk.Frame(c, bg=t.BLANCO, width=388)
        self.formulario.pack(fill="x")
        try:
            estado = self.app.conexion.llamar("usuarios.estado_inicial", idSucursal=self.app.cfg.sucursal)
        except ErrorGameStar as e:
            self._sin_servidor(e.mensaje)
            return
        self._mostrar_terminal(estado.get("terminal"))
        if estado["hay_usuarios"]:
            self._formulario_acceso()
            if denegado:
                self.mostrar_error()
        else:
            self._formulario_inicial(estado["sucursales"])

    def _mostrar_terminal(self, terminal):
        """Indica en qué sucursal está instalada esta computadora (local 1 o local 2)."""
        cfg = self.app.cfg
        if terminal:
            texto = f"Computadora de {terminal['nombre']}"
            if cfg.nombre_terminal:
                texto += f" · {cfg.nombre_terminal}"
            w.Pastilla(self.zona_terminal, texto, "plata", alto=30).pack()
        elif cfg.sucursal:
            w.Pastilla(self.zona_terminal, f"Sucursal {cfg.sucursal} no registrada: revisa config.ini", "rojo", alto=30).pack()
        else:
            w.etiqueta(self.zona_terminal, "Sin sucursal fija: se usará la sucursal de cada usuario.", "tenue",
                       bg=t.BLANCO).pack()

    # -- acceso -------------------------------------------------------------
    def _formulario_acceso(self):
        f = self.formulario
        self.usuario = w.campo_con_titulo(f, "Usuario", lambda m: w.Campo(m, "Usuario", ancho=388), pady=(0, 20))
        self.contrasena = w.campo_con_titulo(f, "Contraseña", lambda m: w.Campo(m, "Contraseña", oculto=True), pady=(0, 26))
        w.Boton(f, "Iniciar sesión", self.entrar, ancho=388).pack(fill="x")
        for campo in (self.usuario, self.contrasena):
            campo.al_enter(self.entrar)
        self.after(50, self.usuario.enfocar)

    def mostrar_error(self, titulo="Acceso denegado", texto="Las credenciales ingresadas no son válidas."):
        for hijo in self.zona_error.winfo_children():
            hijo.destroy()
        caja = w.Tarjeta(self.zona_error, padx=16, pady=12, radio=8, relleno=t.ROJO_SUAVE, borde=t.ROJO)
        caja.pack(fill="x", pady=(0, 22))
        w.icono(caja.cuerpo, "error", tam=22, color=t.ROJO_TEXTO).pack(side="left", anchor="n", padx=(0, 12), pady=(1, 0))
        textos = tk.Frame(caja.cuerpo, bg=t.ROJO_SUAVE)
        textos.pack(side="left", fill="x")
        w.etiqueta(textos, titulo, "cuerpo_negrita", color=t.ROJO_TEXTO, bg=t.ROJO_SUAVE).pack(anchor="w")
        w.etiqueta(textos, texto, "cuerpo", color=t.ROJO_TEXTO, bg=t.ROJO_SUAVE).pack(anchor="w")

    def entrar(self):
        try:
            sesion = self.app.conexion.llamar("usuarios.iniciar_sesion", usuarioAcceso=self.usuario.valor(),
                                              contrasena=self.contrasena.valor(), idSucursal=self.app.cfg.sucursal)
        except ErrorGameStar as e:
            if e.tipo == "conexion":
                self.mostrar_error("Sin conexión", e.mensaje)
            elif "credenciales" not in e.mensaje:  # usuario dado de baja o terminal mal configurada
                self.mostrar_error("Acceso denegado", e.mensaje)
            else:
                self.mostrar_error()
                self.contrasena.limpiar()
                self.contrasena.enfocar()
            return
        self.app.iniciar_sesion(sesion)

    # -- primer uso ---------------------------------------------------------
    def _formulario_inicial(self, sucursales):
        f = self.formulario
        w.etiqueta(f, "Configuración inicial", "seccion", bg=t.BLANCO).pack(anchor="w")
        w.etiqueta(f, "Crea la cuenta del administrador (dueño del local).", "tenue", bg=t.BLANCO).pack(anchor="w", pady=(2, 18))
        self.nombre = w.campo_con_titulo(f, "Nombre", lambda m: w.Campo(m, "Nombre completo", ancho=388))
        self.usuario = w.campo_con_titulo(f, "Usuario de acceso", lambda m: w.Campo(m, "Usuario de acceso"))
        self.contrasena = w.campo_con_titulo(f, "Contraseña", lambda m: w.Campo(m, "Contraseña", oculto=True))
        opciones = [(s["idSucursal"], s["nombre"]) for s in sucursales]
        self.sucursal = w.campo_con_titulo(f, "Sucursal", lambda m: w.Selector(m, opciones), pady=(0, 24))
        if opciones:
            self.sucursal.current(0)
            if self.app.cfg.sucursal:
                self.sucursal.seleccionar(self.app.cfg.sucursal)
        w.Boton(f, "Crear administrador", self.crear_admin).pack(fill="x")

    def crear_admin(self):
        try:
            self.app.conexion.llamar("usuarios.crear_administrador_inicial", nombre=self.nombre.valor(),
                                     usuarioAcceso=self.usuario.valor(), contrasena=self.contrasena.valor(),
                                     idSucursal=self.sucursal.valor())
        except ErrorGameStar as e:
            self.mostrar_error("No se pudo crear", e.mensaje)
            return
        self.app.aviso("Administrador creado. Ya puedes iniciar sesión.")
        self.app.mostrar("login")

    def _sin_servidor(self, mensaje):
        self.mostrar_error("Sin conexión", mensaje)
        w.Boton(self.formulario, "Reintentar", lambda: self.app.mostrar("login"), ancho=388).pack(fill="x")


# ---------------------------------------------------------------------------
# Configuración → Usuarios (RF19 registrar, RF20 modificar, RF21 asignar rol, baja/alta)
# ---------------------------------------------------------------------------
ROLES = [(ROL_EMPLEADO, "Empleado"), (ROL_ADMINISTRADOR, "Administrador")]


class PanelUsuarios(Panel):
    """Registrar (CU-10), modificar (CU-11), asignar rol (CU-12) y dar de baja o reactivar."""

    def construir(self):
        self.sucursales = self.llamar("usuarios.sucursales") or []
        self.opciones_suc = [(s["idSucursal"], s["nombre"]) for s in self.sucursales]

        self.zona_resumen = tk.Frame(self, bg=t.FONDO)
        self.zona_resumen.pack(fill="x", pady=(0, 18))

        tarjeta = w.Tarjeta(self, pad=24, modo="xy")
        tarjeta.pack(fill="both", expand=True)
        c = tarjeta.cuerpo
        cab = tk.Frame(c, bg=t.BLANCO)
        cab.pack(fill="x", pady=(0, 16))
        textos = tk.Frame(cab, bg=t.BLANCO)
        textos.pack(side="left")
        w.etiqueta(textos, "Usuarios registrados", "seccion", bg=t.BLANCO).pack(anchor="w")
        w.etiqueta(textos, "Personal con acceso al sistema, su rol y su sucursal base.", "tenue", bg=t.BLANCO).pack(anchor="w", pady=(4, 0))
        w.Boton(cab, "Nuevo usuario", self.nuevo, alto=44).pack(side="right")

        filtros = tk.Frame(c, bg=t.BLANCO)
        filtros.pack(fill="x", pady=(0, 14))
        filtros.columnconfigure(0, weight=1)
        self.busqueda = w.Campo(filtros, "Buscar por nombre o usuario de acceso")
        self.busqueda.grid(row=0, column=0, sticky="ew", padx=(0, 14))
        self.f_rol = w.Selector(filtros, [(None, "Todos los roles")] + ROLES, width=16)
        self.f_rol.grid(row=0, column=1, padx=(0, 14))
        self.f_rol.current(0)
        self.f_suc = w.Selector(filtros, [(None, "Todas las sucursales")] + self.opciones_suc, width=18)
        self.f_suc.grid(row=0, column=2)
        self.f_suc.current(0)
        self.busqueda.al_escribir(self._programar)
        for sel in (self.f_rol, self.f_suc):
            sel.bind("<<ComboboxSelected>>", lambda e: self.cargar())

        self.tabla = w.Tabla(c, [("Nombre", 20), ("Usuario de acceso", 15), ("Rol", 16), ("Sucursal", 13),
                                 ("Estado", 10), ("Acciones", 30)], vacio="No hay usuarios que coincidan.")
        self.tabla.pack(fill="both", expand=True)
        self._pendiente = None
        self.cargar()

    def _programar(self):
        if self._pendiente:
            self.after_cancel(self._pendiente)
        self._pendiente = self.after(220, self.cargar)

    def _pintar_resumen(self):
        for h in self.zona_resumen.winfo_children():
            h.destroy()
        datos = self.llamar("usuarios.resumen_roles") or []
        pares = []
        for d in datos:
            pares.append((d["sucursal"], f"{d['administradores']} admin. · {d['empleados']} empleados"
                          + (f" · {d['inactivos']} de baja" if d["inactivos"] else "")))
        if pares:
            caja = w.Tarjeta(self.zona_resumen, pad=18)
            caja.pack(fill="x")
            for i, (titulo, valor) in enumerate(pares):
                caja.cuerpo.columnconfigure(i, weight=1, uniform="r")
                celda = tk.Frame(caja.cuerpo, bg=t.BLANCO)
                celda.grid(row=0, column=i, sticky="w")
                w.etiqueta(celda, titulo.upper(), "caps", bg=t.BLANCO).pack(anchor="w")
                w.etiqueta(celda, valor, "dato", color=t.TEXTO_TENUE, bg=t.BLANCO).pack(anchor="w", pady=(3, 0))

    def cargar(self):
        self._pendiente = None
        self._pintar_resumen()
        usuarios = self.llamar("usuarios.listar", texto=self.busqueda.valor(), rol=self.f_rol.valor(),
                               idSucursal=self.f_suc.valor())
        if usuarios is None:
            return
        filas = []
        for u in usuarios:
            def rol(padre, u=u):
                return w.Pastilla(padre, NOMBRE_ROL[u["rol"]], ESTILO_ROL[u["rol"]], alto=28)

            def estado(padre, u=u):
                return w.Pastilla(padre, "Activo" if u["activo"] else "De baja", "plata" if u["activo"] else "amarillo", alto=28)

            def acciones(padre, u=u):
                f = tk.Frame(padre, bg=padre.cget("bg"))
                w.enlace(f, "Modificar", lambda: self.modificar(u)).pack(side="left", padx=(0, 14))
                w.enlace(f, "Rol", lambda: self.asignar_rol(u)).pack(side="left", padx=(0, 14))
                if u["activo"]:
                    w.enlace(f, "Dar de baja", lambda: self.cambiar_estado(u, False), color=t.ROJO_TEXTO).pack(side="left")
                else:
                    w.enlace(f, "Reactivar", lambda: self.cambiar_estado(u, True)).pack(side="left")
                return f
            filas.append([u["nombre"], u["usuarioAcceso"], rol, u["sucursal"], estado, acciones])
        self.tabla.cargar(filas, usuarios)

    # -- acciones -----------------------------------------------------------
    def nuevo(self):
        d = Dialogo(self.app, "Registrar usuario")
        nombre = w.campo_con_titulo(d.cuerpo, "Nombre", lambda m: w.Campo(m, "Nombre completo", ancho=420))
        acceso = w.campo_con_titulo(d.cuerpo, "Usuario de acceso", lambda m: w.Campo(m, "Sin espacios"))
        contrasena = w.campo_con_titulo(d.cuerpo, "Contraseña", lambda m: w.Campo(m, "Contraseña", oculto=True))
        fila = tk.Frame(d.cuerpo, bg=t.BLANCO)
        fila.pack(fill="x")
        for i in (0, 1):
            fila.columnconfigure(i, weight=1, uniform="f")
        c1, c2 = tk.Frame(fila, bg=t.BLANCO), tk.Frame(fila, bg=t.BLANCO)
        c1.grid(row=0, column=0, sticky="ew", padx=(0, 9))
        c2.grid(row=0, column=1, sticky="ew", padx=(9, 0))
        rol = w.campo_con_titulo(c1, "Rol", lambda m: w.Selector(m, ROLES, width=12))
        rol.current(0)
        sucursal = w.campo_con_titulo(c2, "Sucursal", lambda m: w.Selector(m, self.opciones_suc, width=12))
        if self.opciones_suc:
            sucursal.current(0)
            sucursal.seleccionar(self.app.usuario["idSucursal"])

        def guardar():
            r = self.llamar("usuarios.registrar", nombre=nombre.valor(), usuarioAcceso=acceso.valor(),
                            contrasena=contrasena.valor(), rol=rol.valor(), idSucursal=sucursal.valor())
            if r:
                d.resultado = r
                d.destroy()

        d.botones("Guardar usuario", guardar)
        r = d.mostrar()
        if r:
            self.app.aviso(f"Usuario «{r['usuarioAcceso']}» registrado como {NOMBRE_ROL[r['rol']].lower()}.")
            self.cargar()

    def modificar(self, u):
        d = Dialogo(self.app, "Modificar usuario")
        nombre = w.campo_con_titulo(d.cuerpo, "Nombre", lambda m: w.Campo(m, "Nombre", valor=u["nombre"], ancho=420))
        acceso = w.campo_con_titulo(d.cuerpo, "Usuario de acceso", lambda m: w.Campo(m, "Usuario de acceso", valor=u["usuarioAcceso"]))
        contrasena = w.campo_con_titulo(d.cuerpo, "Contraseña nueva", lambda m: w.Campo(m, "Dejar vacío para conservarla", oculto=True))
        sucursal = w.campo_con_titulo(d.cuerpo, "Sucursal", lambda m: w.Selector(m, self.opciones_suc))
        sucursal.seleccionar(u["idSucursal"])

        def guardar():
            r = self.llamar("usuarios.modificar", idUsuario=u["idUsuario"], nombre=nombre.valor(),
                            usuarioAcceso=acceso.valor(), contrasena=contrasena.valor(), idSucursal=sucursal.valor())
            if r:
                d.resultado = r
                d.destroy()

        d.botones("Guardar cambios", guardar)
        nuevo = d.mostrar()
        if nuevo:
            self._actualizar_sesion_propia(nuevo)
            self.cargar()

    def asignar_rol(self, u):
        d = Dialogo(self.app, "Asignar rol")
        w.etiqueta(d.cuerpo, f"{u['nombre']} · {u['usuarioAcceso']}", "tenue", bg=t.BLANCO).pack(anchor="w", pady=(0, 14))
        opciones = w.Opciones(d.cuerpo, ROLES)
        opciones.pack(fill="x", pady=(0, 12))
        opciones.fijar(u["rol"])
        w.etiqueta_ajustable(d.cuerpo, "Empleado: opera caja, consulta inventario y atiende reparaciones.\n"
                             "Administrador: además gestiona catálogo, usuarios, reportes y configuración.",
                             "tenue", bg=t.BLANCO).pack(fill="x", pady=(0, 12))

        def guardar():
            r = self.llamar("usuarios.asignar_rol", idUsuario=u["idUsuario"], rol=opciones.valor())
            if r:
                d.resultado = r
                d.destroy()

        d.botones("Guardar rol", guardar)
        nuevo = d.mostrar()
        if nuevo:
            if self._actualizar_sesion_propia(nuevo):
                return
            self.cargar()

    def cambiar_estado(self, u, activo):
        pregunta = (f"¿Reactivar a «{u['nombre']}»? Podrá volver a iniciar sesión." if activo else
                    f"¿Dar de baja a «{u['nombre']}»? Ya no podrá iniciar sesión; su historial se conserva.")
        if not self.app.confirmar(pregunta):
            return
        if self.llamar("usuarios.cambiar_estado", idUsuario=u["idUsuario"], activo=activo):
            self.cargar()

    def _actualizar_sesion_propia(self, nuevo) -> bool:
        """Si el administrador se modificó a sí mismo, refleja el cambio; si cambió su
        rol, sus permisos cambian en consecuencia (postcondición del CU-12)."""
        if nuevo["idUsuario"] != self.app.usuario["idUsuario"]:
            return False
        vigente = self.llamar("usuarios.sesion")
        if not vigente:
            return True
        cambio_rol = vigente["rol"] != self.app.usuario["rol"]
        self.app.usuario = vigente
        if cambio_rol:
            self.app.aviso("Tu rol cambió; se mostrará el menú de tu nuevo perfil.")
            self.app.mostrar("menu")
        return cambio_rol


# ---------------------------------------------------------------------------
# Configuración → Roles y permisos (RNF03)
# ---------------------------------------------------------------------------
class PanelRoles(Panel):
    """Matriz de funciones por rol, tomada de las tarjetas que registra cada módulo: es
    exactamente lo que verá cada perfil en su menú (RNF03)."""

    def construir(self):
        tarjeta = w.Tarjeta(self, pad=24, modo="xy")
        tarjeta.pack(fill="both", expand=True)
        c = tarjeta.cuerpo
        w.titulo_tarjeta(c, "Roles y permisos",
                         "Funciones que muestra el menú de cada rol. Para cambiar el rol de una persona usa «Usuarios → Rol».")
        tabla = w.Tabla(c, [("Función", 40), ("Tipo", 22), ("Empleado", 19), ("Administrador", 19)],
                        vacio="No hay funciones integradas.")
        tabla.pack(fill="both", expand=True)

        def marca(permitido):
            return (lambda padre: w.Pastilla(padre, "Permitido", "negro", alto=26)) if permitido else "—"

        filas = []
        tarjetas = sorted(self.app.tarjetas, key=lambda tj: (len(tj.roles) == 1, tj.orden.get(ROL_EMPLEADO, 50),
                                                             tj.orden.get(ROL_ADMINISTRADOR, 50)))
        for tj in tarjetas:
            texto_tipo, estilo = TIPO_FUNCION[tj.tipo]
            filas.append([tj.titulo, lambda padre, a=texto_tipo, b=estilo: w.Pastilla(padre, a, b, alto=26),
                          marca(ROL_EMPLEADO in tj.roles), marca(ROL_ADMINISTRADOR in tj.roles)])
        filas.append(["Cambiar mi contraseña / cerrar sesión", "—", marca(True), marca(True)])
        tabla.cargar(filas)


def registrar(app):
    app.registrar_pantalla("login", InicioSesion)
