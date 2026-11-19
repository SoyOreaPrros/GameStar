"""Vista del apartado «Clientes» de Configuración (RF13).

El catálogo de clientes se alimenta al registrar reparaciones; aquí el administrador
puede darlos de alta, corregir sus datos de contacto, ver su historial de equipos y
eliminar a los que no tienen reparaciones.
"""

from __future__ import annotations

import tkinter as tk

from gamestar.ui import tema as t
from gamestar.ui import widgets as w
from gamestar.ui.app import Dialogo, Panel


def formulario_cliente(d: Dialogo, c: dict | None = None):
    c = c or {}
    nombre = w.campo_con_titulo(d.cuerpo, "Nombre del cliente", lambda m: w.Campo(m, "Nombre completo", valor=c.get("nombre", ""), ancho=440))
    telefono = w.campo_con_titulo(d.cuerpo, "Teléfono de contacto", lambda m: w.Campo(m, "Número telefónico", valor=c.get("telefono", "")))
    correo = w.campo_con_titulo(d.cuerpo, "Correo (opcional)", lambda m: w.Campo(m, "ejemplo@correo.com", valor=c.get("correo", "")))
    notas = w.campo_con_titulo(d.cuerpo, "Notas (opcional)", lambda m: w.Campo(m, "Preferencias, horario de contacto…", valor=c.get("notas", "")))
    return nombre, telefono, correo, notas


class PanelClientes(Panel):
    def construir(self):
        tarjeta = w.Tarjeta(self, pad=24, modo="xy")
        tarjeta.pack(fill="both", expand=True)
        c = tarjeta.cuerpo
        cab = tk.Frame(c, bg=t.BLANCO)
        cab.pack(fill="x", pady=(0, 16))
        textos = tk.Frame(cab, bg=t.BLANCO)
        textos.pack(side="left")
        w.etiqueta(textos, "Clientes del taller", "seccion", bg=t.BLANCO).pack(anchor="w")
        w.etiqueta(textos, "Datos de contacto e historial de equipos recibidos (ambas sucursales).", "tenue",
                   bg=t.BLANCO).pack(anchor="w", pady=(4, 0))
        w.Boton(cab, "Nuevo cliente", self.nuevo, alto=44).pack(side="right")
        self.busqueda = w.campo_con_titulo(c, "Buscar cliente", lambda m: w.Campo(m, "Nombre, teléfono o correo"), pady=(0, 14))
        self.busqueda.al_escribir(self._programar)
        self.tabla = w.Tabla(c, [("Nombre", 22), ("Teléfono", 14), ("Correo", 20), ("Reparaciones", 11),
                                 ("Última visita", 13), ("Acciones", 26)], vacio="No hay clientes que coincidan.")
        self.tabla.pack(fill="both", expand=True)
        self._pendiente = None
        self.cargar()

    def _programar(self):
        if self._pendiente:
            self.after_cancel(self._pendiente)
        self._pendiente = self.after(220, self.cargar)

    def cargar(self):
        self._pendiente = None
        datos = self.llamar("clientes.listar", texto=self.busqueda.valor())
        if datos is None:
            return
        filas = []
        for cl in datos:
            def acciones(padre, cl=cl):
                f = tk.Frame(padre, bg=padre.cget("bg"))
                w.enlace(f, "Historial", lambda: self.historial(cl)).pack(side="left", padx=(0, 14))
                w.enlace(f, "Modificar", lambda: self.modificar(cl)).pack(side="left", padx=(0, 14))
                w.enlace(f, "Eliminar", lambda: self.eliminar(cl), color=t.ROJO_TEXTO).pack(side="left")
                return f
            filas.append([cl["nombre"], cl["telefono"], cl["correo"] or "—", cl["reparaciones"],
                          (cl["ultimaVisita"] or "—")[:10], acciones])
        self.tabla.cargar(filas, datos)

    def nuevo(self):
        d = Dialogo(self.app, "Registrar cliente", ancho=500)
        campos = formulario_cliente(d)

        def guardar():
            r = self.llamar("clientes.registrar", **dict(zip(("nombre", "telefono", "correo", "notas"),
                                                             (x.valor() for x in campos))))
            if r:
                d.resultado = r
                d.destroy()

        d.botones("Guardar cliente", guardar)
        if d.mostrar():
            self.cargar()

    def modificar(self, cl):
        d = Dialogo(self.app, "Modificar cliente", ancho=500)
        campos = formulario_cliente(d, cl)
        w.etiqueta_ajustable(d.cuerpo, "Los cambios también se reflejan en las reparaciones de este cliente.", "tenue",
                             bg=t.BLANCO).pack(fill="x", pady=(0, 6))

        def guardar():
            r = self.llamar("clientes.modificar", idCliente=cl["idCliente"],
                            **dict(zip(("nombre", "telefono", "correo", "notas"), (x.valor() for x in campos))))
            if r:
                d.resultado = r
                d.destroy()

        d.botones("Guardar cambios", guardar)
        if d.mostrar():
            self.cargar()

    def eliminar(self, cl):
        if not self.app.confirmar(f"¿Eliminar a «{cl['nombre']}» del catálogo de clientes?"):
            return
        if self.llamar("clientes.eliminar", idCliente=cl["idCliente"]):
            self.cargar()

    def historial(self, cl):
        datos = self.llamar("clientes.obtener", idCliente=cl["idCliente"])
        if not datos:
            return
        d = Dialogo(self.app, f"Historial de {datos['nombre']}", ancho=760)
        w.resumen(d.cuerpo, [("Teléfono", datos["telefono"]), ("Correo", datos["correo"] or "—"),
                             ("Cliente desde", datos["fechaRegistro"][:10]),
                             ("Notas", datos["notas"] or "—")], columnas=2).pack(fill="x", pady=(0, 16))
        tabla = w.Tabla(d.cuerpo, [("Folio", 9), ("Equipo", 22), ("Estado", 15), ("Sucursal", 16), ("Ingreso", 19),
                                   ("Entrega", 19)], desplazable=False, vacio="Sin reparaciones registradas.")
        tabla.pack(fill="x")
        tabla.cargar([[f"#{r['idReparacion']}", r["equipo"], r["nombreEstado"], r["sucursal"], r["fechaIngreso"][:16],
                       r["fechaEntrega"] or "—"] for r in datos["historial"][:12]])
        fila = tk.Frame(d.cuerpo, bg=t.BLANCO)
        fila.pack(fill="x", pady=(16, 0))
        w.Boton(fila, "Cerrar", d.destroy, estilo="secundario").pack(side="right")
        d.mostrar()


def registrar(app):
    """El apartado se muestra dentro de Configuración (módulo configuracion)."""
