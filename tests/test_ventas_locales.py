"""Pruebas de feature/ventas (versión 1.1): cada computadora vende con la existencia de su
local, e historial con filtros por sucursal y fechas."""

import unittest

from gamestar.nucleo import db
from gamestar.nucleo.errores import ErrorValidacion
from tests.base import CasoGameStar


class PruebasVentasLocales(CasoGameStar):
    def setUp(self):
        super().setUp()
        self.admin = self.crear_admin()
        self.admin("usuarios.registrar", nombre="Emp", usuarioAcceso="emp", contrasena="1", rol="EMPLEADO", idSucursal=1)
        self.pid = self.admin("inventario.registrar_producto", nombre="Mario Kart", idCategoria=1, precio="100",
                              stockMinimo=0, cantidadInicial=0)["idProducto"]
        for suc in (1, 2):
            self.admin("inventario.registrar_entrada", idProducto=self.pid, idSucursal=suc, cantidad=20)

    def existencias(self):
        return self.admin("inventario.consultar")["productos"][0]["existencias"]

    def vender(self, sesion, cantidad, clave):
        return sesion("ventas.registrar", lineas=[{"idProducto": self.pid, "cantidad": cantidad}], claveOperacion=clave)

    def test_venta_en_local_2_descuenta_de_local_2(self):
        emp, _ = self.en_terminal("emp", "1", 2)  # empleado del local 1 cubriendo el local 2
        v = self.vender(emp, 3, "t2")
        self.assertEqual(v["sucursal"], "Sucursal 2")
        self.assertEqual(self.existencias(), {"1": 20, "2": 17})
        self.assertEqual(emp("ventas.productos")[0]["existencia"], 17)

    def test_venta_en_local_1(self):
        emp, _ = self.en_terminal("emp", "1", 1)
        self.vender(emp, 5, "t1")
        self.assertEqual(self.existencias(), {"1": 15, "2": 20})

    def test_historial_y_totales(self):
        e1, _ = self.en_terminal("emp", "1", 1)
        e2, _ = self.en_terminal("emp", "1", 2)
        self.vender(e1, 1, "a")
        self.vender(e2, 2, "b")
        self.vender(e2, 3, "c")
        self.assertEqual(len(self.admin("ventas.historial")), 3)
        self.assertEqual(len(self.admin("ventas.historial", idSucursal=2)), 2)
        hoy = db.hoy()
        self.assertEqual(len(self.admin("ventas.historial", desde=hoy, hasta=hoy)), 3)
        self.assertEqual(self.admin("ventas.historial", desde="01/01/2000", hasta="31/12/2000"), [])
        with self.assertRaises(ErrorValidacion):
            self.admin("ventas.historial", desde="31/12/2030", hasta="01/01/2030")
        t = self.admin("ventas.totales")
        self.assertEqual((t["ventas"], t["total"]), (3, "600.00"))
        self.assertEqual({s["sucursal"]: s["total"] for s in t["porSucursal"]},
                         {"Sucursal 1": "100.00", "Sucursal 2": "500.00"})


if __name__ == "__main__":
    unittest.main()
