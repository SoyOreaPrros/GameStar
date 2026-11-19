"""Pruebas de feature/reportes-bitacora (versión 1.1): reportes por sucursal y periodo,
exportación a CSV y consulta de la bitácora."""

import csv
import tempfile
import unittest
from pathlib import Path

from gamestar.modulos.reportes_bitacora.exportar import exportar_csv
from gamestar.nucleo import db
from gamestar.nucleo.errores import ErrorPermiso, ErrorValidacion
from tests.base import CasoGameStar


class PruebasReportesPorSucursal(CasoGameStar):
    def setUp(self):
        super().setUp()
        self.admin = self.crear_admin()
        self.admin("usuarios.registrar", nombre="E1", usuarioAcceso="e1", contrasena="1", rol="EMPLEADO", idSucursal=1)
        self.admin("usuarios.registrar", nombre="E2", usuarioAcceso="e2", contrasena="1", rol="EMPLEADO", idSucursal=2)
        pid = self.admin("inventario.registrar_producto", nombre="Juego", idCategoria=1, precio="100", stockMinimo=0,
                         cantidadInicial=0)["idProducto"]
        for suc in (1, 2):
            self.admin("inventario.registrar_entrada", idProducto=pid, idSucursal=suc, cantidad=50)
        self.entrar("e1", "1")("ventas.registrar", lineas=[{"idProducto": pid, "cantidad": 1}], claveOperacion="a")
        self.entrar("e2", "1")("ventas.registrar", lineas=[{"idProducto": pid, "cantidad": 2}], claveOperacion="b")
        self.entrar("e2", "1")("ventas.registrar", lineas=[{"idProducto": pid, "cantidad": 3}], claveOperacion="c")

    def test_reportes_por_sucursal_y_periodo(self):
        r = self.admin("reportes.generar", tipo="VENTAS", idSucursal=2)
        self.assertEqual(len(r["filas"]), 2)
        self.assertIn("Sucursal 2", r["filtros"])
        r = self.admin("reportes.generar", tipo="INVENTARIO", idSucursal=1)
        self.assertIn("Existencia · Sucursal 1", r["columnas"])
        self.assertNotIn("Existencia · Sucursal 2", r["columnas"])
        r = self.admin("reportes.generar", tipo="VENTAS")
        self.assertIn(("Total · Sucursal 2", "500.00"), [tuple(x) for x in r["resumen"]])
        hoy = db.hoy()
        self.assertEqual(len(self.admin("reportes.generar", tipo="VENTAS", desde=hoy, hasta=hoy)["filas"]), 3)
        self.assertEqual(self.admin("reportes.generar", tipo="VENTAS", desde="01/01/2000", hasta="31/12/2000")["filas"], [])
        with self.assertRaises(ErrorValidacion):
            self.admin("reportes.generar", tipo="VENTAS", idSucursal=9)
        self.assertEqual(len(self.admin("reportes.historial")), 5)  # el intento inválido se revirtió
        self.assertEqual(self.admin("reportes.mas_vendidos", idSucursal=1)[0]["unidades"], 1)

    def test_bitacora(self):
        self.assertTrue(self.admin("bitacora.consultar", entidad="Venta"))
        self.assertIn("Venta", self.admin("bitacora.entidades"))
        self.assertTrue(all("venta" in b["accion"].lower() for b in self.admin("bitacora.consultar", texto="venta")))
        with self.assertRaises(ErrorPermiso):
            self.entrar("e1", "1")("bitacora.consultar")


class PruebasExportar(unittest.TestCase):
    def test_exportar_csv(self):
        rep = {"idReporte": 7, "tipo": "VENTAS", "fechaGeneracion": "2026-11-18 10:00:00", "solicitadoPor": "Dueño",
               "filtros": "Sucursal 2", "resumen": [("Ventas", "1")], "columnas": ["Folio", "Total"], "filas": [[1, "10.00"]]}
        with tempfile.TemporaryDirectory() as d:
            ruta = exportar_csv(rep, Path(d))
            filas = list(csv.reader(ruta.open(encoding="utf-8-sig")))
        self.assertIn(["Folio", "Total"], filas)
        self.assertEqual(filas[-1], ["1", "10.00"])


if __name__ == "__main__":
    unittest.main()
