"""Constantes del producto, rutas de datos, rubros de negocio, roles y ajustes por defecto."""

import os
import platform

APP_NOMBRE = "InventaPro"
APP_DESCRIPCION = "Inventario y punto de venta"
APP_VERSION = "1.4.0"
EDITOR = "Dev_Dayuuu"

# ── Rutas ──
# Los datos van en %LOCALAPPDATA% (para llevarlos a otra PC se exporta un respaldo). INVENTAPRO_DATOS permite
# usar otra carpeta (pruebas, demostraciones o una unidad aparte).
_BASE_LOCAL = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), ".local", "share")
DATOS_DIR = os.environ.get("INVENTAPRO_DATOS") or os.path.join(_BASE_LOCAL, APP_NOMBRE)
BASE_DATOS = os.path.join(DATOS_DIR, "inventario.db")
RESPALDOS_DIR = os.path.join(DATOS_DIR, "respaldos")
REGISTRO_PATH = os.path.join(DATOS_DIR, "eventos.log")
DOCUMENTOS_DIR = os.path.join(os.path.expanduser("~"), "Documents", APP_NOMBRE)
COMPROBANTES_DIR = os.path.join(DOCUMENTOS_DIR, "Comprobantes")

EXTENSION_RESPALDO = ".ipbak"
TERMINAL = (platform.node() or "PC")[:40]

# ── Rubros: cada negocio arranca con sus categorías, unidades y funciones ──
# icono: nombre de ft.Icons (la interfaz lo convierte). ejemplos: (nombre, categoría, unidad, costo, precio, stock)
RUBROS = {
    "bodega": {
        "nombre": "Bodega / Minimarket", "icono": "STOREFRONT_OUTLINED",
        "descripcion": "Abarrotes, bebidas y productos de consumo diario, con vencimientos.",
        "categorias": ["Abarrotes", "Bebidas", "Lácteos y embutidos", "Snacks y golosinas", "Limpieza",
                       "Cuidado personal", "Licores", "Panadería", "Frutas y verduras"],
        "lotes": True,
        "ejemplos": [("Arroz extra 1 kg", "Abarrotes", "UND", 3.60, 4.50, 40),
                     ("Aceite vegetal 1 L", "Abarrotes", "UND", 7.80, 9.50, 24),
                     ("Azúcar rubia 1 kg", "Abarrotes", "UND", 3.20, 4.00, 30),
                     ("Gaseosa 500 ml", "Bebidas", "UND", 1.60, 2.50, 48),
                     ("Agua mineral 625 ml", "Bebidas", "UND", 0.90, 1.50, 60),
                     ("Leche evaporada 400 g", "Lácteos y embutidos", "UND", 3.10, 3.80, 36),
                     ("Galletas de soda x 6", "Snacks y golosinas", "PAQ", 1.40, 2.00, 25),
                     ("Detergente 500 g", "Limpieza", "UND", 4.20, 5.50, 15)],
    },
    "ferreteria": {
        "nombre": "Ferretería", "icono": "HARDWARE_OUTLINED",
        "descripcion": "Herramientas, construcción, electricidad y gasfitería; venta por metro o kilo.",
        "categorias": ["Herramientas manuales", "Herramientas eléctricas", "Electricidad", "Gasfitería", "Pinturas",
                       "Construcción", "Tornillería y fijación", "Cerrajería", "Jardinería"],
        "lotes": False,
        "ejemplos": [("Martillo de uña 16 oz", "Herramientas manuales", "UND", 18.00, 28.00, 12),
                     ("Cable eléctrico N.° 14 (metro)", "Electricidad", "M", 1.30, 2.20, 300),
                     ("Cemento Portland 42.5 kg", "Construcción", "BLS", 27.50, 32.00, 50),
                     ("Clavos de 2\" (kilo)", "Tornillería y fijación", "KG", 6.00, 9.00, 40),
                     ("Pintura látex blanco 1 gal", "Pinturas", "GLN", 32.00, 45.00, 10),
                     ("Tubo PVC 1/2\" x 5 m", "Gasfitería", "UND", 7.50, 11.00, 30),
                     ("Taladro percutor 650 W", "Herramientas eléctricas", "UND", 120.00, 179.00, 4),
                     ("Candado de bronce 40 mm", "Cerrajería", "UND", 15.00, 24.00, 15)],
    },
    "farmacia": {
        "nombre": "Farmacia / Botica", "icono": "LOCAL_PHARMACY_OUTLINED",
        "descripcion": "Medicamentos y cuidado personal con control de lotes y fechas de vencimiento.",
        "categorias": ["Medicamentos", "Genéricos", "Vitaminas y suplementos", "Cuidado personal", "Bebés",
                       "Dermocosmética", "Material médico"],
        "lotes": True,
        "ejemplos": [("Paracetamol 500 mg (tableta)", "Genéricos", "UND", 0.08, 0.30, 500),
                     ("Ibuprofeno 400 mg (tableta)", "Genéricos", "UND", 0.12, 0.50, 400),
                     ("Amoxicilina 500 mg (cápsula)", "Medicamentos", "UND", 0.25, 0.80, 300),
                     ("Vitamina C 1 g x 10", "Vitaminas y suplementos", "CJA", 6.50, 12.00, 20),
                     ("Alcohol 70° 250 ml", "Material médico", "FCO", 2.80, 5.00, 30),
                     ("Pañales talla M x 30", "Bebés", "PAQ", 28.00, 39.90, 10),
                     ("Bloqueador SPF 50 120 ml", "Dermocosmética", "TUB", 25.00, 42.00, 8)],
    },
    "ropa": {
        "nombre": "Ropa y calzado", "icono": "CHECKROOM_OUTLINED",
        "descripcion": "Prendas, calzado y accesorios por modelo, talla y color.",
        "categorias": ["Damas", "Caballeros", "Niños", "Calzado", "Accesorios", "Ropa interior", "Deportiva"],
        "lotes": False,
        "ejemplos": [("Polo algodón básico talla M", "Caballeros", "UND", 12.00, 25.00, 30),
                     ("Jean clásico talla 30", "Caballeros", "UND", 45.00, 89.00, 12),
                     ("Blusa casual talla S", "Damas", "UND", 20.00, 45.00, 15),
                     ("Zapatillas urbanas talla 40", "Calzado", "PAR", 70.00, 139.00, 8),
                     ("Medias deportivas x 3", "Accesorios", "PAQ", 6.00, 15.00, 40),
                     ("Casaca impermeable talla L", "Deportiva", "UND", 60.00, 119.00, 6)],
    },
    "tecnologia": {
        "nombre": "Tecnología y celulares", "icono": "PHONE_IPHONE",
        "descripcion": "Equipos, accesorios, repuestos y servicio técnico.",
        "categorias": ["Celulares", "Accesorios", "Cómputo", "Audio", "Cables y cargadores", "Repuestos",
                       "Servicio técnico"],
        "lotes": False,
        "ejemplos": [("Cargador USB-C 20 W", "Cables y cargadores", "UND", 18.00, 39.00, 20),
                     ("Cable USB-C 1 m", "Cables y cargadores", "UND", 5.00, 15.00, 40),
                     ("Audífonos inalámbricos", "Audio", "UND", 45.00, 89.00, 10),
                     ("Mica de vidrio templado", "Accesorios", "UND", 2.50, 15.00, 60),
                     ("Memoria USB 64 GB", "Cómputo", "UND", 16.00, 32.00, 15),
                     ("Mouse inalámbrico", "Cómputo", "UND", 15.00, 35.00, 12)],
    },
    "libreria": {
        "nombre": "Librería y útiles", "icono": "MENU_BOOK_OUTLINED",
        "descripcion": "Útiles escolares y de oficina, papelería, libros y regalos.",
        "categorias": ["Útiles escolares", "Oficina", "Papelería", "Libros", "Arte y manualidades", "Regalos"],
        "lotes": False,
        "ejemplos": [("Cuaderno cuadriculado A4 100 h", "Útiles escolares", "UND", 3.50, 6.00, 50),
                     ("Lapicero azul", "Útiles escolares", "UND", 0.60, 1.50, 120),
                     ("Papel bond A4 x 500", "Papelería", "PAQ", 14.00, 19.00, 20),
                     ("Colores x 12", "Arte y manualidades", "CJA", 6.00, 11.00, 25),
                     ("Folder manila A4", "Oficina", "UND", 0.25, 0.60, 200),
                     ("Goma en barra 21 g", "Útiles escolares", "UND", 1.80, 3.50, 40)],
    },
    "restaurante": {
        "nombre": "Restaurante / Cafetería", "icono": "RESTAURANT_OUTLINED",
        "descripcion": "Carta de platos y bebidas, insumos y desechables.",
        "categorias": ["Platos", "Bebidas", "Postres", "Insumos", "Desechables"],
        "lotes": False,
        "ejemplos": [("Menú del día", "Platos", "UND", 6.00, 12.00, 0, "servicio"),
                     ("Lomo saltado", "Platos", "UND", 9.00, 22.00, 0, "servicio"),
                     ("Ceviche de pescado", "Platos", "UND", 10.00, 25.00, 0, "servicio"),
                     ("Arroz chaufa", "Platos", "UND", 6.00, 16.00, 0, "servicio"),
                     ("Jugo de naranja", "Bebidas", "UND", 1.80, 6.00, 0, "servicio"),
                     ("Café americano", "Bebidas", "UND", 0.80, 5.00, 0, "servicio"),
                     ("Chicha morada (jarra)", "Bebidas", "UND", 3.00, 12.00, 0, "servicio"),
                     ("Gaseosa 500 ml", "Bebidas", "UND", 1.60, 3.50, 48),
                     ("Agua mineral 625 ml", "Bebidas", "UND", 0.90, 2.50, 36),
                     ("Torta de chocolate", "Postres", "UND", 2.50, 7.00, 0, "servicio"),
                     ("Arroz extra", "Insumos", "KG", 3.80, 0, 25),
                     ("Carne de res (lomo)", "Insumos", "KG", 32.00, 0, 8),
                     ("Papa amarilla", "Insumos", "KG", 3.50, 0, 20),
                     ("Táper descartable", "Desechables", "UND", 0.25, 0.50, 200)],
    },
    "distribuidora": {
        "nombre": "Distribuidora / Mayorista", "icono": "LOCAL_SHIPPING_OUTLINED",
        "descripcion": "Venta por caja y por mayor, varios almacenes y crédito a clientes.",
        "categorias": ["Abarrotes", "Bebidas", "Limpieza", "Cuidado personal", "Descartables", "Otros"],
        "lotes": True,
        "ejemplos": [("Gaseosa 3 L", "Bebidas", "UND", 7.20, 9.00, 120),
                     ("Agua mineral 2.5 L", "Bebidas", "UND", 2.40, 3.50, 200),
                     ("Fideo spaghetti 500 g", "Abarrotes", "UND", 2.10, 2.80, 300),
                     ("Papel higiénico x 4", "Cuidado personal", "PAQ", 3.80, 5.20, 150),
                     ("Lejía 1 L", "Limpieza", "UND", 2.00, 3.00, 100)],
    },
    "otro": {
        "nombre": "Otro negocio", "icono": "CATEGORY_OUTLINED",
        "descripcion": "Empieza con un catálogo general y personalízalo a tu manera.",
        "categorias": ["General", "Servicios"],
        "lotes": False,
        "ejemplos": [("Producto de ejemplo A", "General", "UND", 10.00, 15.00, 20),
                     ("Producto de ejemplo B", "General", "UND", 25.00, 39.90, 10),
                     ("Servicio de ejemplo", "Servicios", "SRV", 0.00, 50.00, 0, "servicio")],
    },
}

# Unidades de medida: (código, nombre, admite decimales)
UNIDADES = [
    ("UND", "Unidad", False), ("KG", "Kilogramo", True), ("G", "Gramo", False), ("M", "Metro", True),
    ("LT", "Litro", True), ("GLN", "Galón", True), ("CJA", "Caja", False), ("PAQ", "Paquete", False),
    ("DOC", "Docena", False), ("PAR", "Par", False), ("BLS", "Bolsa", False), ("ROL", "Rollo", False),
    ("PZA", "Pieza", False), ("BLI", "Blíster", False), ("FCO", "Frasco", False), ("TUB", "Tubo", False),
    ("SRV", "Servicio", False),
]

# Código UN/ECE (catálogo 03 de SUNAT) que corresponde a cada unidad al emitir comprobantes electrónicos.
# Se puede cambiar por unidad en Ajustes › Categorías y unidades.
UNIDADES_SUNAT = {"UND": "NIU", "KG": "KGM", "G": "GRM", "M": "MTR", "LT": "LTR", "GLN": "GLL", "CJA": "BX",
                  "PAQ": "PK", "DOC": "DZN", "PAR": "PR", "BLS": "BG", "ROL": "NIU", "PZA": "C62", "BLI": "NIU",
                  "FCO": "BO", "TUB": "TU", "SRV": "ZZ"}

TIPOS_PRODUCTO = {"producto": "Producto", "servicio": "Servicio (sin stock)",
                  "modelo": "Modelo con tallas y colores"}
IMPUESTOS = {"gravado": "Gravado", "exonerado": "Exonerado", "inafecto": "Inafecto"}

# ── Ventas ──
COMPROBANTES = {"nota": "Nota de venta", "boleta": "Boleta de venta", "factura": "Factura"}
SERIES_DEFECTO = {"nota": "NV01", "boleta": "B001", "factura": "F001"}
METODOS_PAGO = {"efectivo": "Efectivo", "tarjeta": "Tarjeta", "yape": "Yape / Plin", "transferencia": "Transferencia",
                "credito": "Crédito"}
TIPOS_DOC_CLIENTE = {"DNI": "DNI", "RUC": "RUC", "CE": "Carné de extranjería", "PAS": "Pasaporte", "-": "Sin documento"}
CLIENTE_VARIOS = 1          # id fijo del cliente genérico («Clientes varios»)

# ── Módulos según el rubro ──
# Cada módulo agrega sus vistas al menú y sus campos a la ficha del producto. El asistente activa los del rubro
# elegido; en Ajustes › Módulos del negocio se prenden o apagan (hay negocios mixtos).
MODULOS = {
    "restaurante": {
        "nombre": "Restaurante y cafetería", "icono": "RESTAURANT_MENU",
        "descripcion": "Mesas por ambiente, pedidos (mesa, para llevar y delivery), comandas a cocina y bar, pantalla "
                       "de cocina, pre-cuenta, cuenta dividida, mozos y recetas que descuentan insumos.",
        "secciones": ["mesas", "cocina"],
    },
    "variantes": {
        "nombre": "Tallas y colores", "icono": "CHECKROOM",
        "descripcion": "Modelos con tallas y colores: cada combinación tiene su propio stock, código de barras y "
                       "precio. Al vender se elige en una matriz de talla × color o se escanea la etiqueta.",
        "secciones": [],
    },
    "farmacia": {
        "nombre": "Botica y farmacia", "icono": "MEDICATION_OUTLINED",
        "descripcion": "Principio activo, concentración, forma farmacéutica, laboratorio y registro sanitario. "
                       "Buscar por principio activo muestra todas las marcas (genéricos) y avisa si requiere receta.",
        "secciones": [],
        "campos": [("principio_activo", "Principio activo", "texto"), ("concentracion", "Concentración", "texto"),
                   ("forma", "Forma farmacéutica", "texto"), ("laboratorio", "Laboratorio", "texto"),
                   ("registro", "Registro sanitario", "texto"), ("receta", "Requiere receta médica", "si_no")],
    },
    "series": {
        "nombre": "Series, IMEI y garantías", "icono": "VERIFIED_USER_OUTLINED",
        "descripcion": "Pide el número de serie o IMEI al vender, lo imprime en el comprobante y permite buscar "
                       "cualquier equipo vendido para ver su garantía.",
        "secciones": ["garantias"],
        "campos": [("series", "Pide número de serie o IMEI al vender", "si_no"),
                   ("garantia_meses", "Garantía (meses)", "numero")],
    },
    "listas": {
        "nombre": "Listas de precios", "icono": "PRICE_CHANGE_OUTLINED",
        "descripcion": "Precios distintos por tipo de cliente (mayorista, bodeguero, especial): un porcentaje sobre "
                       "el precio normal o precios propios por producto. Al elegir al cliente, la venta usa su lista.",
        "secciones": [],
    },
    "libreria": {
        "nombre": "Datos de libros", "icono": "MENU_BOOK_OUTLINED",
        "descripcion": "ISBN, autor, editorial y edición en la ficha del libro; se busca por cualquiera de ellos.",
        "secciones": [],
        "campos": [("isbn", "ISBN", "texto"), ("autor", "Autor", "texto"), ("editorial", "Editorial", "texto"),
                   ("edicion", "Edición / año", "texto")],
    },
}
MODULOS_POR_RUBRO = {"restaurante": ["restaurante"], "ropa": ["variantes"], "farmacia": ["farmacia"],
                     "tecnologia": ["series"], "distribuidora": ["listas"], "libreria": ["libreria"]}
TALLAS_SUGERIDAS = {"Ropa (letras)": "XS S M L XL XXL", "Pantalones": "28 30 32 34 36 38",
                    "Calzado": "35 36 37 38 39 40 41 42 43 44", "Niños": "2 4 6 8 10 12 14 16", "Única": "Única"}
COLORES_SUGERIDOS = ["Negro", "Blanco", "Azul", "Rojo", "Gris", "Beige", "Verde", "Rosado", "Marrón", "Celeste"]


def campos_de_modulos(ajustes):
    """Los datos extra que piden los módulos activos en la ficha del producto: [(clave, etiqueta, tipo)]."""
    return [c for m in modulos_activos(ajustes) for c in MODULOS[m].get("campos", [])]


def modulos_activos(ajustes):
    """Los módulos encendidos; si nunca se eligieron, los del rubro."""
    elegidos = ajustes.get("modulos")
    if elegidos is None:
        elegidos = MODULOS_POR_RUBRO.get(ajustes.get("rubro") or "", [])
    return [m for m in elegidos if m in MODULOS]


def seccion_de_modulo(clave):
    return next((m for m, datos in MODULOS.items() if clave in datos["secciones"]), None)


# ── Restaurante ──
AREAS_PREPARACION = {"cocina": "Cocina", "bar": "Bar", "": "No se prepara (se sirve directo)"}
NOTAS_RAPIDAS = ["Sin cebolla", "Sin ají", "Poco sal", "Sin hielo", "Bien cocido", "Término medio", "Para llevar",
                 "Aparte la salsa", "Sin cremas", "Extra queso"]

# ── Facturación electrónica (SUNAT) ──
PROVEEDORES_SUNAT = {
    "prueba": ("Modo de prueba", "Simula la emisión: genera el código QR y el resumen, pero no envía nada a SUNAT. "
                                 "Sirve para capacitar al personal y probar la configuración."),
    "nubefact": ("Nubefact (en la nube)", "PSE y OSE autorizado por SUNAT. Firma y envía cada comprobante; necesita "
                                          "internet al vender (si no hay, el comprobante queda en cola)."),
    "nubefact_local": ("Nubefact OFFLINE o PSE compatible", "La misma API instalada en esta PC (localhost) u otro "
                                                            "proveedor que use el formato JSON de Nubefact."),
}
REGIMENES_SUNAT = {"nrus": "Nuevo RUS", "rer": "Régimen Especial (RER)", "mype": "Régimen MYPE Tributario",
                   "general": "Régimen General"}
MOTIVOS_NOTA_CREDITO = {"01": "Anulación de la operación", "02": "Anulación por error en el RUC",
                        "06": "Devolución total"}

# ── Compras ──
DOCUMENTOS_COMPRA = {"factura": "Factura", "boleta": "Boleta", "guia": "Guía de remisión", "nota": "Nota de venta",
                     "otro": "Otro"}

# ── Inventario (kardex) ──
# tipo: (texto, signo) — el signo es solo informativo: la cantidad del movimiento ya lleva el suyo.
MOVIMIENTOS = {
    "inicial": ("Stock inicial", 1), "compra": ("Compra", 1), "venta": ("Venta", -1),
    "ajuste_entrada": ("Ajuste de entrada", 1), "ajuste_salida": ("Ajuste de salida", -1),
    "traslado_entrada": ("Traslado recibido", 1), "traslado_salida": ("Traslado enviado", -1),
    "anulacion_venta": ("Anulación de venta", 1), "anulacion_compra": ("Anulación de compra", -1),
    "conteo": ("Toma de inventario", 0),
}
MOTIVOS_AJUSTE = {
    "entrada": ["Sobrante de inventario", "Devolución de cliente", "Bonificación del proveedor", "Producción o armado",
                "Corrección de un error", "Otro"],
    "salida": ["Merma o deterioro", "Producto vencido", "Robo o pérdida", "Consumo interno", "Muestra o regalo",
               "Devolución al proveedor", "Corrección de un error", "Otro"],
}
CONCEPTOS_CAJA = {
    "ingreso": ["Cambio (sencillo)", "Aporte del dueño", "Otro ingreso"],
    "egreso": ["Pago a proveedor", "Gastos del local", "Servicios (luz, agua, internet)", "Movilidad",
               "Retiro del dueño", "Pago de personal", "Otro egreso"],
}
DENOMINACIONES = [200, 100, 50, 20, 10, 5, 2, 1, 0.5, 0.2, 0.1]

# ── Usuarios ──
ROLES = {
    "admin": ("Administrador", "Acceso total: configuración, usuarios, costos, anulaciones y respaldos."),
    "supervisor": ("Supervisor", "Todo el día a día (ventas, inventario, compras y reportes) sin la configuración."),
    "cajero": ("Cajero / vendedor", "Vende, cobra, maneja la caja y registra clientes. No ve costos ni utilidades."),
    "almacen": ("Almacenero", "Productos, inventario, compras y proveedores. No vende ni ve la caja."),
    "mozo": ("Mozo / mesero", "Restaurante: abre mesas, toma pedidos, los envía a cocina e imprime la pre-cuenta. "
                              "No cobra."),
    "cocinero": ("Cocina / bar", "Restaurante: solo la pantalla de cocina para preparar y despachar los pedidos."),
}
SECCIONES_TODAS = {"panel", "vender", "mesas", "cocina", "ventas", "electronicos", "garantias", "caja", "clientes",
                   "productos", "inventario", "compras", "proveedores", "reportes", "ajustes"}
PERMISOS = {
    "admin": SECCIONES_TODAS | {"ver_costos", "anular", "descuento_libre", "editar_precios", "editar"},
    "supervisor": (SECCIONES_TODAS - {"ajustes"}) | {"ver_costos", "anular", "descuento_libre", "editar_precios",
                                                      "editar"},
    "cajero": {"panel", "vender", "mesas", "cocina", "ventas", "electronicos", "garantias", "caja", "clientes"},
    "almacen": {"panel", "productos", "inventario", "compras", "proveedores", "reportes", "ver_costos", "editar"},
    "mozo": {"mesas", "cocina"},
    "cocinero": {"cocina"},
}

COLORES_MARCA = ["#0F766E", "#2563EB", "#16A34A", "#7C3AED", "#DB2777", "#E11D48", "#EA580C", "#CA8A04",
                 "#0891B2", "#4F46E5", "#1E293B", "#9333EA"]
COLORES_CATEGORIA = ["#2563EB", "#0F766E", "#7C3AED", "#DB2777", "#EA580C", "#0891B2", "#4F46E5", "#16A34A",
                     "#CA8A04", "#E11D48", "#475569", "#9333EA"]

AJUSTES_DEFECTO = {
    # Negocio (se muestra en la ventana, el inicio de sesión, los comprobantes y los reportes)
    "empresa_nombre": "Mi Negocio",
    "empresa_ruc": "",
    "empresa_direccion": "",
    "empresa_telefono": "",
    "empresa_correo": "",
    "empresa_lema": "",
    "rubro": "otro",
    "color_primario": "#0F766E",
    "tema": "light",
    # Moneda e impuestos
    "moneda": "S/",
    "impuesto_nombre": "IGV",
    "impuesto_pct": 18.0,
    "precios_incluyen_impuesto": True,
    # Inventario
    "usar_lotes": False,              # habilita el control de lotes y vencimientos en los productos
    "dias_alerta_vencimiento": 30,
    "permitir_stock_negativo": False,
    "almacen_venta": 0,               # almacén desde el que vende este equipo (0 = el principal)
    # Ventas
    "exigir_caja_abierta": True,
    "descuento_max_pct": 10.0,        # descuento máximo que puede dar un cajero (los demás no tienen límite)
    "comprobante_defecto": "nota",
    "serie_nota": "NV01",
    "serie_boleta": "B001",
    "serie_factura": "F001",
    "ticket_ancho": 80,               # 80 o 58 mm (impresoras térmicas) o 0 = hoja A4
    "ticket_mensaje": "¡Gracias por su compra!",
    "ticket_leyenda": "Comprobante interno. No reemplaza al comprobante electrónico.",
    "ticket_abrir": True,             # abrir el comprobante para imprimir al terminar cada venta
    "cotizacion_dias": 7,
    "icbper_monto": 0.50,             # impuesto al consumo de bolsas de plástico, por bolsa (Ley 30884)
    # Módulos del negocio (None = los del rubro) y restaurante
    "modulos": None,
    "restaurante_mozos": [],          # nombres de los mozos (no necesitan usuario en el sistema)
    "restaurante_imprimir_comandas": True,
    "restaurante_propina_pct": 10.0,  # propina sugerida en la pre-cuenta (0 = no se muestra)
    # Facturación electrónica (SUNAT)
    "sunat_activo": False,            # boletas y facturas se emiten como comprobantes electrónicos
    "sunat_proveedor": "prueba",      # prueba | nubefact | nubefact_local
    "sunat_ruta": "",                 # URL de la API del proveedor
    "sunat_token": "",
    "sunat_regimen": "mype",          # nrus no emite facturas
    "sunat_amazonia": False,          # exoneración del IGV de la Ley 27037 (afectación 20 y leyenda 2001)
    "sunat_enviar_cliente": False,    # el proveedor envía el comprobante al correo del cliente
    "sunat_codigo_producto": "",      # código de producto SUNAT (8 dígitos) para los productos que no tienen uno
    "serie_nc_boleta": "BC01",        # notas de crédito que modifican boletas
    "serie_nc_factura": "FC01",       # notas de crédito que modifican facturas
    # Pantalla de inicio de sesión
    "login_fondo": "aurora",          # aurora (animado con el color de la marca) | imagen | solido
    "login_oscurecer": 0.45,          # velo sobre la imagen de fondo (0 a 0.85)
    "login_animaciones": True,
    "login_mensaje": "",              # frase de bienvenida en el panel de la marca
    # Seguridad
    "bloqueo_inactividad_min": 30,
    "intentos_maximos": 5,
    "bloqueo_minutos": 5,
    # Respaldos
    "respaldo_local": True,           # copia diaria dentro del equipo
    "respaldo_carpeta": "",           # copia diaria en otra unidad (USB, disco externo, red)
    "respaldo_ultimo": "",
    "respaldo_externo_ultimo": "",
    "configurado": False,
}
