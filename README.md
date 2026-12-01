# InventaPro — inventario y punto de venta para cualquier negocio

Programa de escritorio para Windows hecho con [Flet](https://flet.dev) 1.0.5 (Python + Flutter), con la misma
estructura que HuellaControl: un motor sin interfaz (`src/nucleo`) y la interfaz de escritorio (`src/interfaz`).
Se adapta a cualquier rubro (bodega, ferretería, botica, ropa, tecnología, librería, restaurante, distribuidora u
otro): el asistente inicial prepara las categorías, las unidades de medida y el control de lotes que necesita cada
uno. Todo se guarda en el equipo (SQLite); para llevar los datos a otra PC se exporta un respaldo cifrado.

## Funciones

**Punto de venta**
- Búsqueda por nombre, código o **lectora de códigos de barras** (escribe el código + Enter y se agrega solo);
  `3*código` agrega 3 unidades. Grilla de productos por categoría con stock a la vista.
- Carrito con cantidades (enteras o con decimales para kilos, metros y litros), **presentaciones** (caja x 12,
  rollo x 100 m) con su propio precio y código de barras, **precio por mayor** automático desde cierta cantidad,
  descuentos por línea y a toda la venta (el cajero tiene un tope configurable).
- Cobro en efectivo (botones de billetes y **vuelto**), tarjeta, Yape/Plin, transferencia o **al crédito** con pago a
  cuenta y límite por cliente. Nota de venta, boleta o factura con series y correlativos propios.
- **Ventas en espera** para atender a otro cliente, **cotización** en PDF y comprobante en ticket de 80/58 mm o A4
  (con el importe en letras). Atajos: F1 vender · F2 buscar · F4 cliente · F6 descuento · F8 en espera · F9 cobrar.

**Inventario**
- **Kardex valorizado** con costo promedio ponderado: cada entrada o salida queda con su documento, costo y saldo.
- **Lotes y vencimientos** con salida FEFO (primero lo que vence antes) y alertas de lotes por vencer o vencidos.
- **Varios almacenes o tiendas** con traslados que conservan el costo y los lotes.
- Ajustes de stock con motivo (merma, vencido, robo, sobrante…), **toma de inventario física** con modo escáner
  (cada lectura suma 1) y aplicación de diferencias, stock mínimo/máximo y reposición sugerida.
- Productos con imagen, marca, ubicación, impuesto (gravado, exonerado, inafecto) y servicios sin stock.
  Importación y exportación del catálogo en Excel/CSV, **etiquetas con código de barras** (EAN-13 o Code 39) y
  precio en hojas A4 de 3 tamaños, y generación de códigos internos.

**Compras, caja y cuentas**
- **Compras** a proveedores (factura, boleta, guía) con costos con o sin IGV, compra por presentación, lotes,
  pago al contado, parcial o al crédito y **cuentas por pagar**; la anulación saca la mercadería del stock.
- **Caja**: apertura con monto inicial, ingresos y egresos, pagos a proveedores desde la gaveta, **arqueo por
  denominación** y cierre impreso con sobrante o faltante.
- **Clientes** con estado de cuenta, cobros (abonos aplicados a las ventas más antiguas) y **cuentas por cobrar**.
- Anulación de ventas con motivo: el stock vuelve con el mismo costo y lote, y el efectivo de una caja ya cerrada
  sale como egreso de la abierta.

**Gestión**
- **Panel**: ventas, ticket promedio y utilidad del día, gráfico de 14 días, formas de pago, más vendidos y alertas
  (agotados, bajo mínimo, vencimientos, cobros, pagos, caja abierta de otro día, productos bajo el costo, respaldo).
- **14 reportes** en pantalla y en **Excel, PDF y CSV** con el logo del negocio: ventas, por producto, por categoría,
  por vendedor, utilidad por día, inventario valorizado, stock bajo, lotes por vencer, kardex, compras, cuentas por
  cobrar y por pagar, cierres de caja y productos sin ventas.
- **Usuarios y roles**: administrador, supervisor, cajero (no ve costos ni utilidades) y almacenero. Contraseñas con
  scrypt, bloqueo por intentos, cierre por inactividad (salvo con una venta a medio hacer) y **bitácora** de todo.
- **Ajustes**: negocio y marca (logo, color, tema claro/oscuro), moneda e impuesto (IGV incluido o agregado, 0 %
  para Amazonía/NRUS u otro país), comprobantes y series, almacenes, categorías y unidades, respaldos.
- **Respaldos**: copia diaria local, copia diaria en USB/disco externo y respaldo cifrado (AES-256-GCM) para migrar.
- **Guías de uso**: la primera vez que cada usuario entra, un recorrido por el programa explica para qué sirve cada
  sección del menú; luego, al abrir cada vista por primera vez, su propia guía resalta sus componentes (buscar,
  cobrar, filtros, tablas…) uno por uno. Se avanza con «Siguiente» o las flechas y Esc la cierra. Desde **Ayuda**,
  en la barra de estado, se repiten cuando se quiera, se ven los atajos de teclado y se activan o desactivan.

> Los comprobantes se numeran internamente. Para que una boleta o factura tenga validez tributaria debe emitirse
> electrónicamente (SUNAT o un proveedor OSE/PSE); el texto de la leyenda se configura en Ajustes.

## Estructura

```
src/main.py                Punto de entrada (ventana, instancia única)
src/nucleo/                Motor sin interfaz
  config.py                Rutas, rubros, unidades, roles y permisos, ajustes por defecto
  basedatos.py             SQLite: esquema, catálogos, productos, clientes, proveedores, usuarios, bitácora
  inventario.py            Kardex, costo promedio, lotes FEFO, ajustes, traslados, tomas de inventario
  ventas.py                Cálculo de impuestos, venta, anulación, cobros y caja
  compras.py               Compras, pagos a proveedores y anulación
  negocio.py               Preparación según el rubro (y productos de ejemplo)
  documentos.py            Ticket, A4, cotización, cierre de caja y etiquetas en PDF; importe en letras
  codigos.py               EAN-13 (validar, generar, barras) y Code 39
  reportes.py, exportar.py Reportes y exportación a Excel / PDF / CSV
  importar.py              Catálogo desde Excel/CSV y plantilla
  respaldo.py, seguridad.py Respaldos cifrados, copias automáticas y contraseñas
src/interfaz/              Interfaz Flet: app, shell, acceso, bienvenida, panel, vender, ventas, caja, contactos
                           (clientes y proveedores), productos, inventario, compras, reportes, ajustes, estilo,
                           componentes, medios
  guia.py                  Guías de uso: textos de cada paso y el resaltado (las vistas marcan sus partes con
                           estilo.zona)
src/assets/                Ícono (lo dibuja arte/generar_icono.py)
tests/                     Pruebas del motor, de documentos y de la interfaz (pytest)
scripts/datos_demo.py      Carpeta de datos de demostración (ferretería con 5 semanas de movimiento)
scripts/capturas.py        Recorre la app en el navegador (Edge) y guarda capturas
instalador/                Inno Setup (InventaPro.iss) e imágenes del asistente
```

## Desarrollo

```powershell
uv venv .venv --python 3.12
uv pip install --python .venv\Scripts\python.exe -e ".[dev]"
.venv\Scripts\python.exe -m pytest                 # 52 pruebas
.venv\Scripts\flet.exe run src\main.py              # abre la app (datos reales en %LOCALAPPDATA%\InventaPro)
```

La primera vez se abre el asistente: rubro, datos y marca del negocio, impuestos y la cuenta de administrador
(opcionalmente carga productos de ejemplo del rubro).

Para probar sin tocar los datos reales, usa otra carpeta con `INVENTAPRO_DATOS`:

```powershell
.venv\Scripts\python.exe scripts\datos_demo.py C:\temp\demo       # ferretería con ventas, compras y cajas
$env:INVENTAPRO_DATOS = "C:\temp\demo"; .venv\Scripts\flet.exe run src\main.py
# usuarios: admin / Demo2026 (administrador) · caja / Demo2026 (cajero) · almacen / Demo2026 (almacenero)
```

Probar en el navegador: `$env:INVENTAPRO_WEB = "8560"; .venv\Scripts\python.exe src\main.py` y abrir
http://127.0.0.1:8560 (o `scripts\capturas.py` para capturas automáticas).

## Compilar para Windows

```powershell
winget install JRSoftware.InnoSetup                               # una sola vez
powershell -ExecutionPolicy Bypass -File build_windows.ps1         # instalador y portable en dist\
```

El script corre las pruebas, dibuja las imágenes del instalador y empaqueta con `flet pack`. El instalador se
instala sin permisos de administrador, puede abrir InventaPro al iniciar Windows y, al desinstalar, conserva los
datos salvo doble confirmación. Sin firma de código, Windows SmartScreen avisa la primera vez
(«Más información › Ejecutar de todas formas»).

## Equipos

- **Lectora de códigos de barras USB**: funciona como teclado; no necesita controlador ni configuración.
- **Impresora de tickets** (80 o 58 mm): instálala como impresora de Windows; el comprobante se abre en PDF del
  ancho exacto, listo para imprimir. También puedes elegir hoja A4 en Ajustes › Ventas y comprobantes.
- **Etiquetas**: hojas A4 adhesivas de 3 × 8, 4 × 11 o 2 × 7 (imprimir al 100 %).
