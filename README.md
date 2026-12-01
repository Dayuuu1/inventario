# InventaPro — inventario y punto de venta para cualquier negocio

Programa de escritorio para Windows hecho con [Flet](https://flet.dev) 1.0.5 (Python + Flutter), con la misma
estructura que HuellaControl: un motor sin interfaz (`src/nucleo`) y la interfaz de escritorio (`src/interfaz`).
Se adapta a cualquier rubro (bodega, ferretería, botica, ropa, tecnología, librería, restaurante, distribuidora u
otro): el asistente inicial prepara las categorías, las unidades de medida y el control de lotes que necesita cada
uno. Todo se guarda en el equipo (SQLite). Con varias cajas, la **PC principal** comparte sus datos por la red
local y las demás PCs se conectan a ella por su IP: todas venden sobre el mismo stock, con los mismos usuarios.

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
- **ICBPER** (impuesto a las bolsas de plástico): los productos marcados como bolsa lo suman solos al total.

**Módulos según el rubro**
- Cada rubro trae sus herramientas: el asistente activa las del rubro elegido y en **Ajustes › Módulos del negocio**
  se prenden o apagan (un negocio mixto puede usar varios).
- **Restaurante y cafetería**:
  - **Mesas** por ambiente (salón, terraza…) con su estado en colores (libre, ocupada, pidió la cuenta), el consumo,
    el tiempo, las personas, el mozo y el aviso de platos listos; pedidos **para llevar** y **delivery**.
  - **Pedido por mesa**: carta por categorías, notas rápidas para cocina (sin cebolla, término medio…), **comandas**
    impresas por área (cocina y bar), anulación con aviso a cocina, mover y unir mesas.
  - **Pantalla de cocina**: comandas en orden de llegada con el tiempo de espera; cada plato pasa por preparando,
    listo y despachado.
  - **Pre-cuenta** con propina sugerida, **cobro total o por platos** (cuenta dividida) con el mismo cobro del punto de
    venta (boleta o factura electrónica incluida) y la propina registrada en caja.
  - **Recetas**: cada plato descuenta sus insumos del kardex al venderse; su costo es el de esos insumos.
  - Roles **mozo** (mesas y pedidos, sin cobrar) y **cocina** (solo la pantalla de cocina).
- **Tienda de ropa y calzado** (tallas y colores):
  - Un **modelo** agrupa sus tallas y colores; cada combinación es un producto con su stock, precio y **código de
    barras** propio (se crean de una vez desde una matriz talla × color con el stock inicial de cada una).
  - Tallas sugeridas (XS–XXL, pantalones 28–38, calzado 35–44, niños) y colores de un toque; el precio del modelo se puede aplicar
    a todas sus variantes.
  - Al vender, el modelo muestra su stock total y abre la **matriz talla × color** con el stock de cada celda; al
    escanear la etiqueta entra directo la variante.
- **Botica y farmacia**: principio activo, concentración, forma farmacéutica, laboratorio, registro sanitario y si
  **requiere receta** (avisa al venderlo). Buscar por principio activo muestra todas las marcas (genéricos). Se suma
  a los lotes y vencimientos con salida FEFO.
- **Tecnología y celulares** (series, IMEI y garantías): los productos marcados piden **una serie o IMEI por unidad**
  al vender (se puede escanear; no deja repetir ni vender dos veces la misma), la imprimen en el ticket, el A4 y el
  comprobante electrónico, y la sección **Garantías** busca cualquier equipo vendido por su serie, el cliente o el
  comprobante y dice si sigue en garantía.
- **Distribuidora** (listas de precios): listas como «Mayorista −10 %» o con **precios propios por producto**; cada
  cliente tiene su lista en su ficha y, al elegirlo en la venta, los precios cambian solos.
- **Librería**: ISBN, autor, editorial y edición en la ficha del libro; se busca por cualquiera de ellos.

**Facturación electrónica (SUNAT)**
- Boletas, facturas y **notas de crédito electrónicas**, activables y configurables desde Ajustes › Facturación
  electrónica: proveedor (**modo de prueba**, **Nubefact** en la nube o **Nubefact OFFLINE / PSE compatible**), ruta y
  token de la API con **prueba de conexión**, régimen (el Nuevo RUS no emite facturas), series F/B, código de producto
  SUNAT, monto del ICBPER y la **exoneración de la Amazonía** (Ley 27037: afectación 20 y su leyenda).
- Las reglas de SUNAT se validan al vender: RUC válido en facturas, DNI del comprador en boletas de más de S/ 700 y
  fecha de pago en las facturas al crédito (forma de pago y cuotas).
- **Cola de envío**: cada comprobante se envía al cobrar; sin internet queda en cola y se reintenta solo (cada minuto,
  con espera creciente) dentro del plazo legal. Estados: por enviar, esperando a SUNAT, aceptado, observado,
  rechazado (se reemite con un número nuevo) o con error (se corrige y se reintenta). Sección **Comprobantes SUNAT**
  con plazos, respuesta de SUNAT, valor resumen y enlaces al PDF, XML y CDR; alertas en el panel y en la barra de
  estado.
- Anular un comprobante electrónico: **nota de crédito** (anulación, error en el RUC, devolución total) o
  **comunicación de baja** dentro de los 7 días; el stock vuelve y los pagos se anulan.
- **Representación impresa** en ticket y A4 con **código QR**, valor resumen, leyendas, forma de pago y, en las notas
  de crédito, el comprobante que modifican.
- El estudio de opciones, normas y plazos está en `reports/Facturación electrónica SUNAT para InventaPro.md`.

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
- **Ajustes**: negocio y marca (logo, color, tema claro/oscuro), **pantalla de inicio de sesión**, moneda e impuesto
  (IGV incluido o agregado, 0 % para Amazonía/NRUS u otro país), comprobantes y series, facturación electrónica,
  almacenes, categorías y unidades (con su código SUNAT), respaldos.
- **Inicio de sesión** animado: fondo «aurora» con los colores de la marca, una **imagen propia** (con velo y
  acercamiento lento) o un degradado; la marca con su frase y un reloj; la tarjeta entra deslizándose, se sacude si los
  datos son incorrectos y recuerda el último usuario del equipo. Las vistas cambian con un fundido suave.
- **Respaldos**: copia diaria local, copia diaria en USB/disco externo y respaldo cifrado (AES-256-GCM) para migrar.
- **Guías de uso**: la primera vez que cada usuario entra, un recorrido por el programa explica para qué sirve cada
  sección del menú; luego, al abrir cada vista por primera vez, su propia guía resalta sus componentes (buscar,
  cobrar, filtros, tablas…) uno por uno. Se avanza con «Siguiente» o las flechas y Esc la cierra. Desde **Ayuda**,
  en la barra de estado, se repiten cuando se quiera, se ven los atajos de teclado y se activan o desactivan.

**Varias PCs en red (PC principal y terminales)**
- En la PC principal: **Ajustes › Red y terminales › Compartir los datos de esta PC**. Muestra su IP, el puerto
  (47651) y una **clave de conexión** (se puede cambiar cuando se quiera).
- En cada PC nueva: al instalar, en el primer paso, **«Conectar esta PC a la principal»**; se busca sola en la red (o
  se escribe la IP) y se pone la clave. Desde ese momento todo se guarda en la PC principal.
- **Usuarios compartidos**: se crean y administran una sola vez (Ajustes › Usuarios y roles) y sirven en todas las PCs;
  la bitácora registra desde qué PC se hizo cada cosa.
- Cada caja vende sobre el mismo stock: las ventas simultáneas se ordenan una tras otra, sin duplicar correlativos ni
  stock. Si una terminal se apaga a media venta, esa venta se deshace sola.
- La ticketera, el ancho del ticket y el almacén desde el que vende cada caja son **propios de cada PC**.
- La comunicación va cifrada (AES-256-GCM con la clave de conexión). La facturación electrónica y los respaldos los
  hace la PC principal; la barra de estado muestra «PC principal · N terminales conectadas» o «Conectada a …».
- La PC principal debe estar encendida y con InventaPro abierto. La primera vez, Windows pregunta por el firewall:
  hay que permitir **Redes privadas**.

> Sin la facturación electrónica activa, la boleta y la factura son documentos internos sin validez tributaria (el
> texto de su leyenda se configura en Ajustes). Para emitir de verdad: cuenta en el proveedor, autorizarlo como
> PSE/OSE en SUNAT Operaciones en Línea con la Clave SOL y copiar su ruta y token en Ajustes › Facturación electrónica.

## Estructura

```
src/main.py                Punto de entrada (ventana, instancia única)
src/nucleo/                Motor sin interfaz
  config.py                Rutas, rubros, unidades, roles y permisos, ajustes por defecto
  basedatos.py             SQLite: esquema, catálogos, productos, clientes, proveedores, usuarios, bitácora
  inventario.py            Kardex, costo promedio, lotes FEFO, ajustes, traslados, tomas de inventario
  ventas.py                Cálculo de impuestos, venta, anulación, cobros y caja
  sunat.py                 Facturación electrónica: comprobante, proveedores (prueba, Nubefact), cola de envío,
                           notas de crédito, bajas y datos de la representación impresa
  restaurante.py           Ambientes, mesas, pedidos, comandas, cocina, cobro por platos y recetas
  rubros.py                Datos del rubro (farmacia, series, libros), tallas y colores, listas de precios y
                           garantías
  red.py                   PC principal (servidor de datos cifrado + búsqueda en la red) y conexión de terminales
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
  electronicos.py          Comprobantes SUNAT: cola, detalle, anulación electrónica y bloque de la venta
  restaurante.py           Mesas (plano y pedido), cobro de la mesa y pantalla de cocina
  garantias.py             Búsqueda de equipos vendidos por serie o IMEI
  conexion.py              Conectar esta PC a la principal y el apartado Red y terminales
  acceso.py                Inicio de sesión animado y su vista previa en Ajustes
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
.venv\Scripts\python.exe -m pytest                 # 103 pruebas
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
