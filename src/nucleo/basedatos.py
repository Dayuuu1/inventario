"""Base de datos local (SQLite) de InventaPro.

Una sola conexión compartida y protegida con un candado (escriben la interfaz y los trabajos en segundo plano),
en modo WAL y con claves foráneas. Reglas de diseño:

- El stock nunca se escribe directamente: cada cambio es un movimiento del kardex (inventario.py) con su costo,
  el saldo resultante y el documento que lo originó. Así el kardex explica siempre el stock actual.
- Las ventas y compras no se borran ni se editan: se anulan con usuario y motivo, y la anulación devuelve el
  stock con un movimiento propio.
- Las operaciones que tocan varias tablas (una venta, una compra, un traslado) van en una sola transacción:
  o se guarda todo o no se guarda nada.
"""

import json
import os
import sqlite3
import threading
from contextlib import contextmanager
from datetime import timedelta

from . import config
from .seguridad import hash_contrasena, verificar_contrasena
from .utils import ahora, fh_desde, fh_texto

VERSION_ESQUEMA = 5   # 2: SUNAT · 3: restaurante · 4: red · 5: tallas y colores, datos del rubro, series, listas
# Ajustes que cada PC tiene propios (cada caja su impresora y su almacén); se guardan como «clave@EQUIPO».
AJUSTES_DEL_EQUIPO = {"almacen_venta", "ticket_ancho", "ticket_abrir", "login_ultimo_usuario"}

ESQUEMA = """
CREATE TABLE IF NOT EXISTS ajustes (
    clave TEXT PRIMARY KEY,
    valor TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS archivos (
    clave       TEXT PRIMARY KEY,               -- logo
    datos       BLOB NOT NULL,
    tipo        TEXT DEFAULT '',
    actualizado TEXT
);
CREATE TABLE IF NOT EXISTS usuarios (
    id              INTEGER PRIMARY KEY,
    usuario         TEXT NOT NULL UNIQUE COLLATE NOCASE,
    nombre          TEXT NOT NULL,
    rol             TEXT NOT NULL,
    clave           TEXT NOT NULL,
    activo          INTEGER NOT NULL DEFAULT 1,
    intentos        INTEGER NOT NULL DEFAULT 0,
    bloqueado_hasta TEXT,
    ultimo_acceso   TEXT,
    creado          TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS bitacora (
    id      INTEGER PRIMARY KEY,
    fecha   TEXT NOT NULL,
    usuario TEXT,
    accion  TEXT NOT NULL,
    detalle TEXT DEFAULT '',
    terminal TEXT DEFAULT ''                         -- PC desde la que se hizo
);
CREATE TABLE IF NOT EXISTS categorias (
    id     INTEGER PRIMARY KEY,
    nombre TEXT NOT NULL UNIQUE COLLATE NOCASE,
    color  TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS marcas (
    id     INTEGER PRIMARY KEY,
    nombre TEXT NOT NULL UNIQUE COLLATE NOCASE
);
CREATE TABLE IF NOT EXISTS unidades (
    codigo    TEXT PRIMARY KEY COLLATE NOCASE,
    nombre    TEXT NOT NULL,
    decimales INTEGER NOT NULL DEFAULT 0,     -- 1 = se vende en fracciones (kilos, metros, litros)
    sunat     TEXT DEFAULT ''                 -- código UN/ECE para SUNAT ('' = el de config.UNIDADES_SUNAT)
);
CREATE TABLE IF NOT EXISTS almacenes (
    id        INTEGER PRIMARY KEY,
    nombre    TEXT NOT NULL UNIQUE COLLATE NOCASE,
    direccion TEXT DEFAULT '',
    activo    INTEGER NOT NULL DEFAULT 1,
    creado    TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS productos (
    id             INTEGER PRIMARY KEY,
    codigo         TEXT NOT NULL UNIQUE COLLATE NOCASE,   -- código interno (SKU)
    barras         TEXT DEFAULT '',                       -- código de barras (EAN-13, UPC, propio)
    nombre         TEXT NOT NULL,
    descripcion    TEXT DEFAULT '',
    categoria_id   INTEGER REFERENCES categorias(id) ON DELETE SET NULL,
    marca_id       INTEGER REFERENCES marcas(id) ON DELETE SET NULL,
    unidad         TEXT NOT NULL DEFAULT 'UND',
    tipo           TEXT NOT NULL DEFAULT 'producto',      -- producto | servicio (sin stock)
    costo          REAL NOT NULL DEFAULT 0,               -- costo promedio ponderado por unidad
    precio         REAL NOT NULL DEFAULT 0,               -- precio de venta por unidad
    precio_mayor   REAL NOT NULL DEFAULT 0,               -- precio por mayor (desde cantidad_mayor)
    cantidad_mayor REAL NOT NULL DEFAULT 0,
    impuesto       TEXT NOT NULL DEFAULT 'gravado',       -- gravado | exonerado | inafecto
    stock_min      REAL NOT NULL DEFAULT 0,
    stock_max      REAL NOT NULL DEFAULT 0,
    ubicacion      TEXT DEFAULT '',
    lotes          INTEGER NOT NULL DEFAULT 0,            -- controla lotes y fechas de vencimiento
    codigo_sunat   TEXT DEFAULT '',                       -- código de producto SUNAT (catálogo 25, 8 dígitos)
    icbper         INTEGER NOT NULL DEFAULT 0,            -- bolsa de plástico: paga ICBPER por unidad
    area           TEXT DEFAULT '',                       -- restaurante: cocina | bar | '' (no se prepara)
    atributos      TEXT DEFAULT '{}',                     -- datos del rubro (JSON): principio activo, ISBN…
    modelo_id      INTEGER REFERENCES productos(id),      -- variante de un modelo (tallas y colores)
    talla          TEXT DEFAULT '',
    color          TEXT DEFAULT '',
    imagen         BLOB,
    activo         INTEGER NOT NULL DEFAULT 1,
    creado         TEXT NOT NULL,
    actualizado    TEXT
);
CREATE TABLE IF NOT EXISTS presentaciones (  -- otras formas de vender el mismo producto (caja x 12, rollo x 100 m)
    id          INTEGER PRIMARY KEY,
    producto_id INTEGER NOT NULL REFERENCES productos(id) ON DELETE CASCADE,
    nombre      TEXT NOT NULL,
    factor      REAL NOT NULL CHECK (factor > 0),         -- unidades base que contiene
    precio      REAL NOT NULL DEFAULT 0,
    barras      TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS stock (
    producto_id INTEGER NOT NULL REFERENCES productos(id) ON DELETE CASCADE,
    almacen_id  INTEGER NOT NULL REFERENCES almacenes(id),
    cantidad    REAL NOT NULL DEFAULT 0,
    PRIMARY KEY (producto_id, almacen_id)
);
CREATE TABLE IF NOT EXISTS lotes (
    id          INTEGER PRIMARY KEY,
    producto_id INTEGER NOT NULL REFERENCES productos(id) ON DELETE CASCADE,
    almacen_id  INTEGER NOT NULL REFERENCES almacenes(id),
    lote        TEXT NOT NULL,
    vence       TEXT,                                     -- AAAA-MM-DD
    cantidad    REAL NOT NULL DEFAULT 0,
    creado      TEXT NOT NULL,
    UNIQUE (producto_id, almacen_id, lote)
);
CREATE TABLE IF NOT EXISTS movimientos (     -- kardex
    id             INTEGER PRIMARY KEY,
    fecha          TEXT NOT NULL,
    producto_id    INTEGER NOT NULL REFERENCES productos(id) ON DELETE CASCADE,
    almacen_id     INTEGER NOT NULL REFERENCES almacenes(id),
    tipo           TEXT NOT NULL,                         -- ver config.MOVIMIENTOS
    cantidad       REAL NOT NULL,                         -- + entrada, - salida (unidades base)
    costo          REAL NOT NULL DEFAULT 0,               -- costo unitario del movimiento
    saldo          REAL NOT NULL DEFAULT 0,               -- stock del almacén después del movimiento
    saldo_total    REAL NOT NULL DEFAULT 0,               -- stock de todos los almacenes después
    costo_promedio REAL NOT NULL DEFAULT 0,               -- costo promedio después
    documento      TEXT DEFAULT '',
    origen         TEXT DEFAULT '',                       -- venta | compra | ajuste | traslado | conteo | producto
    origen_id      INTEGER,
    lote           TEXT DEFAULT '',
    usuario        TEXT,
    detalle        TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS clientes (
    id             INTEGER PRIMARY KEY,
    tipo_doc       TEXT NOT NULL DEFAULT 'DNI',
    num_doc        TEXT DEFAULT '',
    nombre         TEXT NOT NULL,
    direccion      TEXT DEFAULT '',
    telefono       TEXT DEFAULT '',
    correo         TEXT DEFAULT '',
    limite_credito REAL NOT NULL DEFAULT 0,               -- 0 = sin límite
    lista_id       INTEGER,                               -- lista de precios (distribuidora)
    notas          TEXT DEFAULT '',
    activo         INTEGER NOT NULL DEFAULT 1,
    creado         TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS proveedores (
    id        INTEGER PRIMARY KEY,
    ruc       TEXT DEFAULT '',
    nombre    TEXT NOT NULL,
    contacto  TEXT DEFAULT '',
    telefono  TEXT DEFAULT '',
    correo    TEXT DEFAULT '',
    direccion TEXT DEFAULT '',
    notas     TEXT DEFAULT '',
    activo    INTEGER NOT NULL DEFAULT 1,
    creado    TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS cajas (
    id            INTEGER PRIMARY KEY,
    usuario       TEXT NOT NULL,                          -- quién la abrió
    abierta       TEXT NOT NULL,
    monto_inicial REAL NOT NULL DEFAULT 0,
    cerrada       TEXT,
    cerrada_por   TEXT,
    esperado      REAL,
    contado       REAL,
    diferencia    REAL,
    detalle       TEXT DEFAULT '',                        -- conteo por denominación (JSON)
    notas         TEXT DEFAULT '',
    estado        TEXT NOT NULL DEFAULT 'abierta'         -- abierta | cerrada
);
CREATE TABLE IF NOT EXISTS caja_movimientos (
    id       INTEGER PRIMARY KEY,
    caja_id  INTEGER NOT NULL REFERENCES cajas(id),
    fecha    TEXT NOT NULL,
    tipo     TEXT NOT NULL,                               -- ingreso | egreso
    concepto TEXT NOT NULL,
    monto    REAL NOT NULL,
    detalle  TEXT DEFAULT '',
    usuario  TEXT
);
CREATE TABLE IF NOT EXISTS correlativos (
    serie  TEXT PRIMARY KEY,
    ultimo INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS ventas (
    id         INTEGER PRIMARY KEY,
    tipo       TEXT NOT NULL,                             -- nota | boleta | factura
    serie      TEXT NOT NULL,
    numero     INTEGER NOT NULL,
    fecha      TEXT NOT NULL,
    cliente_id INTEGER NOT NULL REFERENCES clientes(id),
    almacen_id INTEGER NOT NULL REFERENCES almacenes(id),
    caja_id    INTEGER REFERENCES cajas(id),
    usuario    TEXT,
    subtotal   REAL NOT NULL DEFAULT 0,                   -- suma de los ítems (con sus descuentos)
    descuento  REAL NOT NULL DEFAULT 0,                   -- descuento global
    gravado    REAL NOT NULL DEFAULT 0,                   -- base imponible
    exonerado  REAL NOT NULL DEFAULT 0,
    impuesto   REAL NOT NULL DEFAULT 0,
    total      REAL NOT NULL DEFAULT 0,
    costo      REAL NOT NULL DEFAULT 0,                   -- costo de lo vendido
    pagado     REAL NOT NULL DEFAULT 0,
    saldo      REAL NOT NULL DEFAULT 0,                   -- pendiente de cobro (venta al crédito)
    vuelto     REAL NOT NULL DEFAULT 0,
    icbper     REAL NOT NULL DEFAULT 0,                   -- impuesto a las bolsas de plástico (incluido en el total)
    vence      TEXT,                                      -- fecha de pago del saldo (factura al crédito)
    estado     TEXT NOT NULL DEFAULT 'emitida',           -- emitida | anulada
    anulada    TEXT,
    anulada_por TEXT,
    motivo_anulacion TEXT,
    notas      TEXT DEFAULT '',
    UNIQUE (serie, numero)
);
CREATE TABLE IF NOT EXISTS venta_items (
    id          INTEGER PRIMARY KEY,
    venta_id    INTEGER NOT NULL REFERENCES ventas(id) ON DELETE CASCADE,
    producto_id INTEGER NOT NULL REFERENCES productos(id),
    descripcion TEXT NOT NULL,
    unidad      TEXT NOT NULL DEFAULT 'UND',              -- unidad o presentación vendida
    factor      REAL NOT NULL DEFAULT 1,
    cantidad    REAL NOT NULL,
    precio      REAL NOT NULL,
    descuento   REAL NOT NULL DEFAULT 0,
    total       REAL NOT NULL,
    costo       REAL NOT NULL DEFAULT 0,                  -- costo por unidad base al momento de vender
    impuesto    TEXT NOT NULL DEFAULT 'gravado',
    lotes       TEXT DEFAULT '',                          -- lotes descontados (JSON)
    icbper      REAL NOT NULL DEFAULT 0,                  -- ICBPER de la línea (bolsas)
    series      TEXT DEFAULT ''                           -- números de serie o IMEI vendidos (separados por coma)
);
CREATE TABLE IF NOT EXISTS pagos (
    id         INTEGER PRIMARY KEY,
    venta_id   INTEGER NOT NULL REFERENCES ventas(id),
    cliente_id INTEGER,
    fecha      TEXT NOT NULL,
    metodo     TEXT NOT NULL,
    monto      REAL NOT NULL,
    recibido   REAL NOT NULL DEFAULT 0,                   -- efectivo entregado por el cliente
    referencia TEXT DEFAULT '',
    tipo       TEXT NOT NULL DEFAULT 'venta',             -- venta | abono
    caja_id    INTEGER REFERENCES cajas(id),
    usuario    TEXT,
    anulado    INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS compras (
    id           INTEGER PRIMARY KEY,
    proveedor_id INTEGER REFERENCES proveedores(id),
    tipo_doc     TEXT NOT NULL DEFAULT 'factura',
    num_doc      TEXT DEFAULT '',
    fecha        TEXT NOT NULL,                           -- fecha del documento (AAAA-MM-DD)
    almacen_id   INTEGER NOT NULL REFERENCES almacenes(id),
    usuario      TEXT,
    gravado      REAL NOT NULL DEFAULT 0,
    exonerado    REAL NOT NULL DEFAULT 0,
    impuesto     REAL NOT NULL DEFAULT 0,
    total        REAL NOT NULL DEFAULT 0,
    pagado       REAL NOT NULL DEFAULT 0,
    saldo        REAL NOT NULL DEFAULT 0,
    estado       TEXT NOT NULL DEFAULT 'registrada',      -- registrada | anulada
    anulada      TEXT,
    anulada_por  TEXT,
    motivo_anulacion TEXT,
    notas        TEXT DEFAULT '',
    creado       TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS compra_items (
    id          INTEGER PRIMARY KEY,
    compra_id   INTEGER NOT NULL REFERENCES compras(id) ON DELETE CASCADE,
    producto_id INTEGER NOT NULL REFERENCES productos(id),
    unidad      TEXT NOT NULL DEFAULT 'UND',
    factor      REAL NOT NULL DEFAULT 1,
    cantidad    REAL NOT NULL,
    costo       REAL NOT NULL,                            -- costo unitario como figura en el documento
    total       REAL NOT NULL,
    costo_base  REAL NOT NULL DEFAULT 0,                  -- costo por unidad base que entró al kardex
    lote        TEXT DEFAULT '',
    vence       TEXT
);
CREATE TABLE IF NOT EXISTS compra_pagos (
    id         INTEGER PRIMARY KEY,
    compra_id  INTEGER NOT NULL REFERENCES compras(id),
    fecha      TEXT NOT NULL,
    metodo     TEXT NOT NULL,
    monto      REAL NOT NULL,
    referencia TEXT DEFAULT '',
    caja_id    INTEGER REFERENCES cajas(id),
    usuario    TEXT,
    anulado    INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS traslados (
    id         INTEGER PRIMARY KEY,
    fecha      TEXT NOT NULL,
    origen_id  INTEGER NOT NULL REFERENCES almacenes(id),
    destino_id INTEGER NOT NULL REFERENCES almacenes(id),
    usuario    TEXT,
    notas      TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS conteos (           -- toma de inventario físico
    id         INTEGER PRIMARY KEY,
    fecha      TEXT NOT NULL,
    almacen_id INTEGER NOT NULL REFERENCES almacenes(id),
    usuario    TEXT,
    estado     TEXT NOT NULL DEFAULT 'abierto',          -- abierto | aplicado | descartado
    notas      TEXT DEFAULT '',
    aplicado   TEXT
);
CREATE TABLE IF NOT EXISTS conteo_items (
    conteo_id   INTEGER NOT NULL REFERENCES conteos(id) ON DELETE CASCADE,
    producto_id INTEGER NOT NULL REFERENCES productos(id) ON DELETE CASCADE,
    sistema     REAL NOT NULL DEFAULT 0,                  -- stock al empezar el conteo
    contado     REAL,                                     -- NULL = aún no contado
    PRIMARY KEY (conteo_id, producto_id)
);
CREATE TABLE IF NOT EXISTS notas_credito (    -- notas de crédito electrónicas (anulan o devuelven una venta)
    id          INTEGER PRIMARY KEY,
    venta_id    INTEGER NOT NULL REFERENCES ventas(id),
    serie       TEXT NOT NULL,
    numero      INTEGER NOT NULL,
    fecha       TEXT NOT NULL,
    motivo      TEXT NOT NULL,                            -- catálogo 09 de SUNAT (01, 02, 06)
    descripcion TEXT NOT NULL,
    total       REAL NOT NULL DEFAULT 0,
    usuario     TEXT,
    UNIQUE (serie, numero)
);
CREATE TABLE IF NOT EXISTS cpe (               -- comprobantes electrónicos: estado del envío a SUNAT
    id              INTEGER PRIMARY KEY,
    origen          TEXT NOT NULL,                        -- venta | nota
    origen_id       INTEGER NOT NULL,
    tipo            TEXT NOT NULL,                        -- boleta | factura | nota_credito
    serie           TEXT NOT NULL,
    numero          INTEGER NOT NULL,
    fecha           TEXT NOT NULL,                        -- fecha y hora de emisión
    estado          TEXT NOT NULL DEFAULT 'pendiente',    -- pendiente | enviado | aceptado | observado | rechazado
                                                          -- | error | anulado
    proveedor       TEXT DEFAULT '',
    intentos        INTEGER NOT NULL DEFAULT 0,
    proximo_intento TEXT,
    ultimo_intento  TEXT,
    codigo          TEXT DEFAULT '',                      -- código de respuesta de SUNAT o del proveedor
    mensaje         TEXT DEFAULT '',
    hash            TEXT DEFAULT '',                      -- valor resumen (DigestValue)
    qr              TEXT DEFAULT '',                      -- texto del código QR
    enlace          TEXT DEFAULT '',                      -- consulta del comprobante en el proveedor
    enlace_pdf      TEXT DEFAULT '',
    enlace_xml      TEXT DEFAULT '',
    enlace_cdr      TEXT DEFAULT '',
    baja_estado     TEXT DEFAULT '',                      -- '' | pendiente | enviada | aceptada | rechazada
    baja_motivo     TEXT DEFAULT '',
    baja_fecha      TEXT,
    baja_ticket     TEXT DEFAULT '',
    historial       TEXT DEFAULT '',                      -- números rechazados antes de reemitir (JSON)
    respuesta       TEXT DEFAULT '',                      -- última respuesta completa (JSON), para auditoría
    actualizado     TEXT,
    UNIQUE (origen, origen_id)
);
CREATE INDEX IF NOT EXISTS idx_cpe_estado ON cpe (estado, proximo_intento);
CREATE TABLE IF NOT EXISTS listas_precio (      -- distribuidora: mayorista, bodeguero, especial…
    id     INTEGER PRIMARY KEY,
    nombre TEXT NOT NULL UNIQUE COLLATE NOCASE,
    ajuste REAL NOT NULL DEFAULT 0,                       -- % sobre el precio normal (-10 = 10 % menos)
    activo INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS lista_precios (      -- precio propio de un producto en una lista
    lista_id    INTEGER NOT NULL REFERENCES listas_precio(id) ON DELETE CASCADE,
    producto_id INTEGER NOT NULL REFERENCES productos(id) ON DELETE CASCADE,
    precio      REAL NOT NULL,
    PRIMARY KEY (lista_id, producto_id)
);
CREATE INDEX IF NOT EXISTS idx_productos_modelo ON productos (modelo_id);
CREATE TABLE IF NOT EXISTS venta_insumos (    -- insumos que consumieron las recetas de una venta (para revertirlos)
    id        INTEGER PRIMARY KEY,
    venta_id  INTEGER NOT NULL REFERENCES ventas(id) ON DELETE CASCADE,
    insumo_id INTEGER NOT NULL REFERENCES productos(id),
    cantidad  REAL NOT NULL,                              -- unidades base consumidas
    costo     REAL NOT NULL DEFAULT 0,                    -- costo unitario al consumirlo
    lotes     TEXT DEFAULT '',
    plato     TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS recetas (          -- restaurante: insumos que lleva cada plato o bebida
    producto_id INTEGER NOT NULL REFERENCES productos(id) ON DELETE CASCADE,
    insumo_id   INTEGER NOT NULL REFERENCES productos(id) ON DELETE CASCADE,
    cantidad    REAL NOT NULL CHECK (cantidad > 0),       -- en la unidad del insumo, por cada plato
    PRIMARY KEY (producto_id, insumo_id)
);
CREATE TABLE IF NOT EXISTS ambientes (        -- restaurante: salón, terraza, segundo piso…
    id     INTEGER PRIMARY KEY,
    nombre TEXT NOT NULL UNIQUE COLLATE NOCASE,
    orden  INTEGER NOT NULL DEFAULT 0,
    activo INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS mesas (
    id          INTEGER PRIMARY KEY,
    ambiente_id INTEGER NOT NULL REFERENCES ambientes(id),
    nombre      TEXT NOT NULL,
    capacidad   INTEGER NOT NULL DEFAULT 4,
    orden       INTEGER NOT NULL DEFAULT 0,
    activo      INTEGER NOT NULL DEFAULT 1,
    UNIQUE (ambiente_id, nombre)
);
CREATE TABLE IF NOT EXISTS pedidos (          -- la cuenta de una mesa, un pedido para llevar o un delivery
    id         INTEGER PRIMARY KEY,
    numero     INTEGER NOT NULL,
    tipo       TEXT NOT NULL DEFAULT 'mesa',              -- mesa | llevar | delivery
    mesa_id    INTEGER REFERENCES mesas(id),
    apertura   TEXT NOT NULL,
    personas   INTEGER NOT NULL DEFAULT 0,
    mozo       TEXT DEFAULT '',
    nombre     TEXT DEFAULT '',                           -- cliente (para llevar / delivery)
    telefono   TEXT DEFAULT '',
    direccion  TEXT DEFAULT '',
    estado     TEXT NOT NULL DEFAULT 'abierto',           -- abierto | cuenta | cerrado | anulado | unido
    precuenta  TEXT,                                      -- cuándo se imprimió la pre-cuenta
    cierre     TEXT,
    notas      TEXT DEFAULT '',
    usuario    TEXT
);
CREATE TABLE IF NOT EXISTS pedido_items (
    id          INTEGER PRIMARY KEY,
    pedido_id   INTEGER NOT NULL REFERENCES pedidos(id) ON DELETE CASCADE,
    producto_id INTEGER NOT NULL REFERENCES productos(id),
    descripcion TEXT NOT NULL,
    cantidad    REAL NOT NULL,
    precio      REAL NOT NULL,
    notas       TEXT DEFAULT '',
    area        TEXT DEFAULT '',                          -- cocina | bar | '' (se sirve directo)
    estado      TEXT NOT NULL DEFAULT 'nuevo',            -- nuevo | enviado | preparando | listo | servido | anulado
    comanda     INTEGER,
    creado      TEXT NOT NULL,
    enviado     TEXT,
    listo       TEXT,
    venta_id    INTEGER REFERENCES ventas(id),            -- cobrado en esa venta (cuenta dividida)
    usuario     TEXT,
    motivo      TEXT DEFAULT ''                           -- de la anulación
);
CREATE INDEX IF NOT EXISTS idx_pedidos_estado ON pedidos (estado, mesa_id);
CREATE INDEX IF NOT EXISTS idx_pedido_items ON pedido_items (pedido_id);
CREATE INDEX IF NOT EXISTS idx_pedido_items_estado ON pedido_items (estado, area);
CREATE INDEX IF NOT EXISTS idx_productos_barras ON productos (barras);
CREATE INDEX IF NOT EXISTS idx_presentaciones_barras ON presentaciones (barras);
CREATE INDEX IF NOT EXISTS idx_movimientos_producto ON movimientos (producto_id, id);
CREATE INDEX IF NOT EXISTS idx_movimientos_fecha ON movimientos (fecha);
CREATE INDEX IF NOT EXISTS idx_ventas_fecha ON ventas (fecha);
CREATE INDEX IF NOT EXISTS idx_ventas_cliente ON ventas (cliente_id, saldo);
CREATE INDEX IF NOT EXISTS idx_venta_items ON venta_items (venta_id);
CREATE INDEX IF NOT EXISTS idx_venta_items_producto ON venta_items (producto_id);
CREATE INDEX IF NOT EXISTS idx_pagos_venta ON pagos (venta_id);
CREATE INDEX IF NOT EXISTS idx_pagos_caja ON pagos (caja_id);
CREATE INDEX IF NOT EXISTS idx_compras_fecha ON compras (fecha);
CREATE INDEX IF NOT EXISTS idx_lotes_vence ON lotes (vence);
CREATE INDEX IF NOT EXISTS idx_bitacora_fecha ON bitacora (fecha);

INSERT OR IGNORE INTO almacenes (id, nombre, creado) VALUES (1, 'Almacén principal', datetime('now', 'localtime'));
INSERT OR IGNORE INTO clientes (id, tipo_doc, num_doc, nombre, creado)
    VALUES (1, '-', '', 'Clientes varios', datetime('now', 'localtime'));
"""

CAMPOS_PRODUCTO = ("codigo", "barras", "nombre", "descripcion", "categoria_id", "marca_id", "unidad", "tipo",
                   "precio", "precio_mayor", "cantidad_mayor", "impuesto", "stock_min", "stock_max", "ubicacion",
                   "lotes", "activo", "codigo_sunat", "icbper", "area", "atributos", "modelo_id", "talla", "color")
# Columnas agregadas después de la primera versión: (tabla, columna, definición). Las bases existentes las reciben
# al abrirse; las nuevas ya las crean con el ESQUEMA.
COLUMNAS_NUEVAS = [
    ("productos", "codigo_sunat", "TEXT DEFAULT ''"),
    ("productos", "icbper", "INTEGER NOT NULL DEFAULT 0"),
    ("unidades", "sunat", "TEXT DEFAULT ''"),
    ("ventas", "icbper", "REAL NOT NULL DEFAULT 0"),
    ("ventas", "vence", "TEXT"),
    ("venta_items", "icbper", "REAL NOT NULL DEFAULT 0"),
    ("productos", "area", "TEXT DEFAULT ''"),
    ("bitacora", "terminal", "TEXT DEFAULT ''"),
    ("productos", "atributos", "TEXT DEFAULT '{}'"),
    ("productos", "modelo_id", "INTEGER"),
    ("productos", "talla", "TEXT DEFAULT ''"),
    ("productos", "color", "TEXT DEFAULT ''"),
    ("venta_items", "series", "TEXT DEFAULT ''"),
    ("clientes", "lista_id", "INTEGER"),
]
CAMPOS_CLIENTE = ("tipo_doc", "num_doc", "nombre", "direccion", "telefono", "correo", "limite_credito", "notas",
                  "activo", "lista_id")
CAMPOS_PROVEEDOR = ("ruc", "nombre", "contacto", "telefono", "correo", "direccion", "notas", "activo")


class DatoDuplicado(ValueError):
    pass


class NoPermitido(ValueError):
    """La operación no se puede hacer (p. ej. borrar un producto que ya tiene movimientos)."""


class BaseDatos:
    def __init__(self, ruta=None, conexion=None):
        """Base local (archivo SQLite) o, con `conexion` (red.ConexionRemota), la de la PC principal."""
        self.remota = conexion is not None
        if self.remota:
            self.ruta = None
            self._candado = threading.RLock()
            self._con = conexion
            esquema = int(conexion.info.get("esquema") or 0)
            if esquema != VERSION_ESQUEMA:
                conexion.close()
                version = conexion.info.get("version", "?")
                raise ConnectionError(
                    f"La PC principal tiene InventaPro {version}: " + ("actualiza esta PC a esa versión"
                                                                       if esquema > VERSION_ESQUEMA else
                                                                       "actualiza primero la PC principal"))
            return
        self.ruta = ruta or config.BASE_DATOS
        os.makedirs(os.path.dirname(self.ruta) or ".", exist_ok=True)
        self._candado = threading.RLock()
        self._con = sqlite3.connect(self.ruta, check_same_thread=False, timeout=15)
        self._con.row_factory = sqlite3.Row
        self._con.execute("PRAGMA journal_mode=WAL")
        self._con.execute("PRAGMA foreign_keys=ON")
        self._con.execute("PRAGMA synchronous=FULL")  # una venta confirmada no se pierde con un corte de luz
        self._migrar()
        self._con.executescript(ESQUEMA)
        self._con.execute(f"PRAGMA user_version = {VERSION_ESQUEMA}")
        self._con.commit()

    def _migrar(self):
        """Agrega a una base de una versión anterior las columnas nuevas (antes del ESQUEMA, que las usa)."""
        tablas = {f[0] for f in self._con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        for tabla, columna, definicion in COLUMNAS_NUEVAS:
            if tabla in tablas:
                existentes = {f[1] for f in self._con.execute(f"PRAGMA table_info({tabla})")}
                if columna not in existentes:
                    self._con.execute(f"ALTER TABLE {tabla} ADD COLUMN {columna} {definicion}")

    def cerrar(self):
        with self._candado:
            try:
                self._con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            except sqlite3.Error:
                pass
            self._con.close()

    # ── Básico ──

    @contextmanager
    def transaccion(self):
        """Varias escrituras atómicas: dentro solo se usa la conexión que entrega (nunca otro método que escriba).

        Empieza con BEGIN IMMEDIATE: con varias PCs en red, quien escribe toma el turno desde el inicio y las demás
        esperan (así una lectura seguida de una escritura nunca choca con la de otra caja)."""
        with self._candado:
            try:
                if not self._con.in_transaction:
                    self._con.execute("BEGIN IMMEDIATE")
                yield self._con
                self._con.commit()
            except BaseException:
                self._con.rollback()
                raise

    def _ejecutar(self, sql, parametros=()):
        with self._candado, self._con:
            return self._con.execute(sql, parametros)

    def _consultar(self, sql, parametros=()):
        with self._candado:
            return [dict(f) for f in self._con.execute(sql, parametros).fetchall()]

    def _uno(self, sql, parametros=()):
        filas = self._consultar(sql, parametros)
        return filas[0] if filas else None

    def _valor(self, sql, parametros=()):
        with self._candado:
            fila = self._con.execute(sql, parametros).fetchone()
        return fila[0] if fila else None

    # ── Ajustes y archivos ──

    def ajustes(self) -> dict:
        datos = dict(config.AJUSTES_DEFECTO)
        propios = {}
        for fila in self._consultar("SELECT clave, valor FROM ajustes"):
            try:
                valor = json.loads(fila["valor"])
            except ValueError:
                continue
            clave, _, equipo = fila["clave"].partition("@")
            if not equipo:
                datos[clave] = valor
            elif equipo == config.TERMINAL:
                propios[clave] = valor
        datos.update(propios)        # lo de este equipo manda sobre lo general
        return datos

    def ajuste(self, clave):
        fila = None
        if clave in AJUSTES_DEL_EQUIPO:
            fila = self._uno("SELECT valor FROM ajustes WHERE clave = ?", (f"{clave}@{config.TERMINAL}",))
        fila = fila or self._uno("SELECT valor FROM ajustes WHERE clave = ?", (clave,))
        if fila:
            try:
                return json.loads(fila["valor"])
            except ValueError:
                pass
        return config.AJUSTES_DEFECTO.get(clave)

    def guias(self, usuario) -> dict:
        """Guías de uso que ya vio el usuario y si quiere que se muestren solas (por defecto, sí)."""
        datos = self.ajuste(f"guias:{usuario.lower()}") or {}
        return {"vistas": sorted(set(datos.get("vistas") or [])), "automaticas": bool(datos.get("automaticas", True))}

    def guardar_guias(self, usuario, vistas=None, automaticas=None):
        datos = self.guias(usuario)
        if vistas is not None:
            datos["vistas"] = sorted(set(vistas))
        if automaticas is not None:
            datos["automaticas"] = bool(automaticas)
        self.guardar_ajustes(**{f"guias:{usuario.lower()}": datos})

    def guardar_ajustes(self, **cambios):
        with self._candado, self._con:
            for clave, valor in cambios.items():
                if clave in AJUSTES_DEL_EQUIPO:
                    clave = f"{clave}@{config.TERMINAL}"
                self._con.execute("INSERT INTO ajustes (clave, valor) VALUES (?, ?) ON CONFLICT (clave) DO UPDATE "
                                  "SET valor = excluded.valor", (clave, json.dumps(valor, ensure_ascii=False)))

    def archivo(self, clave):
        fila = self._uno("SELECT datos FROM archivos WHERE clave = ?", (clave,))
        return bytes(fila["datos"]) if fila else None

    def guardar_archivo(self, clave, datos, tipo=""):
        if datos is None:
            self._ejecutar("DELETE FROM archivos WHERE clave = ?", (clave,))
        else:
            self._ejecutar("INSERT INTO archivos (clave, datos, tipo, actualizado) VALUES (?, ?, ?, ?) "
                           "ON CONFLICT (clave) DO UPDATE SET datos = excluded.datos, tipo = excluded.tipo, "
                           "actualizado = excluded.actualizado", (clave, datos, tipo, fh_texto(ahora())))

    # ── Catálogos: categorías, marcas y unidades ──

    def categorias(self):
        return self._consultar("SELECT c.*, (SELECT COUNT(*) FROM productos p WHERE p.categoria_id = c.id AND "
                               "p.activo = 1) AS productos FROM categorias c ORDER BY c.nombre COLLATE NOCASE")

    def guardar_categoria(self, nombre, color="", categoria_id=None):
        nombre = " ".join((nombre or "").split())
        if len(nombre) < 2:
            raise ValueError("Escribe el nombre de la categoría")
        try:
            if categoria_id:
                self._ejecutar("UPDATE categorias SET nombre = ?, color = ? WHERE id = ?", (nombre, color, categoria_id))
                return categoria_id
            if not color:
                n = self._valor("SELECT COUNT(*) FROM categorias") or 0
                color = config.COLORES_CATEGORIA[n % len(config.COLORES_CATEGORIA)]
            return self._ejecutar("INSERT INTO categorias (nombre, color) VALUES (?, ?)", (nombre, color)).lastrowid
        except sqlite3.IntegrityError as e:
            raise DatoDuplicado("Ya existe una categoría con ese nombre") from e

    def categoria_id(self, nombre):
        """Id de la categoría (la crea si no existe). None si el nombre está vacío."""
        nombre = " ".join((nombre or "").split())
        if not nombre:
            return None
        fila = self._valor("SELECT id FROM categorias WHERE nombre = ?", (nombre,))
        return fila or self.guardar_categoria(nombre)

    def borrar_categoria(self, categoria_id):
        self._ejecutar("DELETE FROM categorias WHERE id = ?", (categoria_id,))

    def marcas(self):
        return self._consultar("SELECT m.*, (SELECT COUNT(*) FROM productos p WHERE p.marca_id = m.id) AS productos "
                               "FROM marcas m ORDER BY m.nombre COLLATE NOCASE")

    def marca_id(self, nombre):
        nombre = " ".join((nombre or "").split())
        if not nombre:
            return None
        with self._candado, self._con:
            fila = self._con.execute("SELECT id FROM marcas WHERE nombre = ?", (nombre,)).fetchone()
            if fila:
                return fila[0]
            return self._con.execute("INSERT INTO marcas (nombre) VALUES (?)", (nombre,)).lastrowid

    def renombrar_marca(self, marca_id, nombre):
        try:
            self._ejecutar("UPDATE marcas SET nombre = ? WHERE id = ?", (" ".join(nombre.split()), marca_id))
        except sqlite3.IntegrityError as e:
            raise DatoDuplicado("Ya existe una marca con ese nombre") from e

    def borrar_marca(self, marca_id):
        self._ejecutar("DELETE FROM marcas WHERE id = ?", (marca_id,))

    def unidades(self):
        return self._consultar("SELECT u.*, (SELECT COUNT(*) FROM productos p WHERE p.unidad = u.codigo) AS productos "
                               "FROM unidades u ORDER BY u.codigo = 'UND' DESC, u.nombre COLLATE NOCASE")

    def unidad(self, codigo):
        return self._uno("SELECT * FROM unidades WHERE codigo = ?", (codigo,))

    def guardar_unidad(self, codigo, nombre, decimales, sunat=""):
        """`sunat`: código UN/ECE para los comprobantes electrónicos ('' = el de config.UNIDADES_SUNAT)."""
        codigo = (codigo or "").strip().upper()
        if not codigo or not (nombre or "").strip():
            raise ValueError("Escribe el código y el nombre de la unidad")
        self._ejecutar("INSERT INTO unidades (codigo, nombre, decimales, sunat) VALUES (?, ?, ?, ?) ON CONFLICT "
                       "(codigo) DO UPDATE SET nombre = excluded.nombre, decimales = excluded.decimales, "
                       "sunat = excluded.sunat",
                       (codigo[:6], nombre.strip(), 1 if decimales else 0, (sunat or "").strip().upper()[:3]))
        return codigo[:6]

    def borrar_unidad(self, codigo):
        if self._valor("SELECT 1 FROM productos WHERE unidad = ? LIMIT 1", (codigo,)):
            raise NoPermitido("Hay productos que usan esta unidad")
        self._ejecutar("DELETE FROM unidades WHERE codigo = ?", (codigo,))

    def unidades_con_decimales(self):
        return {f["codigo"].upper() for f in self._consultar("SELECT codigo FROM unidades WHERE decimales = 1")}

    # ── Almacenes ──

    def almacenes(self, activos=None):
        sql = ("SELECT a.*, (SELECT COUNT(*) FROM stock s WHERE s.almacen_id = a.id AND s.cantidad > 0) AS productos, "
               "(SELECT COALESCE(SUM(s.cantidad * p.costo), 0) FROM stock s JOIN productos p ON p.id = s.producto_id "
               "WHERE s.almacen_id = a.id AND s.cantidad > 0) AS valor FROM almacenes a ")
        if activos is not None:
            sql += f"WHERE a.activo = {1 if activos else 0} "
        return self._consultar(sql + "ORDER BY a.id")

    def almacen(self, almacen_id):
        return self._uno("SELECT * FROM almacenes WHERE id = ?", (almacen_id,))

    def guardar_almacen(self, nombre, direccion="", almacen_id=None, activo=True):
        nombre = " ".join((nombre or "").split())
        if len(nombre) < 2:
            raise ValueError("Escribe el nombre del almacén")
        if almacen_id == 1 and not activo:
            raise NoPermitido("El almacén principal no se puede desactivar")
        try:
            if almacen_id:
                self._ejecutar("UPDATE almacenes SET nombre = ?, direccion = ?, activo = ? WHERE id = ?",
                               (nombre, direccion or "", 1 if activo else 0, almacen_id))
                return almacen_id
            return self._ejecutar("INSERT INTO almacenes (nombre, direccion, creado) VALUES (?, ?, ?)",
                                  (nombre, direccion or "", fh_texto(ahora()))).lastrowid
        except sqlite3.IntegrityError as e:
            raise DatoDuplicado("Ya existe un almacén con ese nombre") from e

    def almacen_de_venta(self):
        """El almacén desde el que vende este equipo (el principal si el elegido ya no existe o está inactivo)."""
        elegido = int(self.ajuste("almacen_venta") or 0)
        if elegido and self._valor("SELECT 1 FROM almacenes WHERE id = ? AND activo = 1", (elegido,)):
            return elegido
        return 1

    # ── Productos ──

    _SELECT_PRODUCTO = (
        "SELECT p.id, p.codigo, p.barras, p.nombre, p.descripcion, p.categoria_id, p.marca_id, p.unidad, p.tipo, "
        "p.costo, p.precio, p.precio_mayor, p.cantidad_mayor, p.impuesto, p.stock_min, p.stock_max, p.ubicacion, "
        "p.lotes, p.activo, p.creado, p.actualizado, p.imagen IS NOT NULL AS tiene_imagen, p.codigo_sunat, p.icbper, "
        "p.area, (SELECT COUNT(*) FROM recetas r WHERE r.producto_id = p.id) AS insumos, "
        "p.atributos, p.modelo_id, p.talla, p.color, "
        "c.nombre AS categoria, c.color AS color, m.nombre AS marca, "
        "COALESCE((SELECT SUM(s.cantidad) FROM stock s WHERE s.producto_id = p.id {almacen}), 0) AS stock "
        "FROM productos p LEFT JOIN categorias c ON c.id = p.categoria_id LEFT JOIN marcas m ON m.id = p.marca_id ")

    def _select_producto(self, almacen_id=None):
        return self._SELECT_PRODUCTO.format(almacen=f"AND s.almacen_id = {int(almacen_id)}" if almacen_id else "")

    def productos(self, activos=None, categoria_id=None, almacen_id=None, tipo=None):
        sql, parametros = self._select_producto(almacen_id) + "WHERE 1 = 1 ", []
        if activos is not None:
            sql += "AND p.activo = ? "
            parametros.append(1 if activos else 0)
        if categoria_id:
            sql += "AND p.categoria_id = ? "
            parametros.append(categoria_id)
        if tipo:
            sql += "AND p.tipo = ? "
            parametros.append(tipo)
        return self._consultar(sql + "ORDER BY p.nombre COLLATE NOCASE", parametros)

    def producto(self, producto_id, almacen_id=None):
        return self._uno(self._select_producto(almacen_id) + "WHERE p.id = ?", (producto_id,))

    def producto_por_codigo(self, texto, almacen_id=None):
        """Busca por código de barras o código interno (también en las presentaciones).

        Devuelve (producto, presentación o None) o (None, None)."""
        texto = (texto or "").strip()
        if not texto:
            return None, None
        producto = self._uno(self._select_producto(almacen_id) + "WHERE p.activo = 1 AND (p.barras = ? OR p.codigo = ?) "
                             "ORDER BY p.barras = ? DESC LIMIT 1", (texto, texto, texto))
        if producto:
            return producto, None
        presentacion = self._uno("SELECT pr.* FROM presentaciones pr JOIN productos p ON p.id = pr.producto_id "
                                 "WHERE pr.barras = ? AND pr.barras != '' AND p.activo = 1 LIMIT 1", (texto,))
        if presentacion:
            return self.producto(presentacion["producto_id"], almacen_id), presentacion
        return None, None

    def siguiente_codigo(self, prefijo="P"):
        """Siguiente código interno libre: P0001, P0002…"""
        numeros = [int(f["codigo"][len(prefijo):]) for f in self._consultar(
            "SELECT codigo FROM productos WHERE codigo LIKE ?", (f"{prefijo}%",)) if f["codigo"][len(prefijo):].isdigit()]
        siguiente = max(numeros, default=0) + 1
        return f"{prefijo}{siguiente:04d}"

    def codigo_libre(self, codigo, producto_id=None):
        return not self._valor("SELECT 1 FROM productos WHERE codigo = ? AND id != ?", (codigo, producto_id or 0))

    def barras_en_uso(self, barras, producto_id=None):
        """Nombre del otro producto que ya usa ese código de barras, o None."""
        if not barras:
            return None
        otro = self._valor("SELECT nombre FROM productos WHERE barras = ? AND id != ?", (barras, producto_id or 0))
        if otro:
            return otro
        return self._valor("SELECT p.nombre FROM presentaciones pr JOIN productos p ON p.id = pr.producto_id "
                           "WHERE pr.barras = ? AND pr.producto_id != ?", (barras, producto_id or 0))

    def actualizar_producto(self, producto_id, datos):
        """Cambia la ficha (no el stock ni el costo, que se mueven con el kardex)."""
        campos = {k: datos[k] for k in CAMPOS_PRODUCTO if k in datos}
        if not campos:
            return
        campos["actualizado"] = fh_texto(ahora())
        try:
            self._ejecutar(f"UPDATE productos SET {', '.join(f'{k} = ?' for k in campos)} WHERE id = ?",
                           [*campos.values(), producto_id])
        except sqlite3.IntegrityError as e:
            raise DatoDuplicado("Ya existe un producto con ese código") from e

    def fijar_costo(self, producto_id, costo):
        """Corrige el costo promedio a mano (solo cuando no hay stock que lo respalde, p. ej. al empezar)."""
        self._ejecutar("UPDATE productos SET costo = ?, actualizado = ? WHERE id = ?",
                       (max(0.0, float(costo)), fh_texto(ahora()), producto_id))

    def imagen(self, producto_id):
        fila = self._uno("SELECT imagen FROM productos WHERE id = ?", (producto_id,))
        return bytes(fila["imagen"]) if fila and fila["imagen"] else None

    def fijar_imagen(self, producto_id, datos):
        self._ejecutar("UPDATE productos SET imagen = ? WHERE id = ?", (datos, producto_id))

    def cambiar_estado_producto(self, producto_id, activo):
        self._ejecutar("UPDATE productos SET activo = ?, actualizado = ? WHERE id = ?",
                       (1 if activo else 0, fh_texto(ahora()), producto_id))

    def producto_tiene_historial(self, producto_id):
        return bool(self._valor("SELECT 1 FROM venta_items WHERE producto_id = ? UNION SELECT 1 FROM compra_items "
                                "WHERE producto_id = ? UNION SELECT 1 FROM movimientos WHERE producto_id = ? AND tipo "
                                "!= 'inicial' LIMIT 1", (producto_id, producto_id, producto_id)))

    def borrar_producto(self, producto_id):
        if self.producto_tiene_historial(producto_id):
            raise NoPermitido("El producto tiene ventas, compras o movimientos: solo puede desactivarse")
        with self._candado, self._con:
            self._con.execute("DELETE FROM conteo_items WHERE producto_id = ?", (producto_id,))
            self._con.execute("DELETE FROM productos WHERE id = ?", (producto_id,))

    def presentaciones(self, producto_id=None):
        if producto_id is None:
            return self._consultar("SELECT * FROM presentaciones ORDER BY producto_id, factor")
        return self._consultar("SELECT * FROM presentaciones WHERE producto_id = ? ORDER BY factor", (producto_id,))

    def guardar_presentaciones(self, producto_id, presentaciones):
        """Reemplaza las presentaciones: [{"nombre", "factor", "precio", "barras"}]."""
        with self._candado, self._con:
            self._con.execute("DELETE FROM presentaciones WHERE producto_id = ?", (producto_id,))
            for p in presentaciones:
                self._con.execute("INSERT INTO presentaciones (producto_id, nombre, factor, precio, barras) "
                                  "VALUES (?, ?, ?, ?, ?)", (producto_id, p["nombre"].strip(), float(p["factor"]),
                                                             float(p.get("precio") or 0), p.get("barras") or ""))

    def stock_por_almacen(self, producto_id):
        return self._consultar("SELECT a.id, a.nombre, COALESCE(s.cantidad, 0) AS cantidad FROM almacenes a "
                               "LEFT JOIN stock s ON s.almacen_id = a.id AND s.producto_id = ? WHERE a.activo = 1 OR "
                               "COALESCE(s.cantidad, 0) != 0 ORDER BY a.id", (producto_id,))

    def lotes(self, producto_id=None, almacen_id=None, con_stock=True):
        sql = ("SELECT l.*, p.nombre AS producto, p.codigo, p.unidad, a.nombre AS almacen FROM lotes l "
               "JOIN productos p ON p.id = l.producto_id JOIN almacenes a ON a.id = l.almacen_id WHERE 1 = 1 ")
        parametros = []
        if producto_id:
            sql += "AND l.producto_id = ? "
            parametros.append(producto_id)
        if almacen_id:
            sql += "AND l.almacen_id = ? "
            parametros.append(almacen_id)
        if con_stock:
            sql += "AND l.cantidad > 0 "
        return self._consultar(sql + "ORDER BY l.vence IS NULL, l.vence, l.id", parametros)

    def stock_bajo(self, almacen_id=None):
        """Productos activos con control de stock en o por debajo de su mínimo (los agotados primero)."""
        return [p for p in self.productos(activos=True, almacen_id=almacen_id, tipo="producto")
                if p["stock"] <= 0 or (p["stock_min"] and p["stock"] <= p["stock_min"])]

    # ── Clientes ──

    _SELECT_CLIENTE = (
        "SELECT c.*, COALESCE((SELECT SUM(v.saldo) FROM ventas v WHERE v.cliente_id = c.id AND v.estado = 'emitida'), "
        "0) AS saldo, (SELECT COUNT(*) FROM ventas v WHERE v.cliente_id = c.id AND v.estado = 'emitida') AS ventas, "
        "COALESCE((SELECT SUM(v.total) FROM ventas v WHERE v.cliente_id = c.id AND v.estado = 'emitida'), 0) "
        "AS comprado, (SELECT MAX(v.fecha) FROM ventas v WHERE v.cliente_id = c.id AND v.estado = 'emitida') "
        "AS ultima FROM clientes c ")

    def clientes(self, activos=None):
        sql, parametros = self._SELECT_CLIENTE + "WHERE 1 = 1 ", []
        if activos is not None:
            sql += "AND c.activo = ? "
            parametros.append(1 if activos else 0)
        return self._consultar(sql + "ORDER BY c.id != 1, c.nombre COLLATE NOCASE", parametros)

    def cliente(self, cliente_id):
        return self._uno(self._SELECT_CLIENTE + "WHERE c.id = ?", (cliente_id,))

    def cliente_por_documento(self, num_doc, excepto=None):
        if not num_doc:
            return None
        return self._uno("SELECT * FROM clientes WHERE num_doc = ? AND id != ?", (num_doc, excepto or 0))

    def guardar_cliente(self, datos, cliente_id=None):
        campos = {k: datos.get(k) for k in CAMPOS_CLIENTE if k in datos}
        if len((campos.get("nombre") or "").strip()) < 2:
            raise ValueError("Escribe el nombre del cliente")
        if campos.get("num_doc") and self.cliente_por_documento(campos["num_doc"], cliente_id):
            raise DatoDuplicado("Ya hay un cliente con ese documento")
        if cliente_id:
            self._ejecutar(f"UPDATE clientes SET {', '.join(f'{k} = ?' for k in campos)} WHERE id = ?",
                           [*campos.values(), cliente_id])
            return cliente_id
        campos["creado"] = fh_texto(ahora())
        return self._ejecutar(f"INSERT INTO clientes ({', '.join(campos)}) VALUES ({', '.join('?' * len(campos))})",
                              list(campos.values())).lastrowid

    def borrar_cliente(self, cliente_id):
        if cliente_id == config.CLIENTE_VARIOS:
            raise NoPermitido("«Clientes varios» no se puede borrar")
        if self._valor("SELECT 1 FROM ventas WHERE cliente_id = ? LIMIT 1", (cliente_id,)):
            raise NoPermitido("El cliente tiene ventas: solo puede desactivarse")
        self._ejecutar("DELETE FROM clientes WHERE id = ?", (cliente_id,))

    # ── Proveedores ──

    _SELECT_PROVEEDOR = (
        "SELECT pv.*, COALESCE((SELECT SUM(c.saldo) FROM compras c WHERE c.proveedor_id = pv.id AND c.estado = "
        "'registrada'), 0) AS saldo, (SELECT COUNT(*) FROM compras c WHERE c.proveedor_id = pv.id AND c.estado = "
        "'registrada') AS compras, COALESCE((SELECT SUM(c.total) FROM compras c WHERE c.proveedor_id = pv.id AND "
        "c.estado = 'registrada'), 0) AS comprado, (SELECT MAX(c.fecha) FROM compras c WHERE c.proveedor_id = pv.id "
        "AND c.estado = 'registrada') AS ultima FROM proveedores pv ")

    def proveedores(self, activos=None):
        sql, parametros = self._SELECT_PROVEEDOR + "WHERE 1 = 1 ", []
        if activos is not None:
            sql += "AND pv.activo = ? "
            parametros.append(1 if activos else 0)
        return self._consultar(sql + "ORDER BY pv.nombre COLLATE NOCASE", parametros)

    def proveedor(self, proveedor_id):
        return self._uno(self._SELECT_PROVEEDOR + "WHERE pv.id = ?", (proveedor_id,))

    def guardar_proveedor(self, datos, proveedor_id=None):
        campos = {k: datos.get(k) for k in CAMPOS_PROVEEDOR if k in datos}
        if len((campos.get("nombre") or "").strip()) < 2:
            raise ValueError("Escribe el nombre o la razón social del proveedor")
        if campos.get("ruc") and self._valor("SELECT 1 FROM proveedores WHERE ruc = ? AND id != ?",
                                             (campos["ruc"], proveedor_id or 0)):
            raise DatoDuplicado("Ya hay un proveedor con ese RUC")
        if proveedor_id:
            self._ejecutar(f"UPDATE proveedores SET {', '.join(f'{k} = ?' for k in campos)} WHERE id = ?",
                           [*campos.values(), proveedor_id])
            return proveedor_id
        campos["creado"] = fh_texto(ahora())
        return self._ejecutar(f"INSERT INTO proveedores ({', '.join(campos)}) VALUES "
                              f"({', '.join('?' * len(campos))})", list(campos.values())).lastrowid

    def borrar_proveedor(self, proveedor_id):
        if self._valor("SELECT 1 FROM compras WHERE proveedor_id = ? LIMIT 1", (proveedor_id,)):
            raise NoPermitido("El proveedor tiene compras: solo puede desactivarse")
        self._ejecutar("DELETE FROM proveedores WHERE id = ?", (proveedor_id,))

    # ── Usuarios ──

    def hay_usuarios(self):
        return bool(self._valor("SELECT 1 FROM usuarios LIMIT 1"))

    def usuarios(self):
        return self._consultar("SELECT id, usuario, nombre, rol, activo, intentos, bloqueado_hasta, ultimo_acceso, "
                               "creado FROM usuarios ORDER BY usuario COLLATE NOCASE")

    def usuario(self, usuario_id):
        return self._uno("SELECT id, usuario, nombre, rol, activo, bloqueado_hasta, ultimo_acceso FROM usuarios "
                         "WHERE id = ?", (usuario_id,))

    def crear_usuario(self, usuario, nombre, rol, contrasena):
        try:
            return self._ejecutar("INSERT INTO usuarios (usuario, nombre, rol, clave, creado) VALUES (?, ?, ?, ?, ?)",
                                  (usuario.strip(), nombre.strip(), rol, hash_contrasena(contrasena),
                                   fh_texto(ahora()))).lastrowid
        except sqlite3.IntegrityError as e:
            raise DatoDuplicado("Ese nombre de usuario ya existe") from e

    def actualizar_usuario(self, usuario_id, nombre=None, rol=None, activo=None):
        campos = {k: v for k, v in (("nombre", nombre), ("rol", rol), ("activo", activo)) if v is not None}
        if "activo" in campos:
            campos["activo"] = 1 if campos["activo"] else 0
        if campos:
            self._ejecutar(f"UPDATE usuarios SET {', '.join(f'{k} = ?' for k in campos)} WHERE id = ?",
                           [*campos.values(), usuario_id])

    def cambiar_contrasena(self, usuario_id, contrasena):
        self._ejecutar("UPDATE usuarios SET clave = ?, intentos = 0, bloqueado_hasta = NULL WHERE id = ?",
                       (hash_contrasena(contrasena), usuario_id))

    def verificar_contrasena_usuario(self, usuario_id, contrasena):
        guardado = self._valor("SELECT clave FROM usuarios WHERE id = ?", (usuario_id,))
        return bool(guardado) and verificar_contrasena(contrasena, guardado)

    def administradores_activos(self):
        return self._valor("SELECT COUNT(*) FROM usuarios WHERE rol = 'admin' AND activo = 1") or 0

    _HASH_FALSO = hash_contrasena("nadie-usa-esta-clave-0")

    def autenticar(self, usuario, contrasena, intentos_maximos=5, bloqueo_minutos=5):
        """(usuario, None) si entra; (None, motivo) si no. Bloquea la cuenta tras varios intentos fallidos."""
        with self._candado:
            fila = self._con.execute("SELECT * FROM usuarios WHERE usuario = ?", ((usuario or "").strip(),)).fetchone()
            fila = dict(fila) if fila else None
        momento = ahora()
        if not fila or not fila["activo"]:
            verificar_contrasena(contrasena, self._HASH_FALSO)  # mismo tiempo de respuesta: no revela si existe
            return None, "Usuario o contraseña incorrectos"
        bloqueo = fh_desde(fila["bloqueado_hasta"])
        if bloqueo and momento < bloqueo:
            return None, f"Cuenta bloqueada por intentos fallidos. Intenta después de las {bloqueo:%H:%M}"
        if verificar_contrasena(contrasena, fila["clave"]):
            self._ejecutar("UPDATE usuarios SET intentos = 0, bloqueado_hasta = NULL, ultimo_acceso = ? WHERE id = ?",
                           (fh_texto(momento), fila["id"]))
            fila.pop("clave", None)
            return fila, None
        intentos = (fila["intentos"] or 0) + 1
        if intentos >= intentos_maximos:
            hasta = momento + timedelta(minutes=bloqueo_minutos)
            self._ejecutar("UPDATE usuarios SET intentos = 0, bloqueado_hasta = ? WHERE id = ?",
                           (fh_texto(hasta), fila["id"]))
            return None, f"Demasiados intentos fallidos: la cuenta queda bloqueada {bloqueo_minutos} minutos"
        self._ejecutar("UPDATE usuarios SET intentos = ? WHERE id = ?", (intentos, fila["id"]))
        restantes = intentos_maximos - intentos
        return None, f"Usuario o contraseña incorrectos ({restantes} intento{'s' if restantes != 1 else ''} más)"

    # ── Bitácora ──

    def evento(self, usuario, accion, detalle=""):
        self._ejecutar("INSERT INTO bitacora (fecha, usuario, accion, detalle, terminal) VALUES (?, ?, ?, ?, ?)",
                       (fh_texto(ahora()), usuario, accion, (detalle or "")[:500], config.TERMINAL))

    def bitacora(self, desde=None, hasta=None, texto="", limite=500):
        sql, parametros = "SELECT * FROM bitacora WHERE 1 = 1 ", []
        if desde and hasta:
            sql += "AND substr(fecha, 1, 10) BETWEEN ? AND ? "
            parametros += [str(desde), str(hasta)]
        if texto:
            sql += "AND (accion LIKE ? OR detalle LIKE ? OR usuario LIKE ?) "
            parametros += [f"%{texto}%"] * 3
        return self._consultar(sql + "ORDER BY id DESC LIMIT ?", [*parametros, limite])

    # ── Mantenimiento ──

    def resumen(self):
        tablas = ("productos", "clientes", "proveedores", "ventas", "compras", "movimientos", "usuarios")
        with self._candado:
            filas = {t: self._con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tablas}
            primera = self._con.execute("SELECT MIN(fecha) FROM ventas").fetchone()[0]
            sqlite_ok = self._con.execute("PRAGMA quick_check").fetchone()[0] == "ok"
        try:
            tamano = sum(os.path.getsize(self.ruta + s) for s in ("", "-wal") if os.path.exists(self.ruta + s)) \
                if self.ruta else 0
        except OSError:
            tamano = 0
        return {"filas": filas, "tamano": tamano, "primera_venta": primera, "sqlite": sqlite3.sqlite_version,
                "integridad": sqlite_ok}

    def copiar_a(self, destino):
        """Copia consistente de la base (API de respaldo de SQLite), aunque se esté usando."""
        if self.remota:
            raise NoPermitido("Los respaldos se hacen en la PC principal")
        os.makedirs(os.path.dirname(destino) or ".", exist_ok=True)
        if os.path.exists(destino):
            os.remove(destino)
        copia = sqlite3.connect(destino)
        try:
            with self._candado:
                self._con.backup(copia)
        finally:
            copia.close()
