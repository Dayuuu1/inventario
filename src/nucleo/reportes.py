"""Reportes: arman las columnas y filas que la interfaz muestra y exportar.py guarda en Excel, PDF o CSV.

Los valores van crudos (números, fechas) y cada exportador les da su formato.
"""

from dataclasses import dataclass, field
from datetime import date, timedelta

from . import compras, config, inventario, ventas
from .utils import (cantidad, fecha_corta, fecha_desde, fh_corta, fh_desde, hoy, margen, porcentaje, rango_fechas,
                    redondear)

# clave: (título, descripción, requiere ver costos, usa el período)
TIPOS = {
    "ventas": ("Ventas del período", "Cada comprobante con su cliente, vendedor, forma de pago y total.", False, True),
    "ventas_productos": ("Ventas por producto", "Cantidad vendida, importe, costo y utilidad de cada producto.",
                         True, True),
    "ventas_categorias": ("Ventas por categoría", "Importe, costo, utilidad y participación de cada categoría.",
                          True, True),
    "ventas_vendedor": ("Ventas por vendedor", "Comprobantes, total y ticket promedio de cada usuario.", False, True),
    "utilidad": ("Utilidad por día", "Ventas, costo de lo vendido, utilidad y margen de cada día.", True, True),
    "inventario": ("Inventario valorizado", "Stock actual de cada producto con su valor a costo y a precio de venta.",
                   True, False),
    "stock_bajo": ("Stock bajo y reposición", "Productos agotados o bajo el mínimo, con la cantidad sugerida a "
                                              "comprar.", False, False),
    "vencimientos": ("Lotes por vencer", "Lotes con stock que vencen en los próximos días o ya vencieron.", False,
                     False),
    "kardex": ("Kardex de movimientos", "Entradas y salidas de inventario con saldo y costo unitario.", True, True),
    "compras": ("Compras del período", "Documentos de compra por proveedor con lo pagado y el saldo.", True, True),
    "por_cobrar": ("Cuentas por cobrar", "Ventas al crédito con saldo pendiente y sus días de antigüedad.", False,
                   False),
    "por_pagar": ("Cuentas por pagar", "Compras con saldo pendiente a proveedores.", True, False),
    "caja": ("Cierres de caja", "Aperturas y cierres con lo esperado, lo contado y la diferencia.", False, True),
    "sin_movimiento": ("Productos sin ventas", "Productos con stock que no se vendieron en el período.", True, True),
}


@dataclass
class Columna:
    titulo: str
    clave: str
    ancho: float = 10          # ancho relativo (≈ caracteres)
    tipo: str = "texto"        # texto | fecha | fechahora | entero | cantidad | moneda | porcentaje | estado
    alinear: str = ""          # izq | der | centro ("" = según el tipo)

    @property
    def alineacion(self):
        if self.alinear:
            return self.alinear
        return "der" if self.tipo in ("entero", "cantidad", "moneda", "porcentaje") else \
            "centro" if self.tipo in ("fecha", "fechahora", "estado") else "izq"


@dataclass
class Reporte:
    tipo: str
    titulo: str
    periodo: str
    columnas: list
    filas: list
    totales: dict | None = None
    horizontal: bool = True
    notas: list = field(default_factory=list)

    @property
    def planas(self):
        return self.columnas


def formatear(valor, tipo):
    """Texto para mostrar en pantalla, PDF o CSV."""
    if valor is None or valor == "":
        return ""
    if tipo == "fecha":
        return fecha_corta(valor)
    if tipo == "fechahora":
        return fh_corta(valor)
    if tipo == "moneda":
        return f"{float(valor):,.2f}"
    if tipo == "cantidad":
        return cantidad(valor)
    if tipo == "porcentaje":
        return porcentaje(valor)
    if tipo == "entero":
        return f"{int(valor):,}"
    return str(valor)


def _periodo(desde, hasta):
    if desde == hasta:
        return f"Del día {fecha_corta(desde)}"
    return f"Del {fecha_corta(desde)} al {fecha_corta(hasta)}"


def _totales(filas, *claves):
    return {c: redondear(sum(f.get(c) or 0 for f in filas)) for c in claves}


def generar(db, tipo, desde, hasta, almacen_id=None, categoria_id=None, dias=30, producto_id=None):
    if tipo not in TIPOS:
        raise ValueError("Tipo de reporte desconocido")
    titulo = TIPOS[tipo][0]
    periodo = _periodo(desde, hasta) if TIPOS[tipo][3] else f"Al {fecha_corta(hoy())}"
    if almacen_id:
        almacen = db.almacen(almacen_id)
        periodo += f" · {almacen['nombre']}" if almacen else ""
    if producto_id:
        producto = db.producto(producto_id)
        titulo += f" · {producto['nombre']}" if producto else ""
    constructor = globals()[f"_{tipo}"]
    columnas, filas, totales, notas = constructor(db, desde, hasta, almacen_id=almacen_id, categoria_id=categoria_id,
                                                  dias=dias, producto_id=producto_id)
    return Reporte(tipo, titulo, periodo, columnas, filas, totales, notas=notas)


# ── Ventas ──

def _ventas(db, desde, hasta, **_):
    filas = []
    for v in reversed(ventas.listar(db, desde, hasta)):
        metodos = ", ".join(config.METODOS_PAGO.get(m, m) for m in (v["metodos"] or "").split(",") if m)
        if v["saldo"] > 0.004:
            metodos = (metodos + ", " if metodos else "") + "Crédito"
        anulada = v["estado"] == "anulada"
        filas.append({"fecha": v["fecha"], "documento": v["documento"],
                      "tipo": config.COMPROBANTES.get(v["tipo"], v["tipo"]), "cliente": v["cliente"],
                      "usuario": v["usuario"] or "", "metodos": metodos, "descuento": v["descuento"],
                      "total": 0 if anulada else v["total"], "saldo": v["saldo"],
                      "estado": "Anulada" if anulada else "Emitida", "_color": "#DC2626" if anulada else "#16A34A"})
    columnas = [Columna("Fecha", "fecha", 14, "fechahora"), Columna("Comprobante", "documento", 13),
                Columna("Tipo", "tipo", 12), Columna("Cliente", "cliente", 26), Columna("Vendedor", "usuario", 11),
                Columna("Pago", "metodos", 16), Columna("Descuento", "descuento", 10, "moneda"),
                Columna("Total", "total", 11, "moneda"), Columna("Saldo", "saldo", 10, "moneda"),
                Columna("Estado", "estado", 10, "estado")]
    notas = ["Las ventas anuladas se muestran con total 0 y no suman en los totales."]
    return columnas, filas, _totales(filas, "descuento", "total", "saldo"), notas


def _ventas_productos(db, desde, hasta, categoria_id=None, **_):
    filas = []
    for p in ventas.mas_vendidos(db, desde, hasta, limite=None, categoria_id=categoria_id):
        utilidad = p["total"] - p["costo"]
        filas.append({"codigo": p["codigo"], "nombre": p["nombre"], "categoria": p["categoria"] or "",
                      "unidad": p["unidad"], "cantidad": p["cantidad"], "ventas": p["ventas"], "total": p["total"],
                      "costo": p["costo"], "utilidad": utilidad, "margen": margen(p["total"], p["costo"])})
    columnas = [Columna("Código", "codigo", 9), Columna("Producto", "nombre", 30), Columna("Categoría", "categoria", 14),
                Columna("Unid.", "unidad", 6, alinear="centro"), Columna("Cantidad", "cantidad", 9, "cantidad"),
                Columna("Ventas", "ventas", 7, "entero"), Columna("Importe", "total", 11, "moneda"),
                Columna("Costo", "costo", 11, "moneda"), Columna("Utilidad", "utilidad", 11, "moneda"),
                Columna("Margen", "margen", 8, "porcentaje")]
    totales = _totales(filas, "total", "costo", "utilidad")
    totales["margen"] = margen(totales["total"], totales["costo"])
    return columnas, filas, totales, []


def _ventas_categorias(db, desde, hasta, **_):
    grupos = {}
    for p in ventas.mas_vendidos(db, desde, hasta, limite=None):
        g = grupos.setdefault(p["categoria"] or "Sin categoría", {"total": 0.0, "costo": 0.0, "productos": 0})
        g["total"] += p["total"]
        g["costo"] += p["costo"]
        g["productos"] += 1
    total = sum(g["total"] for g in grupos.values()) or 1
    filas = [{"categoria": nombre, "productos": g["productos"], "total": g["total"], "costo": g["costo"],
              "utilidad": g["total"] - g["costo"], "margen": margen(g["total"], g["costo"]),
              "participacion": g["total"] / total * 100}
             for nombre, g in sorted(grupos.items(), key=lambda x: -x[1]["total"])]
    columnas = [Columna("Categoría", "categoria", 26), Columna("Productos", "productos", 9, "entero"),
                Columna("Importe", "total", 12, "moneda"), Columna("Costo", "costo", 12, "moneda"),
                Columna("Utilidad", "utilidad", 12, "moneda"), Columna("Margen", "margen", 9, "porcentaje"),
                Columna("Participación", "participacion", 11, "porcentaje")]
    totales = _totales(filas, "total", "costo", "utilidad", "participacion")
    totales["margen"] = margen(totales["total"], totales["costo"])
    return columnas, filas, totales, []


def _ventas_vendedor(db, desde, hasta, **_):
    filas = db._consultar(
        "SELECT COALESCE(v.usuario, '—') AS usuario, u.nombre, COUNT(*) AS n, SUM(v.total) AS total, "
        "SUM(v.descuento) AS descuento, SUM(v.saldo) AS credito FROM ventas v LEFT JOIN usuarios u ON "
        "u.usuario = v.usuario WHERE v.estado = 'emitida' AND substr(v.fecha, 1, 10) BETWEEN ? AND ? "
        "GROUP BY v.usuario ORDER BY total DESC", (str(desde), str(hasta)))
    for f in filas:
        f["promedio"] = f["total"] / f["n"] if f["n"] else 0
        f["nombre"] = f["nombre"] or ""
    columnas = [Columna("Usuario", "usuario", 12), Columna("Nombre", "nombre", 24), Columna("Ventas", "n", 8, "entero"),
                Columna("Total", "total", 12, "moneda"), Columna("Ticket promedio", "promedio", 12, "moneda"),
                Columna("Descuentos", "descuento", 11, "moneda"), Columna("Al crédito", "credito", 11, "moneda")]
    return columnas, filas, _totales(filas, "n", "total", "descuento", "credito"), []


def _utilidad(db, desde, hasta, **_):
    datos = ventas.por_dia(db, desde, hasta)
    filas = []
    for dia in rango_fechas(desde, hasta):
        total, utilidad, n = datos.get(str(dia), (0.0, 0.0, 0))
        if not n:
            continue
        filas.append({"fecha": dia, "n": n, "total": total, "costo": total - utilidad, "utilidad": utilidad,
                      "margen": margen(total, total - utilidad)})
    columnas = [Columna("Fecha", "fecha", 11, "fecha"), Columna("Ventas", "n", 8, "entero"),
                Columna("Importe", "total", 13, "moneda"), Columna("Costo de lo vendido", "costo", 14, "moneda"),
                Columna("Utilidad bruta", "utilidad", 13, "moneda"), Columna("Margen", "margen", 9, "porcentaje")]
    totales = _totales(filas, "n", "total", "costo", "utilidad")
    totales["margen"] = margen(totales["total"], totales["costo"])
    notas = ["Utilidad bruta = ventas − costo promedio de lo vendido. No descuenta gastos del negocio."]
    return columnas, filas, totales, notas


# ── Inventario ──

def _inventario(db, desde, hasta, almacen_id=None, categoria_id=None, **_):
    filas = [{"codigo": p["codigo"], "nombre": p["nombre"], "categoria": p["categoria"] or "", "unidad": p["unidad"],
              "ubicacion": p["ubicacion"] or "", "stock": p["stock"], "costo": p["costo"], "valor_costo": p["valor_costo"],
              "precio": p["precio"], "valor_venta": p["valor_venta"]}
             for p in inventario.valorizado(db, almacen_id, categoria_id)]
    columnas = [Columna("Código", "codigo", 9), Columna("Producto", "nombre", 30), Columna("Categoría", "categoria", 14),
                Columna("Unid.", "unidad", 6, alinear="centro"), Columna("Ubicación", "ubicacion", 9),
                Columna("Stock", "stock", 9, "cantidad"), Columna("Costo prom.", "costo", 10, "moneda"),
                Columna("Valor a costo", "valor_costo", 12, "moneda"), Columna("Precio", "precio", 10, "moneda"),
                Columna("Valor a precio", "valor_venta", 12, "moneda")]
    return columnas, filas, _totales(filas, "valor_costo", "valor_venta"), []


def _stock_bajo(db, desde, hasta, almacen_id=None, **_):
    filas = []
    for p in db.stock_bajo(almacen_id):
        objetivo = p["stock_max"] or max(p["stock_min"] * 2, 1)
        sugerido = max(0.0, objetivo - p["stock"])
        filas.append({"codigo": p["codigo"], "nombre": p["nombre"], "categoria": p["categoria"] or "",
                      "unidad": p["unidad"], "stock": p["stock"], "minimo": p["stock_min"], "maximo": p["stock_max"],
                      "sugerido": sugerido, "costo": p["costo"], "inversion": sugerido * p["costo"],
                      "estado": "Agotado" if p["stock"] <= 0 else "Bajo mínimo",
                      "_color": "#DC2626" if p["stock"] <= 0 else "#D97706"})
    columnas = [Columna("Código", "codigo", 9), Columna("Producto", "nombre", 30), Columna("Categoría", "categoria", 14),
                Columna("Unid.", "unidad", 6, alinear="centro"), Columna("Stock", "stock", 8, "cantidad"),
                Columna("Mínimo", "minimo", 8, "cantidad"), Columna("Máximo", "maximo", 8, "cantidad"),
                Columna("A comprar", "sugerido", 9, "cantidad"), Columna("Inversión aprox.", "inversion", 12, "moneda"),
                Columna("Estado", "estado", 11, "estado")]
    notas = ["Cantidad a comprar: hasta el stock máximo (o el doble del mínimo si no tiene máximo)."]
    return columnas, filas, _totales(filas, "inversion"), notas


def _vencimientos(db, desde, hasta, almacen_id=None, dias=30, **_):
    filas = []
    for l in inventario.por_vencer(db, dias, almacen_id):
        vencido = l["dias"] < 0
        filas.append({"codigo": l["codigo"], "producto": l["producto"], "lote": l["lote"], "almacen": l["almacen"],
                      "vence": fecha_desde(l["vence"]), "dias": l["dias"], "cantidad": l["cantidad"],
                      "estado": "Vencido" if vencido else "Por vencer",
                      "_color": "#DC2626" if vencido else "#D97706"})
    columnas = [Columna("Código", "codigo", 9), Columna("Producto", "producto", 30), Columna("Lote", "lote", 12),
                Columna("Almacén", "almacen", 14), Columna("Vence", "vence", 10, "fecha"),
                Columna("Días", "dias", 7, "entero"), Columna("Cantidad", "cantidad", 9, "cantidad"),
                Columna("Estado", "estado", 11, "estado")]
    return columnas, filas, None, [f"Lotes que vencen en los próximos {dias} días o ya vencidos."]


def _kardex(db, desde, hasta, almacen_id=None, producto_id=None, **_):
    filas = []
    for m in inventario.kardex(db, producto_id=producto_id, almacen_id=almacen_id, desde=desde, hasta=hasta):
        filas.append({"fecha": m["fecha"], "codigo": m["codigo"], "producto": m["producto"],
                      "tipo": config.MOVIMIENTOS.get(m["tipo"], (m["tipo"],))[0], "documento": m["documento"] or "",
                      "lote": m["lote"] or "", "almacen": m["almacen"],
                      "entrada": m["cantidad"] if m["cantidad"] > 0 else None,
                      "salida": -m["cantidad"] if m["cantidad"] < 0 else None, "saldo": m["saldo"],
                      "costo": m["costo"], "valor": abs(m["cantidad"]) * m["costo"], "usuario": m["usuario"] or ""})
    columnas = [Columna("Fecha", "fecha", 13, "fechahora"), Columna("Código", "codigo", 8),
                Columna("Producto", "producto", 24), Columna("Movimiento", "tipo", 14),
                Columna("Documento", "documento", 13), Columna("Lote", "lote", 8), Columna("Almacén", "almacen", 11),
                Columna("Entrada", "entrada", 8, "cantidad"), Columna("Salida", "salida", 8, "cantidad"),
                Columna("Saldo", "saldo", 8, "cantidad"), Columna("Costo unit.", "costo", 9, "moneda"),
                Columna("Valor", "valor", 10, "moneda"), Columna("Usuario", "usuario", 9)]
    return columnas, filas, None, ["Saldo: stock del almacén después de cada movimiento."]


def _sin_movimiento(db, desde, hasta, almacen_id=None, categoria_id=None, **_):
    vendidos = {p["producto_id"] for p in ventas.mas_vendidos(db, desde, hasta, limite=None)}
    filas = []
    for p in inventario.valorizado(db, almacen_id, categoria_id):
        if p["id"] in vendidos or p["stock"] <= 0:
            continue
        ultima = db._valor("SELECT MAX(v.fecha) FROM venta_items i JOIN ventas v ON v.id = i.venta_id WHERE "
                           "i.producto_id = ? AND v.estado = 'emitida'", (p["id"],))
        filas.append({"codigo": p["codigo"], "nombre": p["nombre"], "categoria": p["categoria"] or "",
                      "stock": p["stock"], "valor_costo": p["valor_costo"],
                      "ultima": fh_desde(ultima) if ultima else None})
    filas.sort(key=lambda f: -f["valor_costo"])
    columnas = [Columna("Código", "codigo", 9), Columna("Producto", "nombre", 32), Columna("Categoría", "categoria", 15),
                Columna("Stock", "stock", 9, "cantidad"), Columna("Valor inmovilizado", "valor_costo", 14, "moneda"),
                Columna("Última venta", "ultima", 13, "fechahora")]
    return columnas, filas, _totales(filas, "valor_costo"), ["Mercadería con stock que no se vendió en el período."]


# ── Compras, cuentas y caja ──

def _compras(db, desde, hasta, **_):
    filas = []
    for c in reversed(compras.listar(db, desde, hasta)):
        anulada = c["estado"] == "anulada"
        filas.append({"fecha": fecha_desde(c["fecha"]), "documento": c["documento"], "proveedor": c["proveedor"] or "—",
                      "almacen": c["almacen"], "items": c["items"], "total": 0 if anulada else c["total"],
                      "pagado": 0 if anulada else c["pagado"], "saldo": c["saldo"],
                      "estado": "Anulada" if anulada else "Registrada", "_color": "#DC2626" if anulada else "#16A34A"})
    columnas = [Columna("Fecha", "fecha", 10, "fecha"), Columna("Documento", "documento", 18),
                Columna("Proveedor", "proveedor", 28), Columna("Almacén", "almacen", 13),
                Columna("Ítems", "items", 6, "entero"), Columna("Total", "total", 11, "moneda"),
                Columna("Pagado", "pagado", 11, "moneda"), Columna("Saldo", "saldo", 11, "moneda"),
                Columna("Estado", "estado", 10, "estado")]
    return columnas, filas, _totales(filas, "total", "pagado", "saldo"), []


def _por_cobrar(db, desde, hasta, **_):
    hoy_ = hoy()
    filas = [{"fecha": v["fecha"], "documento": v["documento"], "cliente": v["cliente"],
              "doc_cliente": v["cliente_doc"] or "", "total": v["total"], "pagado": v["pagado"], "saldo": v["saldo"],
              "dias": (hoy_ - fecha_desde(v["fecha"])).days} for v in ventas.por_cobrar(db)]
    columnas = [Columna("Fecha", "fecha", 13, "fechahora"), Columna("Comprobante", "documento", 13),
                Columna("Cliente", "cliente", 28), Columna("Documento", "doc_cliente", 11),
                Columna("Total", "total", 11, "moneda"), Columna("Pagado", "pagado", 11, "moneda"),
                Columna("Saldo", "saldo", 11, "moneda"), Columna("Días", "dias", 7, "entero")]
    return columnas, filas, _totales(filas, "total", "pagado", "saldo"), []


def _por_pagar(db, desde, hasta, **_):
    hoy_ = hoy()
    filas = [{"fecha": fecha_desde(c["fecha"]), "documento": c["documento"], "proveedor": c["proveedor"] or "—",
              "ruc": c["proveedor_ruc"] or "", "total": c["total"], "pagado": c["pagado"], "saldo": c["saldo"],
              "dias": (hoy_ - fecha_desde(c["fecha"])).days} for c in compras.por_pagar(db)]
    columnas = [Columna("Fecha", "fecha", 10, "fecha"), Columna("Documento", "documento", 18),
                Columna("Proveedor", "proveedor", 28), Columna("RUC", "ruc", 12),
                Columna("Total", "total", 11, "moneda"), Columna("Pagado", "pagado", 11, "moneda"),
                Columna("Saldo", "saldo", 11, "moneda"), Columna("Días", "dias", 7, "entero")]
    return columnas, filas, _totales(filas, "total", "pagado", "saldo"), []


def _caja(db, desde, hasta, **_):
    filas = []
    for c in reversed(ventas.cajas(db, desde, hasta, limite=1000)):
        diferencia = c["diferencia"]
        filas.append({"id": c["id"], "abierta": c["abierta"], "usuario": c["usuario"], "cerrada": c["cerrada"],
                      "cerrada_por": c["cerrada_por"] or "", "inicial": c["monto_inicial"], "ventas": c["ventas"],
                      "esperado": c["esperado"], "contado": c["contado"], "diferencia": diferencia,
                      "estado": "Abierta" if c["estado"] == "abierta" else "Cuadrada" if not diferencia else
                      "Sobrante" if diferencia > 0 else "Faltante",
                      "_color": "#2563EB" if c["estado"] == "abierta" else "#16A34A" if not diferencia else
                      "#D97706" if diferencia > 0 else "#DC2626"})
    columnas = [Columna("N.°", "id", 5, "entero"), Columna("Apertura", "abierta", 13, "fechahora"),
                Columna("Abrió", "usuario", 10), Columna("Cierre", "cerrada", 13, "fechahora"),
                Columna("Cerró", "cerrada_por", 10), Columna("Inicial", "inicial", 10, "moneda"),
                Columna("Ventas", "ventas", 11, "moneda"), Columna("Esperado", "esperado", 11, "moneda"),
                Columna("Contado", "contado", 11, "moneda"), Columna("Diferencia", "diferencia", 10, "moneda"),
                Columna("Estado", "estado", 10, "estado")]
    return columnas, filas, _totales(filas, "ventas", "diferencia"), []


def rango_rapido(clave, hoy_: date):
    """Atajos de período para los filtros."""
    from .utils import inicio_mes, inicio_semana
    if clave == "hoy":
        return hoy_, hoy_
    if clave == "ayer":
        return hoy_ - timedelta(days=1), hoy_ - timedelta(days=1)
    if clave == "7dias":
        return hoy_ - timedelta(days=6), hoy_
    if clave == "semana":
        return inicio_semana(hoy_), hoy_
    if clave == "mes":
        return inicio_mes(hoy_), hoy_
    if clave == "mes_pasado":
        fin = inicio_mes(hoy_) - timedelta(days=1)
        return inicio_mes(fin), fin
    if clave == "30dias":
        return hoy_ - timedelta(days=29), hoy_
    if clave == "anio":
        return hoy_.replace(month=1, day=1), hoy_
    raise ValueError(clave)


RANGOS = [("hoy", "Hoy"), ("ayer", "Ayer"), ("7dias", "7 días"), ("semana", "Esta semana"), ("mes", "Este mes"),
          ("mes_pasado", "Mes pasado"), ("30dias", "30 días"), ("anio", "Este año")]
