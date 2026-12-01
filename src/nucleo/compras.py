"""Compras a proveedores: ingreso de mercadería al kardex, costo promedio, lotes y cuentas por pagar.

El costo que entra al kardex se lleva a la misma base que los precios de venta: si los precios incluyen el
impuesto, el costo también (así la utilidad compara lo mismo); si no, el costo va sin impuesto.
"""

from . import config, inventario
from .basedatos import NoPermitido
from .utils import ahora, fh_texto, hoy, redondear

EPS = 0.004


def costo_base(costo_documento, factor, gravado, tasa, incluye_documento, precios_incluyen):
    """Costo por unidad base que entra al kardex."""
    unitario = float(costo_documento) / float(factor or 1)
    if not gravado or tasa <= 0:
        return unitario
    con_impuesto = unitario if incluye_documento else unitario * (1 + tasa)
    sin_impuesto = unitario / (1 + tasa) if incluye_documento else unitario
    return con_impuesto if precios_incluyen else sin_impuesto


def calcular(items, pct=18.0, incluye=True):
    """Totales del documento. `items`: [{"cantidad", "costo", "impuesto"}] (costo tal como figura)."""
    tasa = float(pct or 0) / 100
    importes = [redondear(float(i["cantidad"]) * float(i["costo"])) for i in items]
    afecto = sum(imp for imp, i in zip(importes, items) if (i.get("impuesto") or "gravado") == "gravado")
    exonerado = redondear(sum(importes) - afecto)
    if tasa <= 0:
        return {"importes": importes, "gravado": 0.0, "exonerado": redondear(sum(importes)), "impuesto": 0.0,
                "total": redondear(sum(importes))}
    if incluye:
        gravado = redondear(afecto / (1 + tasa))
        impuesto = redondear(afecto - gravado)
        total = redondear(sum(importes))
    else:
        gravado = redondear(afecto)
        impuesto = redondear(afecto * tasa)
        total = redondear(sum(importes) + impuesto)
    return {"importes": importes, "gravado": gravado, "exonerado": exonerado, "impuesto": impuesto, "total": total}


def registrar_compra(db, proveedor_id, items, tipo_doc="factura", num_doc="", fecha=None, almacen_id=1,
                     incluye_impuesto=True, pagos=None, usuario=None, notas="", caja_id=None, ajustes=None):
    """Registra la compra y devuelve su id.

    items: [{"producto_id", "cantidad", "costo", "factor", "unidad", "lote", "vence"}] (costo por la unidad comprada)
    pagos: [{"metodo", "monto", "referencia"}]; el efectivo con `caja_id` sale de esa caja.
    """
    ajustes = ajustes or db.ajustes()
    if not items:
        raise ValueError("Agrega al menos un producto")
    tasa = float(ajustes.get("impuesto_pct") or 0) / 100
    precios_incluyen = bool(ajustes.get("precios_incluyen_impuesto"))
    productos = {}
    for item in items:
        producto = db.producto(item["producto_id"])
        if not producto:
            raise ValueError("Un producto de la compra ya no existe")
        if float(item["cantidad"]) <= 0 or float(item["costo"]) < 0:
            raise ValueError(f"Revisa la cantidad y el costo de «{producto['nombre']}»")
        if producto["lotes"] and not (item.get("lote") or "").strip():
            raise ValueError(f"Indica el lote de «{producto['nombre']}»")
        productos[item["producto_id"]] = producto
    totales = calcular([{**i, "impuesto": productos[i["producto_id"]]["impuesto"]} for i in items],
                       ajustes.get("impuesto_pct"), incluye_impuesto)
    total = totales["total"]
    pagos = [p for p in pagos or [] if float(p.get("monto") or 0) > 0 and p.get("metodo") != "credito"]
    pagado = redondear(sum(float(p["monto"]) for p in pagos))
    if pagado > total + EPS:
        raise ValueError("Lo pagado supera el total de la compra")
    fecha = str(fecha or hoy())
    momento = fh_texto(ahora())
    documento = f"{config.DOCUMENTOS_COMPRA.get(tipo_doc, 'Doc.')} {num_doc}".strip()
    with db.transaccion() as con:
        compra_id = con.execute(
            "INSERT INTO compras (proveedor_id, tipo_doc, num_doc, fecha, almacen_id, usuario, gravado, exonerado, "
            "impuesto, total, pagado, saldo, notas, creado) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (proveedor_id, tipo_doc, (num_doc or "").strip(), fecha, almacen_id, usuario, totales["gravado"],
             totales["exonerado"], totales["impuesto"], total, pagado, redondear(total - pagado), notas or "",
             momento)).lastrowid
        for item, importe in zip(items, totales["importes"]):
            producto = productos[item["producto_id"]]
            factor = float(item.get("factor") or 1)
            base = costo_base(item["costo"], factor, producto["impuesto"] == "gravado", tasa, incluye_impuesto,
                              precios_incluyen)
            lote = (item.get("lote") or "").strip() if producto["lotes"] else ""
            vence = item.get("vence") if producto["lotes"] else None
            con.execute("INSERT INTO compra_items (compra_id, producto_id, unidad, factor, cantidad, costo, total, "
                        "costo_base, lote, vence) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (compra_id, producto["id"], item.get("unidad") or producto["unidad"], factor,
                         float(item["cantidad"]), float(item["costo"]), importe, redondear(base, 6), lote,
                         str(vence) if vence else None))
            inventario.mover(con, producto["id"], almacen_id, float(item["cantidad"]) * factor, "compra", costo=base,
                             documento=documento, origen="compra", origen_id=compra_id, lote=lote, vence=vence,
                             usuario=usuario, fecha=momento)
        for p in pagos:
            con.execute("INSERT INTO compra_pagos (compra_id, fecha, metodo, monto, referencia, caja_id, usuario) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?)", (compra_id, momento, p["metodo"], redondear(p["monto"]),
                                                         p.get("referencia") or "",
                                                         caja_id if p["metodo"] == "efectivo" else None, usuario))
    return compra_id


def anular_compra(db, compra_id, usuario, motivo):
    """Saca del stock lo que entró (si ya se vendió, no se puede) y anula los pagos registrados."""
    if len((motivo or "").strip()) < 5:
        raise ValueError("Escribe el motivo de la anulación")
    compra = obtener(db, compra_id)
    if not compra:
        raise ValueError("La compra no existe")
    if compra["estado"] == "anulada":
        raise NoPermitido("La compra ya está anulada")
    momento = fh_texto(ahora())
    with db.transaccion() as con:
        for item in compra["items"]:
            inventario.mover(con, item["producto_id"], compra["almacen_id"], -item["cantidad"] * item["factor"],
                             "anulacion_compra", costo=item["costo_base"], documento=compra["documento"],
                             origen="compra", origen_id=compra_id, lote=item["lote"], vence=item["vence"],
                             lote_exacto=True, usuario=usuario, detalle=motivo, fecha=momento)
        con.execute("UPDATE compra_pagos SET anulado = 1 WHERE compra_id = ?", (compra_id,))
        con.execute("UPDATE compras SET estado = 'anulada', anulada = ?, anulada_por = ?, motivo_anulacion = ?, "
                    "saldo = 0 WHERE id = ?", (momento, usuario, motivo.strip(), compra_id))


def pagar(db, compra_id, monto, metodo, usuario=None, caja_id=None, referencia=""):
    monto = redondear(monto)
    if monto <= 0:
        raise ValueError("El monto debe ser mayor que cero")
    compra = db._uno("SELECT * FROM compras WHERE id = ?", (compra_id,))
    if not compra or compra["estado"] != "registrada":
        raise NoPermitido("La compra no está vigente")
    if monto > compra["saldo"] + EPS:
        raise ValueError(f"El pago supera el saldo ({compra['saldo']:,.2f})")
    with db.transaccion() as con:
        con.execute("INSERT INTO compra_pagos (compra_id, fecha, metodo, monto, referencia, caja_id, usuario) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)", (compra_id, fh_texto(ahora()), metodo, monto, referencia or "",
                                                     caja_id if metodo == "efectivo" else None, usuario))
        con.execute("UPDATE compras SET pagado = pagado + ?, saldo = MAX(0, saldo - ?) WHERE id = ?",
                    (monto, monto, compra_id))


# ── Consultas ──

_SELECT = ("SELECT c.*, pv.nombre AS proveedor, pv.ruc AS proveedor_ruc, a.nombre AS almacen, "
           "(SELECT COUNT(*) FROM compra_items i WHERE i.compra_id = c.id) AS items FROM compras c "
           "LEFT JOIN proveedores pv ON pv.id = c.proveedor_id JOIN almacenes a ON a.id = c.almacen_id ")


def _con_documento(fila):
    fila["documento"] = f"{config.DOCUMENTOS_COMPRA.get(fila['tipo_doc'], 'Doc.')} {fila['num_doc']}".strip()
    return fila


def listar(db, desde=None, hasta=None, proveedor_id=None, estado=None, con_saldo=False, limite=None):
    sql, parametros = _SELECT + "WHERE 1 = 1 ", []
    if desde and hasta:
        sql += "AND c.fecha BETWEEN ? AND ? "
        parametros += [str(desde), str(hasta)]
    if proveedor_id:
        sql += "AND c.proveedor_id = ? "
        parametros.append(proveedor_id)
    if estado:
        sql += "AND c.estado = ? "
        parametros.append(estado)
    if con_saldo:
        sql += "AND c.estado = 'registrada' AND c.saldo > 0.004 "
    sql += "ORDER BY c.fecha DESC, c.id DESC"
    if limite:
        sql += f" LIMIT {int(limite)}"
    return [_con_documento(f) for f in db._consultar(sql, parametros)]


def obtener(db, compra_id):
    compra = db._uno(_SELECT + "WHERE c.id = ?", (compra_id,))
    if not compra:
        return None
    _con_documento(compra)
    compra["items"] = db._consultar("SELECT i.*, p.nombre, p.codigo FROM compra_items i JOIN productos p ON "
                                    "p.id = i.producto_id WHERE i.compra_id = ? ORDER BY i.id", (compra_id,))
    compra["pagos"] = db._consultar("SELECT * FROM compra_pagos WHERE compra_id = ? ORDER BY id", (compra_id,))
    return compra


def resumen(db, desde, hasta):
    fila = db._uno("SELECT COUNT(*) AS n, COALESCE(SUM(total), 0) AS total, COALESCE(SUM(saldo), 0) AS saldo "
                   "FROM compras WHERE estado = 'registrada' AND fecha BETWEEN ? AND ?", (str(desde), str(hasta)))
    fila["por_pagar"] = db._valor("SELECT COALESCE(SUM(saldo), 0) FROM compras WHERE estado = 'registrada'") or 0.0
    return fila


def por_pagar(db):
    return [_con_documento(f) for f in db._consultar(
        _SELECT + "WHERE c.estado = 'registrada' AND c.saldo > 0.004 ORDER BY c.fecha, c.id")]


def ultimo_costo(db, producto_id):
    """El último costo de compra del producto (por la unidad en que se compró), para sugerirlo."""
    return db._uno("SELECT i.costo, i.factor, i.unidad, c.fecha FROM compra_items i JOIN compras c ON "
                   "c.id = i.compra_id WHERE i.producto_id = ? AND c.estado = 'registrada' ORDER BY c.id DESC LIMIT 1",
                   (producto_id,))
