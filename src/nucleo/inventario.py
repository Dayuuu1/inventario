"""Motor del inventario: cada cambio de stock es un movimiento del kardex.

- Costo promedio ponderado (permanente, como lo pide el kardex valorizado): cada entrada con costo recalcula el
  promedio; las salidas salen al promedio vigente y no lo cambian.
- Lotes y vencimientos (productos con `lotes`): las entradas indican lote y vencimiento; las salidas descuentan
  primero lo que vence antes (FEFO) y dejan un movimiento por lote, para saber qué lote se vendió.
- Las funciones con `con` trabajan dentro de una transacción abierta (db.transaccion()); las demás abren la suya.
"""

import json
import sqlite3

from . import config
from .basedatos import DatoDuplicado, NoPermitido
from .utils import ahora, cantidad as fmt_cantidad, fecha_desde, fh_texto, hoy, redondear

EPS = 1e-9


class StockInsuficiente(ValueError):
    def __init__(self, producto, disponible, pedido):
        self.producto, self.disponible, self.pedido = producto, disponible, pedido
        super().__init__(f"Stock insuficiente de «{producto['nombre']}»: hay {fmt_cantidad(max(0, disponible))} "
                         f"{producto['unidad']} y se necesitan {fmt_cantidad(pedido)}")


# ── Lecturas dentro de una transacción ──

def _producto(con, producto_id):
    fila = con.execute("SELECT id, codigo, nombre, unidad, tipo, costo, lotes, activo FROM productos WHERE id = ?",
                       (producto_id,)).fetchone()
    if not fila:
        raise ValueError(f"El producto {producto_id} no existe")
    return dict(fila)


def _stock(con, producto_id, almacen_id):
    fila = con.execute("SELECT cantidad FROM stock WHERE producto_id = ? AND almacen_id = ?",
                       (producto_id, almacen_id)).fetchone()
    return fila[0] if fila else 0.0


def _stock_total(con, producto_id):
    return con.execute("SELECT COALESCE(SUM(cantidad), 0) FROM stock WHERE producto_id = ?",
                       (producto_id,)).fetchone()[0]


def disponible(con, producto_id, almacen_id):
    return _stock(con, producto_id, almacen_id)


def _consumir_lotes(con, producto_id, almacen_id, necesito, lote=None):
    """Descuenta `necesito` de los lotes (FEFO, o del lote indicado). Lo que falte sale «sin lote»."""
    sql = "SELECT id, lote, vence, cantidad FROM lotes WHERE producto_id = ? AND almacen_id = ? AND cantidad > 0 "
    parametros = [producto_id, almacen_id]
    if lote:
        sql += "AND lote = ? "
        parametros.append(lote)
    partes = []
    for fila in con.execute(sql + "ORDER BY vence IS NULL, vence, id", parametros).fetchall():
        if necesito <= EPS:
            break
        toma = min(fila["cantidad"], necesito)
        con.execute("UPDATE lotes SET cantidad = cantidad - ? WHERE id = ?", (toma, fila["id"]))
        partes.append((fila["lote"], fila["vence"], -toma))
        necesito -= toma
    if necesito > EPS:
        partes.append(("", None, -necesito))
    return partes


def _entrar_lote(con, producto_id, almacen_id, lote, vence, cantidad):
    con.execute("INSERT INTO lotes (producto_id, almacen_id, lote, vence, cantidad, creado) VALUES (?, ?, ?, ?, ?, ?) "
                "ON CONFLICT (producto_id, almacen_id, lote) DO UPDATE SET cantidad = cantidad + excluded.cantidad, "
                "vence = COALESCE(excluded.vence, vence)",
                (producto_id, almacen_id, lote, str(vence) if vence else None, cantidad, fh_texto(ahora())))


def _sacar_lote(con, producto_id, almacen_id, lote, cantidad):
    """Quita una cantidad exacta de un lote (anulación de compra). Devuelve lo que no se pudo quitar."""
    fila = con.execute("SELECT id, cantidad FROM lotes WHERE producto_id = ? AND almacen_id = ? AND lote = ?",
                       (producto_id, almacen_id, lote)).fetchone()
    if not fila:
        return cantidad
    toma = min(max(0.0, fila["cantidad"]), cantidad)
    con.execute("UPDATE lotes SET cantidad = cantidad - ? WHERE id = ?", (toma, fila["id"]))
    return cantidad - toma


# ── El movimiento ──

def mover(con, producto_id, almacen_id, cantidad, tipo, costo=None, documento="", origen="", origen_id=None,
          lote=None, vence=None, usuario=None, detalle="", fecha=None, permitir_negativo=False, lote_exacto=False):
    """Registra un movimiento (cantidad > 0 entra, < 0 sale) y actualiza stock, lotes y costo promedio.

    Devuelve las partes creadas: [{"id", "lote", "vence", "cantidad", "costo"}] (una por lote en las salidas).
    Los servicios no mueven stock (devuelve [])."""
    if tipo not in config.MOVIMIENTOS:
        raise ValueError(f"Tipo de movimiento desconocido: {tipo}")
    producto = _producto(con, producto_id)
    cantidad = redondear(cantidad, 6)
    if producto["tipo"] in ("servicio", "modelo") or abs(cantidad) <= EPS:   # sin stock propio
        return []
    fecha = fecha or fh_texto(ahora())
    lote = (lote or "").strip()
    if cantidad > 0:
        if producto["lotes"] and lote:
            _entrar_lote(con, producto_id, almacen_id, lote, vence, cantidad)
        partes = [(lote if producto["lotes"] else "", vence if producto["lotes"] else None, cantidad)]
    else:
        actual = _stock(con, producto_id, almacen_id)
        if not permitir_negativo and actual + cantidad < -EPS:
            raise StockInsuficiente(producto, actual, -cantidad)
        if producto["lotes"] and lote_exacto and lote:
            faltante = _sacar_lote(con, producto_id, almacen_id, lote, -cantidad)
            partes = [(lote, vence, cantidad + faltante)] + ([("", None, -faltante)] if faltante > EPS else [])
        elif producto["lotes"]:
            partes = _consumir_lotes(con, producto_id, almacen_id, -cantidad, lote or None)
        else:
            partes = [("", None, cantidad)]
    creadas = []
    for lote_parte, vence_parte, cant in partes:
        if abs(cant) <= EPS:
            continue
        promedio = con.execute("SELECT costo FROM productos WHERE id = ?", (producto_id,)).fetchone()[0] or 0.0
        total = _stock_total(con, producto_id)
        saldo = _stock(con, producto_id, almacen_id)
        if cant > 0:
            unitario = promedio if costo is None else max(0.0, float(costo))
            nuevo = unitario if total <= EPS else (total * promedio + cant * unitario) / (total + cant)
        elif tipo == "anulacion_compra" and costo is not None:
            unitario = max(0.0, float(costo))           # sale al costo con que entró
            resto = total + cant
            nuevo = (total * promedio + cant * unitario) / resto if resto > EPS else promedio
            if nuevo < 0:
                nuevo = promedio
        else:
            unitario, nuevo = promedio, promedio
        con.execute("INSERT INTO stock (producto_id, almacen_id, cantidad) VALUES (?, ?, ?) ON CONFLICT "
                    "(producto_id, almacen_id) DO UPDATE SET cantidad = cantidad + excluded.cantidad",
                    (producto_id, almacen_id, cant))
        con.execute("UPDATE productos SET costo = ? WHERE id = ?", (redondear(nuevo, 6), producto_id))
        movimiento_id = con.execute(
            "INSERT INTO movimientos (fecha, producto_id, almacen_id, tipo, cantidad, costo, saldo, saldo_total, "
            "costo_promedio, documento, origen, origen_id, lote, usuario, detalle) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (fecha, producto_id, almacen_id, tipo, cant, redondear(unitario, 6), redondear(saldo + cant, 6),
             redondear(total + cant, 6), redondear(nuevo, 6), documento or "", origen or "", origen_id,
             lote_parte or "", usuario, detalle or "")).lastrowid
        creadas.append({"id": movimiento_id, "lote": lote_parte or "", "vence": vence_parte, "cantidad": cant,
                        "costo": unitario})
    return creadas


# ── Productos ──

def crear_producto(db, datos, costo=0.0, stock_inicial=None, usuario=None, presentaciones=None, imagen=None):
    """Crea el producto con su costo inicial y, si se indica, su stock inicial (movimiento «inicial» del kardex).

    `stock_inicial`: [{"almacen_id", "cantidad", "lote", "vence"}]."""
    from .basedatos import CAMPOS_PRODUCTO
    campos = {k: datos.get(k) for k in CAMPOS_PRODUCTO if k in datos}
    if len((campos.get("nombre") or "").strip()) < 2:
        raise ValueError("Escribe el nombre del producto")
    campos.setdefault("codigo", db.siguiente_codigo())
    campos["costo"] = max(0.0, float(costo or 0))
    campos["creado"] = fh_texto(ahora())
    campos["imagen"] = imagen
    try:
        with db.transaccion() as con:
            producto_id = con.execute(f"INSERT INTO productos ({', '.join(campos)}) VALUES "
                                      f"({', '.join('?' * len(campos))})", list(campos.values())).lastrowid
            for p in presentaciones or []:
                con.execute("INSERT INTO presentaciones (producto_id, nombre, factor, precio, barras) VALUES "
                            "(?, ?, ?, ?, ?)", (producto_id, p["nombre"].strip(), float(p["factor"]),
                                                float(p.get("precio") or 0), p.get("barras") or ""))
            for s in stock_inicial or []:
                if (s.get("cantidad") or 0) > 0:
                    mover(con, producto_id, s.get("almacen_id") or 1, s["cantidad"], "inicial", costo=campos["costo"],
                          origen="producto", origen_id=producto_id, lote=s.get("lote"), vence=s.get("vence"),
                          usuario=usuario, detalle="Stock inicial")
    except sqlite3.IntegrityError as e:
        raise DatoDuplicado("Ya existe un producto con ese código") from e
    return producto_id


# ── Ajustes, traslados y conteos ──

def ajustar(db, producto_id, almacen_id, cantidad, motivo, usuario=None, costo=None, lote=None, vence=None,
            permitir_negativo=False):
    """Entrada (cantidad > 0) o salida (< 0) manual con su motivo."""
    if not (motivo or "").strip():
        raise ValueError("Indica el motivo del ajuste")
    tipo = "ajuste_entrada" if cantidad > 0 else "ajuste_salida"
    with db.transaccion() as con:
        return mover(con, producto_id, almacen_id, cantidad, tipo, costo=costo, origen="ajuste", lote=lote,
                     vence=vence, usuario=usuario, detalle=motivo.strip(), permitir_negativo=permitir_negativo)


def trasladar(db, origen_id, destino_id, items, usuario=None, notas=""):
    """Pasa mercadería de un almacén a otro. `items`: [(producto_id, cantidad)]. Devuelve el id del traslado."""
    if origen_id == destino_id:
        raise ValueError("El almacén de origen y el de destino deben ser distintos")
    items = [(p, float(c)) for p, c in items if c and float(c) > 0]
    if not items:
        raise ValueError("Agrega al menos un producto con cantidad")
    momento = fh_texto(ahora())
    with db.transaccion() as con:
        traslado_id = con.execute("INSERT INTO traslados (fecha, origen_id, destino_id, usuario, notas) VALUES "
                                  "(?, ?, ?, ?, ?)", (momento, origen_id, destino_id, usuario, notas or "")).lastrowid
        documento = f"TR-{traslado_id:05d}"
        for producto_id, cant in items:
            for parte in mover(con, producto_id, origen_id, -cant, "traslado_salida", documento=documento,
                               origen="traslado", origen_id=traslado_id, usuario=usuario, detalle=notas, fecha=momento):
                mover(con, producto_id, destino_id, -parte["cantidad"], "traslado_entrada", costo=parte["costo"],
                      documento=documento, origen="traslado", origen_id=traslado_id, lote=parte["lote"],
                      vence=parte["vence"], usuario=usuario, detalle=notas, fecha=momento)
    return traslado_id


def traslados(db, limite=200):
    return db._consultar("SELECT t.*, o.nombre AS origen, d.nombre AS destino, (SELECT COUNT(DISTINCT producto_id) "
                         "FROM movimientos m WHERE m.origen = 'traslado' AND m.origen_id = t.id) AS productos "
                         "FROM traslados t JOIN almacenes o ON o.id = t.origen_id JOIN almacenes d ON "
                         "d.id = t.destino_id ORDER BY t.id DESC LIMIT ?", (limite,))


def crear_conteo(db, almacen_id, usuario=None, categoria_id=None, notas=""):
    """Empieza una toma de inventario: fotografía el stock de cada producto del almacén."""
    if db._valor("SELECT 1 FROM conteos WHERE almacen_id = ? AND estado = 'abierto'", (almacen_id,)):
        raise NoPermitido("Ya hay una toma de inventario abierta en este almacén")
    productos = db.productos(activos=True, categoria_id=categoria_id, almacen_id=almacen_id, tipo="producto")
    if not productos:
        raise ValueError("No hay productos para contar")
    with db.transaccion() as con:
        conteo_id = con.execute("INSERT INTO conteos (fecha, almacen_id, usuario, notas) VALUES (?, ?, ?, ?)",
                                (fh_texto(ahora()), almacen_id, usuario, notas or "")).lastrowid
        con.executemany("INSERT INTO conteo_items (conteo_id, producto_id, sistema) VALUES (?, ?, ?)",
                        [(conteo_id, p["id"], p["stock"]) for p in productos])
    return conteo_id


def conteos(db, limite=100):
    return db._consultar(
        "SELECT c.*, a.nombre AS almacen, (SELECT COUNT(*) FROM conteo_items i WHERE i.conteo_id = c.id) AS items, "
        "(SELECT COUNT(*) FROM conteo_items i WHERE i.conteo_id = c.id AND i.contado IS NOT NULL) AS contados, "
        "(SELECT COUNT(*) FROM conteo_items i WHERE i.conteo_id = c.id AND i.contado IS NOT NULL AND "
        "ABS(i.contado - i.sistema) > 0.000001) AS diferencias FROM conteos c JOIN almacenes a ON a.id = c.almacen_id "
        "ORDER BY c.id DESC LIMIT ?", (limite,))


def conteo(db, conteo_id):
    cabecera = db._uno("SELECT c.*, a.nombre AS almacen FROM conteos c JOIN almacenes a ON a.id = c.almacen_id "
                       "WHERE c.id = ?", (conteo_id,))
    if not cabecera:
        return None
    cabecera["items"] = db._consultar(
        "SELECT i.*, p.codigo, p.barras, p.nombre, p.unidad, p.costo, p.ubicacion, c.nombre AS categoria, "
        "COALESCE((SELECT s.cantidad FROM stock s WHERE s.producto_id = p.id AND s.almacen_id = ?), 0) AS actual "
        "FROM conteo_items i JOIN productos p ON p.id = i.producto_id LEFT JOIN categorias c ON c.id = p.categoria_id "
        "WHERE i.conteo_id = ? ORDER BY p.nombre COLLATE NOCASE", (cabecera["almacen_id"], conteo_id))
    return cabecera


def guardar_conteo(db, conteo_id, contados):
    """`contados`: {producto_id: cantidad contada o None}."""
    with db.transaccion() as con:
        estado = con.execute("SELECT estado FROM conteos WHERE id = ?", (conteo_id,)).fetchone()
        if not estado or estado[0] != "abierto":
            raise NoPermitido("La toma de inventario ya no está abierta")
        con.executemany("UPDATE conteo_items SET contado = ? WHERE conteo_id = ? AND producto_id = ?",
                        [(None if v is None else float(v), conteo_id, p) for p, v in contados.items()])


def aplicar_conteo(db, conteo_id, usuario=None):
    """Lleva el stock de cada producto contado a lo que se contó (la diferencia queda en el kardex)."""
    datos = conteo(db, conteo_id)
    if not datos or datos["estado"] != "abierto":
        raise NoPermitido("La toma de inventario ya no está abierta")
    contados = [i for i in datos["items"] if i["contado"] is not None]
    if not contados:
        raise ValueError("Todavía no se contó ningún producto")
    documento = f"INV-{conteo_id:04d}"
    cambios = 0
    with db.transaccion() as con:
        for item in contados:
            diferencia = item["contado"] - _stock(con, item["producto_id"], datos["almacen_id"])
            if abs(diferencia) > EPS:
                mover(con, item["producto_id"], datos["almacen_id"], diferencia, "conteo", documento=documento,
                      origen="conteo", origen_id=conteo_id, usuario=usuario, detalle="Toma de inventario",
                      permitir_negativo=True)
                cambios += 1
        con.execute("UPDATE conteos SET estado = 'aplicado', aplicado = ? WHERE id = ?", (fh_texto(ahora()), conteo_id))
    return cambios


def descartar_conteo(db, conteo_id):
    db._ejecutar("UPDATE conteos SET estado = 'descartado' WHERE id = ? AND estado = 'abierto'", (conteo_id,))


# ── Consultas ──

def kardex(db, producto_id=None, almacen_id=None, desde=None, hasta=None, tipo=None, limite=None):
    sql = ("SELECT m.*, p.nombre AS producto, p.codigo, p.unidad, a.nombre AS almacen FROM movimientos m "
           "JOIN productos p ON p.id = m.producto_id JOIN almacenes a ON a.id = m.almacen_id WHERE 1 = 1 ")
    parametros = []
    if producto_id:
        sql += "AND m.producto_id = ? "
        parametros.append(producto_id)
    if almacen_id:
        sql += "AND m.almacen_id = ? "
        parametros.append(almacen_id)
    if desde and hasta:
        sql += "AND substr(m.fecha, 1, 10) BETWEEN ? AND ? "
        parametros += [str(desde), str(hasta)]
    if tipo:
        sql += "AND m.tipo = ? "
        parametros.append(tipo)
    sql += "ORDER BY m.id"
    if limite:
        sql = f"SELECT * FROM ({sql.replace('ORDER BY m.id', 'ORDER BY m.id DESC')} LIMIT {int(limite)}) ORDER BY id"
    return db._consultar(sql, parametros)


def valorizado(db, almacen_id=None, categoria_id=None):
    """Productos con stock y su valor a costo y a precio de venta."""
    filas = []
    for p in db.productos(activos=True, categoria_id=categoria_id, almacen_id=almacen_id, tipo="producto"):
        p["valor_costo"] = redondear(max(0.0, p["stock"]) * p["costo"])
        p["valor_venta"] = redondear(max(0.0, p["stock"]) * p["precio"])
        filas.append(p)
    return filas


def por_vencer(db, dias=30, almacen_id=None):
    """Lotes con stock que vencen dentro de `dias` (incluye los ya vencidos), con los días que les quedan."""
    hoy_ = hoy()
    filas = []
    for lote in db.lotes(almacen_id=almacen_id):
        if not lote["vence"]:
            continue
        restantes = (fecha_desde(lote["vence"]) - hoy_).days
        if restantes <= int(dias):
            lote["dias"] = restantes
            filas.append(lote)
    return filas


def resumen_inventario(db, almacen_id=None):
    filas = valorizado(db, almacen_id)
    return {
        "productos": len(filas),
        "con_stock": sum(1 for p in filas if p["stock"] > EPS),
        "agotados": sum(1 for p in filas if p["stock"] <= EPS),
        "bajo_minimo": sum(1 for p in filas if p["stock"] > EPS and p["stock_min"] and p["stock"] <= p["stock_min"]),
        "valor_costo": redondear(sum(p["valor_costo"] for p in filas)),
        "valor_venta": redondear(sum(p["valor_venta"] for p in filas)),
        "unidades": sum(max(0.0, p["stock"]) for p in filas),
    }


def lotes_de_movimientos(partes):
    """Lotes consumidos en una salida, para guardarlos con la venta (y devolverlos si se anula)."""
    datos = [[p["lote"], p["vence"], -p["cantidad"]] for p in partes if p["cantidad"] < 0]
    return json.dumps(datos) if any(d[0] for d in datos) else ""
