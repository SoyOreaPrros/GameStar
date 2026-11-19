"""Pruebas de develop (versión 1.1): computadora por sucursal, Configuración (clientes,
sucursales), configuración de la terminal y migración de la base de datos."""

import os
import sqlite3
import tempfile
import unittest

from gamestar import config
from gamestar.nucleo import db
from gamestar.nucleo.errores import ErrorPermiso, ErrorValidacion
from gamestar.nucleo.servicios import Despachador
from tests.base import CasoGameStar


class PruebasTerminal(CasoGameStar):
    def setUp(self):
        super().setUp()
        self.admin = self.crear_admin()
        self.admin("usuarios.registrar", nombre="Emp", usuarioAcceso="emp", contrasena="1", rol="EMPLEADO", idSucursal=1)

    def test_sesion_en_local_2(self):
        emp, u = self.en_terminal("emp", "1", 2)
        self.assertEqual((u["idSucursal"], u["sucursal"], u["idSucursalBase"]), (2, "Sucursal 2", 1))
        self.assertEqual(emp("usuarios.sesion")["sucursal"], "Sucursal 2")

    def test_sin_sucursal_configurada_usa_la_del_usuario(self):
        _, u = self.en_terminal("emp", "1", None)
        self.assertEqual(u["idSucursal"], 1)

    def test_sucursal_inexistente(self):
        with self.assertRaises(ErrorValidacion):
            self.en_terminal("emp", "1", 9)

    def test_estado_inicial_informa_la_terminal(self):
        r = self.publico("usuarios.estado_inicial", idSucursal=2)
        self.assertEqual(r["terminal"]["nombre"], "Sucursal 2")


class PruebasSucursales(CasoGameStar):
    def setUp(self):
        super().setUp()
        self.admin = self.crear_admin()
        self.admin("usuarios.registrar", nombre="Ana", usuarioAcceso="ana", contrasena="1", rol="EMPLEADO", idSucursal=2)

    def test_sucursales(self):
        s = self.admin("sucursales.modificar", idSucursal=2, nombre="Local Centro", direccion="Av. Xalapa 10")
        self.assertEqual((s["nombre"], s["direccion"]), ("Local Centro", "Av. Xalapa 10"))
        with self.assertRaises(ErrorValidacion):
            self.admin("sucursales.modificar", idSucursal=1, nombre="local centro")
        with self.assertRaises(ErrorPermiso):
            self.entrar("ana", "1")("sucursales.modificar", idSucursal=1, nombre="X")
        self.assertEqual(len(self.admin("configuracion.resumen")["sucursales"]), 2)


class PruebasClientes(CasoGameStar):
    def setUp(self):
        super().setUp()
        self.admin = self.crear_admin()
        self.admin("usuarios.registrar", nombre="Tec", usuarioAcceso="tec", contrasena="1", rol="EMPLEADO", idSucursal=1)
        self.emp = self.entrar("tec", "1")

    def test_registrar_buscar_y_obtener(self):
        c = self.emp("clientes.registrar", nombre="María López", telefono="228 000 1111", correo="maria@correo.com")
        self.assertEqual(len(self.emp("clientes.buscar", texto="0001111")), 1)
        self.assertEqual(len(self.emp("clientes.buscar", texto="maria")), 1)
        self.assertEqual(self.emp("clientes.obtener", idCliente=c["idCliente"])["historial"], [])

    def test_validaciones(self):
        with self.assertRaises(ErrorValidacion):
            self.emp("clientes.registrar", nombre="X", telefono="sin numero")
        with self.assertRaises(ErrorValidacion):
            self.emp("clientes.registrar", nombre="X", telefono="228", correo="no-es-correo")

    def test_modificar_y_eliminar_solo_admin(self):
        c = self.emp("clientes.registrar", nombre="Luis", telefono="2281234567")
        with self.assertRaises(ErrorPermiso):
            self.emp("clientes.modificar", idCliente=c["idCliente"], nombre="L", telefono="1")
        with self.assertRaises(ErrorPermiso):
            self.emp("clientes.eliminar", idCliente=c["idCliente"])
        c = self.admin("clientes.modificar", idCliente=c["idCliente"], nombre="Luis Pérez", telefono="2289998877")
        self.assertEqual(c["nombre"], "Luis Pérez")
        self.admin("clientes.eliminar", idCliente=c["idCliente"])
        self.assertEqual(self.admin("clientes.listar"), [])


class PruebasArchivoConfiguracion(unittest.TestCase):
    def test_guardar_terminal_conserva_config(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = os.path.join(d, "config.ini")
            with open(ruta, "w", encoding="utf-8") as f:
                f.write("; comentario\n[conexion]\nmodo = red\nservidor = 192.168.1.10\n\n[terminal]\nsucursal = 1\n\n"
                        "[servidor]\npuerto = 9000\n")
            config.guardar_terminal(2, "Caja Local 2", ruta)
            cfg = config.cargar(ruta)
            self.assertEqual((cfg.sucursal, cfg.nombre_terminal, cfg.modo, cfg.servidor_host, cfg.servidor_puerto),
                             (2, "Caja Local 2", "red", "192.168.1.10", 9000))
            self.assertIn("; comentario", open(ruta, encoding="utf-8").read())


class PruebasMigracion(unittest.TestCase):
    """Una base de datos de la versión 1.0 se actualiza sola al arrancar."""

    def test_migra_base_v1(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = os.path.join(d, "v1.db")
            con = sqlite3.connect(ruta)
            con.executescript("""
                CREATE TABLE sucursal (idSucursal INTEGER PRIMARY KEY AUTOINCREMENT, nombre TEXT NOT NULL);
                CREATE TABLE usuario (idUsuario INTEGER PRIMARY KEY AUTOINCREMENT, nombre TEXT NOT NULL,
                    usuarioAcceso TEXT NOT NULL UNIQUE COLLATE NOCASE, contrasena TEXT NOT NULL, rol TEXT NOT NULL,
                    idSucursal INTEGER NOT NULL REFERENCES sucursal (idSucursal));
                CREATE TABLE reparacion (idReparacion INTEGER PRIMARY KEY AUTOINCREMENT, cliente TEXT NOT NULL,
                    telefono TEXT NOT NULL, equipo TEXT NOT NULL, falla TEXT NOT NULL, estado TEXT NOT NULL,
                    fechaIngreso TEXT NOT NULL, fechaEntrega TEXT, idUsuario INTEGER NOT NULL,
                    idSucursal INTEGER NOT NULL);
                INSERT INTO sucursal (nombre) VALUES ('Sucursal 1'), ('Sucursal 2');
                INSERT INTO usuario (nombre, usuarioAcceso, contrasena, rol, idSucursal) VALUES ('A', 'a', 'x', 'ADMINISTRADOR', 1);
                INSERT INTO reparacion (cliente, telefono, equipo, falla, estado, fechaIngreso, idUsuario, idSucursal)
                    VALUES ('Ana', '228', 'PS4', 'f', 'PENDIENTE', '2026-01-01 10:00:00', 1, 1),
                           ('Ana', '228', 'PS5', 'f', 'PENDIENTE', '2026-01-02 10:00:00', 1, 1);
            """)
            con.close()
            Despachador(ruta)
            con = db.conectar(ruta)
            self.assertEqual(con.execute("SELECT activo FROM usuario").fetchone()[0], 1)
            self.assertEqual(con.execute("SELECT COUNT(*) FROM cliente").fetchone()[0], 1)
            self.assertEqual(con.execute("SELECT COUNT(DISTINCT idCliente) FROM reparacion").fetchone()[0], 1)
            self.assertEqual(con.execute("SELECT direccion FROM sucursal WHERE idSucursal = 1").fetchone()[0], "")
            con.close()
            Despachador(ruta)  # arrancar de nuevo no duplica nada


if __name__ == "__main__":
    unittest.main()
