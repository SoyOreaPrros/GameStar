"""Módulos funcionales del sistema. Cada uno se desarrolla en su propia rama:

    usuarios_acceso    -> feature/usuarios-acceso
    reportes_bitacora  -> feature/reportes-bitacora
    inventario         -> feature/inventario
    ventas             -> feature/ventas
    reparaciones       -> feature/reparaciones
    clientes           -> versión 1.1 (RF13, catálogo de clientes)
    configuracion      -> versión 1.1 (pantalla Configuración del administrador)

Cada módulo contiene ``servicios.py`` (modelo: lógica de negocio y datos) y
``pantallas.py`` (vista). El núcleo los descubre automáticamente, así que integrar una rama
solo agrega su carpeta.
"""
