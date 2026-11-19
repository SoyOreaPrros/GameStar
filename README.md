# GameStar · Sistema de ventas, inventario y reparaciones

Punto de venta (POS) de escritorio en Python para la tienda/taller **GameStar**, construido a
partir del documento *PRY03 – Proyecto Semestral (Equipo Rosa)* y del prototipo
*GameStar Diseño Final*. Instituto Tecnológico Superior de Xalapa · Ingeniería de Software.

Solo usa la biblioteca estándar de Python (Tkinter, sqlite3, http.server): no requiere
pagos, suscripciones ni dependencias externas (restricción 1.4.3).

## Requisitos de instalación

- Python 3.10 o superior con Tkinter (el instalador oficial de Python para Windows y macOS
  ya lo incluye; en Linux, paquete `python3-tk`).
- Una computadora que actúe como servidor y al menos dos laptops, una por sucursal (1.4.2).

## Ejecución

### Dos locales (instalación real)

| Computadora | Qué hacer |
|---|---|
| **Local 1** (servidor + caja de la Sucursal 1) | Doble clic en `iniciar_local1.bat`. Abre la ventana del servidor (base de datos central en `datos/gamestar.db`) y la caja. Usa `config.local1.ini`. |
| **Local 2** (caja de la Sucursal 2) | En `config.local2.ini` escribe en `servidor` la IP que muestra la ventana del servidor del local 1; luego doble clic en `iniciar_local2.bat`. |

Cada computadora se identifica con la sección `[terminal]` de su archivo de configuración
(`sucursal = 1` o `sucursal = 2`). Todo lo que se registra desde una computadora —ventas,
salidas de inventario, refacciones, reparaciones y la cantidad inicial de un producto— se
asigna a **su** sucursal, sin importar la sucursal base del usuario que inicie sesión. Ambas
cajas ven las existencias de las dos sucursales en tiempo real. La sucursal de una
computadora también se puede cambiar desde **Configuración → Esta computadora**.

En Linux/macOS: `GAMESTAR_CONFIG=config.local1.ini python -m gamestar.servidor` y
`GAMESTAR_CONFIG=config.local1.ini python -m gamestar` (igual con `config.local2.ini`).

### Un solo equipo (pruebas/demostración)

`modo = local` en `config.ini`; luego `python -m gamestar`. Con `[terminal] sucursal` vacío
se usa la sucursal de cada usuario.

En el primer arranque no existen usuarios: la pantalla de inicio pide crear la cuenta del
administrador (dueño del local). Después, el administrador registra a los empleados en
**Configuración → Usuarios**.

Pruebas automatizadas: `python -m unittest discover -s tests -t .`

## Arquitectura Modelo–Vista–Controlador

| Capa | Dónde | Responsabilidad |
|---|---|---|
| **Modelo** | `nucleo/esquema.py`, `nucleo/db.py`, `nucleo/reglas.py` y `modulos/<módulo>/servicios.py` | Tablas, migraciones, reglas de negocio y acceso a datos. No importa nada de la interfaz. |
| **Controlador** | `nucleo/servicios.py` (`Despachador`), `servidor.py`, `cliente/conexion.py` y `App.llamar` | Recibe cada petición de la vista, valida la sesión y la sucursal de la computadora, aplica el control por rol (RNF03), abre la transacción (RNF02) e invoca el modelo; regresa el resultado o el error a la vista. |
| **Vista** | `ui/` (ventana, menú, componentes) y `modulos/<módulo>/pantallas.py` | Pantallas Tkinter. Solo muestran datos y envían acciones al controlador con `self.llamar("servicio", ...)`; nunca tocan la base de datos. |

La vista y el modelo pueden estar en computadoras distintas (caja del local 2 → servidor del
local 1) sin cambiar código: el controlador habla por HTTP/JSON (`ConexionRed`) o en el mismo
proceso (`ConexionLocal`).

## Configuración (administrador)

La tarjeta **Configuración** del menú del administrador reúne:

| Apartado | Contenido |
|---|---|
| Usuarios | Registrar (RF19), modificar (RF20), asignar rol (RF21), dar de baja / reactivar; filtros por rol y sucursal; resumen de roles por sucursal. |
| Roles y permisos | Matriz de funciones por rol, generada del propio menú (RNF03). |
| Clientes | Catálogo de clientes del taller (RF13): alta, modificar contacto, historial de equipos, eliminar si no tiene reparaciones. |
| Sucursales | Nombre y dirección de cada local, usuarios activos, ventas del día y reparaciones abiertas. |
| Esta computadora | Sucursal de la caja, conexión, archivo de configuración; cambiar la sucursal de la computadora. |
| Bitácora | Consulta de solo lectura de la bitácora inalterable (RNF04) con filtros. |

Cualquier usuario puede cambiar su propia contraseña con el enlace **Mi contraseña** del encabezado.

## Trazabilidad de requisitos funcionales

Todas las funciones operan igual desde la computadora del local 1 y la del local 2; la
columna "Por local" indica cómo se separan los datos de cada sucursal.

| RF | Requisito | Modelo (servicio) | Vista | Por local |
|---|---|---|---|---|
| RF01 | Registrar producto | `inventario.registrar_producto` | Gestionar catálogo | Cantidad inicial en la sucursal elegida (por omisión, la de la computadora) |
| RF02 | Modificar producto | `inventario.modificar_producto`, `inventario.registrar_entrada` | Gestionar catálogo | Entradas por sucursal |
| RF03 | Eliminar producto | `inventario.eliminar_producto` | Gestionar catálogo | — |
| RF04 | Consultar inventario | `inventario.consultar` | Consultar inventario | Existencia de cada sucursal; se marca la de esta caja |
| RF05 | Buscar producto | `inventario.consultar(texto)` | Consultar inventario / Registrar venta | — |
| RF06 | Filtrar productos | `inventario.consultar(idCategoria)` | Consultar inventario | — |
| RF07 | Detectar stock bajo (≤ 5) | `nucleo/reglas.es_stock_bajo`, `inventario.alertas` | Alertas de stock bajo, aviso al vender | Alerta por sucursal |
| RF08 | Registrar venta | `ventas.registrar` | Registrar venta | Se vende con la existencia de la caja |
| RF09 | Actualizar stock por venta | `inventario.salida` (misma transacción) | — | Descuenta solo del local que vende |
| RF10 | Consultar ventas | `ventas.historial`, `ventas.detalle`, `ventas.totales` | Historial de ventas | Filtro por sucursal y fechas; totales por local |
| RF11 | Almacenar historial de ventas | tablas `venta`, `detalleventa` | — | Cada venta guarda su sucursal |
| RF12 | Registrar reparación | `reparaciones.registrar` | Registrar reparación (paso 1) | Se registra en la sucursal de la caja |
| RF13 | Registrar cliente de reparación | `clientes.*`, `resolver_cliente` | Paso 1 (cliente frecuente) y Configuración → Clientes | Catálogo común a ambos locales |
| RF14 | Registrar equipo | `reparaciones.registrar` | Paso 1 | — |
| RF15 | Actualizar estado | `reparaciones.actualizar_estado` | Paso 2 | El empleado atiende las de su local |
| RF16 | Consultar reparaciones | `reparaciones.listar`, `reparaciones.obtener` | Consultar reparaciones | Filtro por sucursal, estado y "por entregar" |
| RF17 | Registrar entrega | `reparaciones.registrar_entrega` | Paso 4 | — |
| RF18 | Iniciar sesión | `usuarios.iniciar_sesion` | Inicio de sesión | La sesión queda ligada a la sucursal de la computadora |
| RF19 | Registrar usuarios | `usuarios.registrar` | Configuración → Usuarios | Sucursal base del usuario |
| RF20 | Modificar usuarios | `usuarios.modificar`, `usuarios.cambiar_estado` | Configuración → Usuarios | — |
| RF21 | Asignar roles | `usuarios.asignar_rol` | Configuración → Usuarios / Roles y permisos | — |
| RF22 | Reporte de inventario | `reportes.generar(INVENTARIO)` | Generar reportes (+ CSV) | Por sucursal o ambas |
| RF23 | Reporte de ventas | `reportes.generar(VENTAS)` | Generar reportes (+ CSV) | Por sucursal y periodo; total por local |
| RF24 | Reporte de reparaciones | `reportes.generar(REPARACIONES)` | Generar reportes (+ CSV) | Por sucursal y periodo |

## Ramas

| Rama | Contenido | Requisitos / casos de uso |
|---|---|---|
| `main` | Núcleo: esquema de base de datos (diagrama de clases 2.3), transacciones, control de acceso por rol, servidor central, conexión cliente y armazón de la interfaz | RNF02, RNF03, RNF06, RNF07, RFBD01, RFBD02, RFBD10 |
| `feature/usuarios-acceso` | Inicio de sesión, acceso denegado, gestionar usuarios | RF18–RF21, CU-01, CU-10, CU-11, CU-12 |
| `feature/reportes-bitacora` | Bitácora de auditoría inalterable, generar reportes, estadística de productos más vendidos | RF22–RF24, RFBD09, RNF04, CU-15 |
| `feature/inventario` | Consultar inventario, catálogo, alertas de stock bajo, movimientos | RF01–RF07, RFBD03, RFBD07, RFBD11, RFBD12, RNF01, CU-02, CU-07, CU-08, CU-09, CU-16 |
| `feature/ventas` | Registrar venta, registro de venta, historial de ventas | RF08–RF11, RFBD04–RFBD06, RNF02, RNF05, CU-03, CU-13 |
| `feature/reparaciones` | Flujo de 4 pasos (registrar, actualizar estado, refacciones usadas, entrega) y consultar reparaciones | RF12–RF17, RFBD08, RFBD10, CU-04, CU-05, CU-06, CU-14 |
| (versión 1.1) | Computadora por sucursal (local 1 / local 2), Configuración (usuarios y roles, clientes, sucursales, esta computadora, bitácora), catálogo de clientes, filtros por sucursal y fechas, exportar reportes a CSV, migración automática de la base de datos | RF01–RF24 en ambos locales, RF13, RNF03, RNF04 |

Cada módulo vive en `gamestar/modulos/<módulo>/` con `servicios.py` (modelo) y
`pantallas.py` (vista). El núcleo los descubre automáticamente, así que integrar una rama
solo agrega su carpeta. Las ramas se integraron a `main` en este orden:
usuarios-acceso → reportes-bitacora → inventario → ventas → reparaciones.

## Estructura

```
gamestar/
  nucleo/        base de datos, esquema, reglas, seguridad, despachador de servicios
  cliente/       conexión de la interfaz (red o local)
  servidor.py    servidor central HTTP/JSON
  ui/            ventana, encabezado, menú por rol y componentes visuales
  modulos/       usuarios_acceso, reportes_bitacora, inventario, ventas, reparaciones,
                 clientes, configuracion
tests/           pruebas por rama y de la versión 1.1 (test_mejoras.py)
config.ini       modo de conexión, base de datos y sucursal de la computadora
config.local1.ini / config.local2.ini   configuración lista para cada local
iniciar_local1.bat / iniciar_local2.bat lanzadores para Windows
```

## Cómo se atienden los requisitos no funcionales

- **RNF01 (< 2 s):** índices en la base de datos y búsqueda en el servidor; hay una prueba
  con 3 000 productos.
- **RNF02 (consistencia ante cortes):** cada operación es una transacción atómica; si la red
  se cae, la venta se completa o se revierte por entero. Cada venta lleva una clave única,
  por lo que reintentarla después de un corte no la duplica ni descuadra el stock.
- **RNF03 (acceso por rol):** el servidor valida el rol en cada llamada y el menú solo
  muestra las funciones del perfil. Un cambio de rol aplica de inmediato.
- **RNF04 (bitácora inalterable):** ventas, cambios de inventario y cambios de estado de
  reparaciones se registran con usuario, fecha y hora; disparadores de la base de datos
  impiden modificar o borrar la bitácora.
- **RNF05 (≤ 3 interacciones):** cantidad → «Agregar» → «Confirmar venta».
- **RNF06 (modularidad):** la lógica de negocio no depende de la interfaz; un lector de
  códigos de barras podría añadirse como otro módulo sin tocar el núcleo.
- **RNF07 (dos laptops simultáneas):** servidor multihilo con escrituras serializadas;
  hay una prueba con dos clientes vendiendo el mismo producto a la vez.

## Decisiones donde el documento no especifica un detalle

Estas decisiones son las mínimas necesarias para que el sistema funcione; se señalan para
que el equipo las valide o ajuste:

1. **Teléfono del cliente** en reparaciones: se agregó al modelo por el resultado 3 de la
   evaluación del prototipo y el diseño final; se pide como dato obligatorio.
2. **Importes** se guardan en centavos (SQLite no tiene tipo DECIMAL) y se muestran con formato 0.00.
3. **Cantidad inicial** de un producto nuevo (CU-07) se asigna a la sucursal que se elija
   en el formulario (por omisión, la de la computadora); en las demás inicia en 0.
4. **Entradas de mercancía:** el documento define "Entrada" (glosario, RFBD07) pero no un
   caso de uso propio; se registran desde el diálogo *Modificar producto* (sección opcional
   "Entrada de mercancía").
5. **Eliminar producto (RFBD11):** como todo producto tiene un registro de inventario por
   sucursal, se impide la eliminación si tiene existencias, ventas, refacciones usadas o
   movimientos; si no tiene nada de eso, se elimina junto con sus registros vacíos.
6. **Stock bajo:** existencia ≤ 5 o menor que el stock mínimo (glosario, CU-16 y nota del
   prototipo). El diccionario de datos dice "igual o menor" al mínimo; se siguió la mayoría
   de las fuentes.
7. **Siempre queda al menos un administrador:** no se permite quitar el rol al último.
8. **Registrar venta** es solo del empleado, como en el diagrama de casos de uso.
9. **Bitácora:** se consulta en Configuración → Bitácora (solo lectura). Además de lo que
   pide RNF04 se registran los cambios de usuarios, clientes y sucursales.
10. **RFBD13 (sincronización):** al haber una base de datos central, ambas sucursales ven el
    mismo inventario en tiempo real. Si la red falla, la operación no se aplica y se avisa
    al usuario; no hay un modo sin conexión con cola de pendientes.
11. **Registro de venta emitido:** se genera como comprobante digital de texto en la carpeta
    `comprobantes/` y se abre con el programa predeterminado.
12. **Datos base:** dos sucursales ("Sucursal 1" y "Sucursal 2") y las categorías
    Videojuegos, Consolas y Accesorios, tomadas de los ejemplos del documento.
13. **Historial de reparaciones:** las reparaciones nunca se borran, lo que cumple con
    conservarlas al menos una semana.
14. **Sucursal de trabajo = sucursal de la computadora.** Un usuario puede iniciar sesión en
    cualquiera de los dos locales; lo que registre se asigna al local de la computadora. Su
    "sucursal base" (CU-10) queda como dato del personal. Si `[terminal] sucursal` está vacío
    se usa la sucursal base, como en la versión 1.0.
15. **Reparaciones por local:** el empleado solo localiza y actualiza las reparaciones recibidas
    en su local, porque las refacciones se descuentan de ese inventario y el equipo se entrega
    ahí. El administrador ve las de ambos locales.
16. **Clientes (RF13):** se agregó la tabla `cliente`. Al registrar una reparación el cliente se
    elige del catálogo o se reutiliza si coincide nombre y teléfono; si no, se da de alta. La
    reparación conserva una copia del nombre y teléfono.
17. **Baja de usuarios:** en lugar de borrar (rompería el historial de ventas y bitácora) se
    desactiva; un usuario dado de baja no puede iniciar sesión y su sesión abierta se cierra.
18. **Fecha de entrega:** no puede ser anterior a la fecha de ingreso de la reparación.
19. **Migración:** una base de datos de la versión 1.0 se actualiza sola al arrancar (agrega
    columnas y enlaza las reparaciones existentes con su cliente); no se pierde información.

Fuera de alcance según 1.2.4: códigos QR y de barras, y cobro automático con tarjeta.
