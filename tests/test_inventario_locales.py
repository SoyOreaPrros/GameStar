"""Pruebas de feature/inventario (versión 1.1): existencia inicial en el local elegido."""

import unittest

from gamestar.nucleo.errores import ErrorValidacion
from tests.base import CasoGameStar


class PruebasInventarioLocales(CasoGameStar):
    def setUp(self):
        super().setUp()
        self.crear_admin()

    def existencias(self, sesion, pid):
        return [x for x in sesion("inventario.consultar")["productos"] if x["idProducto"] == pid][0]["existencias"]

    def test_admin_en_local_2_registra_inventario_inicial_alli(self):
        admin2, _ = self.en_terminal("dueno", "Clave123", 2)
        p = admin2("inventario.registrar_producto", nombre="Control", idCategoria=3, precio="500", stockMinimo=1,
                   cantidadInicial=4)
        self.assertEqual(self.existencias(admin2, p["idProducto"]), {"1": 0, "2": 4})

    def test_sucursal_inicial_elegida(self):
        admin2, _ = self.en_terminal("dueno", "Clave123", 2)
        p = admin2("inventario.registrar_producto", nombre="Cable", idCategoria=3, precio="50", stockMinimo=1,
                   cantidadInicial=7, idSucursalInicial=1)
        self.assertEqual(self.existencias(admin2, p["idProducto"]), {"1": 7, "2": 0})
        with self.assertRaises(ErrorValidacion):
            admin2("inventario.registrar_producto", nombre="X", idCategoria=3, precio="5", stockMinimo=0,
                   cantidadInicial=1, idSucursalInicial=9)


if __name__ == "__main__":
    unittest.main()
