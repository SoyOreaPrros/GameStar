"""Pruebas de feature/reparaciones (versión 1.1): reparaciones por local, cliente del
catálogo (RF13) y filtros de la consulta."""

import unittest

from gamestar.nucleo.errores import ErrorValidacion
from tests.base import CasoGameStar


class PruebasReparacionesLocales(CasoGameStar):
    def setUp(self):
        super().setUp()
        self.admin = self.crear_admin()
        self.admin("usuarios.registrar", nombre="Tec", usuarioAcceso="tec", contrasena="1", rol="EMPLEADO", idSucursal=1)
        self.emp1, _ = self.en_terminal("tec", "1", 1)
        self.emp2, _ = self.en_terminal("tec", "1", 2)

    def reparar(self, sesion=None, **kw):
        datos = {"cliente": "Luis Pérez", "telefono": "228 123 4567", "equipo": "PS5", "falla": "No da imagen"} | kw
        return (sesion or self.emp1)("reparaciones.registrar", **datos)

    def test_reparacion_queda_en_su_local(self):
        r = self.reparar(self.emp2, cliente="Ana", telefono="2281112233", equipo="PS4")
        self.assertEqual(r["sucursal"], "Sucursal 2")
        self.assertEqual(self.emp1("reparaciones.buscar", texto=""), [])
        self.assertEqual(len(self.emp2("reparaciones.buscar", texto="")), 1)
        with self.assertRaises(ErrorValidacion):
            self.emp1("reparaciones.actualizar_estado", idReparacion=r["idReparacion"], estado="EN_PROCESO")
        self.emp2("reparaciones.actualizar_estado", idReparacion=r["idReparacion"], estado="EN_PROCESO")
        self.assertEqual(len(self.admin("reparaciones.listar", idSucursal=2)), 1)
        self.assertEqual(self.admin("reparaciones.listar", idSucursal=1), [])
        self.assertEqual(len(self.admin("reparaciones.listar", estado="EN_PROCESO")), 1)
        self.assertEqual(len(self.admin("reparaciones.listar", texto="ana")), 1)
        self.emp2("reparaciones.actualizar_estado", idReparacion=r["idReparacion"], estado="TERMINADA")
        self.assertEqual(len(self.admin("reparaciones.listar", pendientesEntrega=True)), 1)

    def test_cliente_se_registra_y_reutiliza(self):
        a = self.reparar()
        b = self.reparar(cliente="luis perez", telefono="2281234567", equipo="Switch")
        self.assertEqual(a["idCliente"], b["idCliente"])
        c = self.reparar(cliente="Otra Persona")
        self.assertNotEqual(a["idCliente"], c["idCliente"])
        cli = self.emp1("clientes.obtener", idCliente=a["idCliente"])
        self.assertEqual(cli["reparaciones"], 2)
        self.assertEqual({h["equipo"] for h in cli["historial"]}, {"PS5", "Switch"})

    def test_reparacion_con_cliente_del_catalogo(self):
        cli = self.emp1("clientes.registrar", nombre="María", telefono="228 000 1111")
        r = self.emp1("reparaciones.registrar", idCliente=cli["idCliente"], equipo="Xbox", falla="Ruido")
        self.assertEqual((r["cliente"], r["telefono"], r["idCliente"]), ("María", "228 000 1111", cli["idCliente"]))

    def test_cliente_modificado_y_con_historial(self):
        r = self.reparar()
        self.admin("clientes.modificar", idCliente=r["idCliente"], nombre="Luis Pérez Gómez", telefono="2289998877")
        rep = self.admin("reparaciones.obtener", idReparacion=r["idReparacion"])
        self.assertEqual((rep["cliente"], rep["telefono"]), ("Luis Pérez Gómez", "2289998877"))
        with self.assertRaises(ErrorValidacion):  # tiene historial de reparaciones
            self.admin("clientes.eliminar", idCliente=r["idCliente"])


if __name__ == "__main__":
    unittest.main()
