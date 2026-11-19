"""Pruebas de feature/usuarios-acceso (versión 1.1): Configuración → Usuarios y Roles y permisos:
baja y reactivación, último administrador activo, filtros, resumen por sucursal, bitácora de
cambios de usuarios y cambio de la contraseña propia (RF18-RF21)."""

import unittest

from gamestar.nucleo import db
from gamestar.nucleo.errores import ErrorSesion, ErrorValidacion
from tests.base import CasoGameStar


class PruebasUsuariosRoles(CasoGameStar):
    def setUp(self):
        super().setUp()
        self.admin = self.crear_admin()
        self.ana = self.admin("usuarios.registrar", nombre="Ana", usuarioAcceso="ana", contrasena="1", rol="EMPLEADO",
                              idSucursal=2)

    def test_baja_y_reactivacion(self):
        sesion = self.entrar("ana", "1")
        u = self.admin("usuarios.cambiar_estado", idUsuario=self.ana["idUsuario"], activo=False)
        self.assertFalse(u["activo"])
        with self.assertRaises(ErrorSesion):  # su sesión abierta se cierra
            sesion("inventario.consultar")
        with self.assertRaises(ErrorValidacion):
            self.entrar("ana", "1")
        self.admin("usuarios.cambiar_estado", idUsuario=self.ana["idUsuario"], activo=True)
        self.entrar("ana", "1")

    def test_no_se_desactiva_a_si_mismo_ni_al_ultimo_admin(self):
        with self.assertRaises(ErrorValidacion):
            self.admin("usuarios.cambiar_estado", idUsuario=1, activo=False)
        otro = self.admin("usuarios.registrar", nombre="Socio", usuarioAcceso="socio", contrasena="1",
                          rol="ADMINISTRADOR", idSucursal=1)
        socio = self.entrar("socio", "1")
        socio("usuarios.cambiar_estado", idUsuario=1, activo=False)
        with self.assertRaises(ErrorValidacion):  # ya es el único administrador activo
            socio("usuarios.asignar_rol", idUsuario=otro["idUsuario"], rol="EMPLEADO")

    def test_filtros_resumen_y_bitacora(self):
        self.assertEqual([u["usuarioAcceso"] for u in self.admin("usuarios.listar", rol="EMPLEADO")], ["ana"])
        self.assertEqual(len(self.admin("usuarios.listar", idSucursal=1)), 1)
        self.assertEqual(len(self.admin("usuarios.listar", texto="an")), 1)
        resumen = {r["sucursal"]: r for r in self.admin("usuarios.resumen_roles")}
        self.assertEqual((resumen["Sucursal 1"]["administradores"], resumen["Sucursal 2"]["empleados"]), (1, 1))
        self.admin("usuarios.asignar_rol", idUsuario=self.ana["idUsuario"], rol="ADMINISTRADOR")
        con = db.conectar(self.ruta)
        acciones = [f[0] for f in con.execute("SELECT accion FROM bitacora WHERE entidad = 'Usuario'")]
        con.close()
        self.assertTrue(any("Empleado -> Administrador" in a for a in acciones))

    def test_cambiar_contrasena_propia(self):
        ana = self.entrar("ana", "1")
        with self.assertRaises(ErrorValidacion):
            ana("usuarios.cambiar_contrasena", actual="mal", nueva="2")
        ana("usuarios.cambiar_contrasena", actual="1", nueva="nueva")
        self.entrar("ana", "nueva")


if __name__ == "__main__":
    unittest.main()
