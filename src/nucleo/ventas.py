"""Ventas y caja.

- calcular(): totales del carrito con descuento por ítem y global, impuesto incluido o agregado al precio y el
  ICBPER de las bolsas de plástico (se suma aparte y no lleva descuento).
- registrar_venta(): en una sola transacción numera el comprobante, descuenta el stock (kardex, lotes FEFO),
  guarda el costo de lo vendido y los pagos. Lo que no se paga queda como saldo del cliente (venta al crédito).
- anular_venta(): devuelve el stock con el mismo costo y los mismos lotes, anula los pagos y, si el dinero ya
  salió de una caja cerrada, lo registra como egreso de la caja abierta.
- La caja: apertura con monto inicial, ingresos y egresos, y el cierre con arqueo (esperado vs contado).
- Platos con receta (restaurante): al venderlos se descuentan sus insumos del kardex (venta_insumos) y el costo de la
  venta es el de esos insumos; la anulación los devuelve. Un insumo puede quedar en negativo: no frena la venta.
- Con la facturación electrónica activa, las boletas y facturas se validan según SUNAT y entran a la cola de envío
  (tabla cpe, ver sunat.py); ya no se anulan aquí sino con nota de crédito o comunicación de baja.
"""

import json

from . import config, inventario, rubros
from .basedatos import NoPermitido
from .utils import ahora, documento_venta, fh_texto, redondear

EPS = 0.004


# ── Cálculo ──

def importe_item(item):
    return redondear(float(item["cantidad"]) * float(item["precio"]) - float(item.get("descuento") or 0))


def tasa_venta(ajustes):
    """Tasa del impuesto en las ventas: 0 con la exoneración de la Amazonía (Ley 27037), aunque el negocio tenga
    configurado el IGV para sus compras."""
    return 0.0 if ajustes.get("sunat_amazonia") else float(ajustes.get("impuesto_pct") or 0)


def icbper_linea(cantidad, factor, es_bolsa, monto):
    """ICBPER de una línea: monto por bolsa × bolsas (una presentación «paquete x 50» son 50 bolsas)."""
    return redondear(float(cantidad) * float(factor or 1) * float(monto or 0)) if es_bolsa else 0.0


def calcular(items, descuento=0.0, pct=18.0, incluye=True):
    """Totales de una venta. `items`: [{"cantidad", "precio", "descuento", "impuesto", "icbper"}]; «icbper» es el
    impuesto a las bolsas de la línea (icbper_linea), que se suma al total."""
    importes = [importe_item(i) for i in items]
    subtotal = redondear(sum(importes))
    descuento = min(max(0.0, redondear(descuento or 0)), max(0.0, subtotal))
    neto = redondear(subtotal - descuento)
    proporcion = neto / subtotal if subtotal else 0.0
    afecto = redondear(sum(imp for imp, i in zip(importes, items)
                           if (i.get("impuesto") or "gravado") == "gravado") * proporcion)
    tasa = float(pct or 0) / 100
    if tasa <= 0:
        gravado, impuesto, exonerado, total = 0.0, 0.0, neto, neto
    elif incluye:
        gravado = redondear(afecto / (1 + tasa))
        impuesto = redondear(afecto - gravado)
        exonerado = redondear(neto - afecto)
        total = neto
    else:
        gravado = afecto
        impuesto = redondear(afecto * tasa)
        exonerado = redondear(neto - afecto)
        total = redondear(neto + impuesto)
    icbper = redondear(sum(float(i.get("icbper") or 0) for i in items))
    return {"importes": importes, "subtotal": subtotal, "descuento": descuento, "gravado": gravado,
            "exonerado": exonerado, "impuesto": impuesto, "icbper": icbper, "total": redondear(total + icbper)}


def precio_para(producto, cantidad_base, presentacion=None):
    """Precio unitario que corresponde: el de la presentación, el por mayor (desde la cantidad indicada) o el normal."""
    if presentacion:
        return float(presentacion["precio"] or 0) or redondear(float(producto["precio"]) * presentacion["factor"])
    if producto.get("precio_mayor") and producto.get("cantidad_mayor") and cantidad_base >= producto["cantidad_mayor"]:
        return float(producto["precio_mayor"])
    return float(producto["precio"])


# ── Correlativos ──

def _siguiente_numero(con, serie):
    fila = con.execute("SELECT ultimo FROM correlativos WHERE serie = ?", (serie,)).fetchone()
    if fila is None:
        maximo = con.execute("SELECT COALESCE(MAX(numero), 0) FROM ventas WHERE serie = ?", (serie,)).fetchone()[0]
        con.execute("INSERT INTO correlativos (serie, ultimo) VALUES (?, ?)", (serie, maximo + 1))
        return maximo + 1
    con.execute("UPDATE correlativos SET ultimo = ultimo + 1 WHERE serie = ?", (serie,))
    return fila[0] + 1


def proximo_numero(db, serie):
    ultimo = db._valor("SELECT ultimo FROM correlativos WHERE serie = ?", (serie,))
    if ultimo is None:
        ultimo = db._valor("SELECT COALESCE(MAX(numero), 0) FROM ventas WHERE serie = ?", (serie,)) or 0
    return ultimo + 1


def fijar_correlativo(db, serie, siguiente):
    """El próximo comprobante de la serie saldrá con `siguiente` (no puede repetir uno ya emitido)."""
    maximo = db._valor("SELECT COALESCE(MAX(numero), 0) FROM ventas WHERE serie = ?", (serie,)) or 0
    if siguiente <= maximo:
        raise ValueError(f"La serie {serie} ya llegó al número {maximo}: el siguiente debe ser mayor")
    db._ejecutar("INSERT INTO correlativos (serie, ultimo) VALUES (?, ?) ON CONFLICT (serie) DO UPDATE SET "
                 "ultimo = excluded.ultimo", (serie, int(siguiente) - 1))


# ── Registrar ──

def registrar_venta(db, items, pagos, cliente_id=config.CLIENTE_VARIOS, tipo="nota", usuario=None, almacen_id=None,
                    caja_id=None, descuento=0.0, notas="", ajustes=None, fecha=None, vence=None):
    """Registra la venta y devuelve su id.

    items: [{"producto_id", "descripcion", "unidad", "factor", "cantidad", "precio", "descuento", "impuesto"}]
    pagos: [{"metodo", "monto", "recibido", "referencia"}] — «credito» no es un pago: deja el saldo pendiente.
    vence: fecha de pago del saldo (la factura electrónica al crédito la exige).
    """
    from . import sunat
    ajustes = ajustes or db.ajustes()
    if not items:
        raise ValueError("La venta no tiene productos")
    if tipo not in config.COMPROBANTES:
        raise ValueError("Tipo de comprobante no válido")
    for item in items:
        if float(item["cantidad"]) <= 0:
            raise ValueError(f"Cantidad no válida en «{item['descripcion']}»")
        if float(item["precio"]) < 0 or float(item.get("descuento") or 0) < 0:
            raise ValueError(f"Precio o descuento no válido en «{item['descripcion']}»")
        if importe_item(item) < 0:
            raise ValueError(f"El descuento de «{item['descripcion']}» supera su importe")
    _validar_series(db, items, ajustes)
    # El ICBPER sale de la ficha del producto, no de lo que mande la pantalla.
    bolsas = {f["id"] for f in db._consultar("SELECT id FROM productos WHERE icbper = 1")}
    items = [dict(i, icbper=icbper_linea(i["cantidad"], i.get("factor"), i["producto_id"] in bolsas,
                                         ajustes.get("icbper_monto"))) for i in items]
    totales = calcular(items, descuento, tasa_venta(ajustes), ajustes.get("precios_incluyen_impuesto"))
    total = totales["total"]

    # Pagos: lo entregado en efectivo de más es vuelto.
    reales = [dict(p) for p in pagos or [] if p.get("metodo") != "credito" and float(p.get("monto") or 0) > 0]
    for p in reales:
        p["monto"] = redondear(p["monto"])
        p["recibido"] = redondear(p.get("recibido") or (p["monto"] if p["metodo"] == "efectivo" else 0))
    exceso = redondear(sum(p["monto"] for p in reales) - total)
    vuelto = 0.0
    if exceso > EPS:
        efectivo = [p for p in reales if p["metodo"] == "efectivo"]
        if not efectivo or sum(p["monto"] for p in efectivo) < exceso - EPS:
            raise ValueError("El pago con tarjeta, Yape o transferencia no puede superar el total")
        vuelto = exceso
        for p in efectivo:
            quita = min(p["monto"], exceso)
            p["recibido"] = max(p["recibido"], p["monto"])
            p["monto"] = redondear(p["monto"] - quita)
            exceso = redondear(exceso - quita)
        reales = [p for p in reales if p["monto"] > 0]
    pagado = redondear(sum(p["monto"] for p in reales))
    saldo = redondear(total - pagado)

    cliente = db.cliente(cliente_id or config.CLIENTE_VARIOS)
    if not cliente:
        raise ValueError("El cliente no existe")
    if saldo > EPS:
        if cliente["id"] == config.CLIENTE_VARIOS:
            raise ValueError("Para vender al crédito elige o registra al cliente")
        limite = float(cliente["limite_credito"] or 0)
        if limite and cliente["saldo"] + saldo > limite + EPS:
            raise ValueError(f"Supera el límite de crédito del cliente ({ajustes.get('moneda') or 'S/'} "
                             f"{limite:,.2f}; ya debe {cliente['saldo']:,.2f})")
    if tipo == "factura" and (cliente["tipo_doc"] != "RUC" or len(cliente["num_doc"] or "") != 11):
        raise ValueError("La factura necesita un cliente con RUC")
    electronico = sunat.es_electronico(tipo, ajustes)
    if electronico:
        sunat.validar_venta(tipo, cliente, total, saldo, vence, ajustes)
    if ajustes.get("exigir_caja_abierta") and not caja_id:
        raise ValueError("Abre la caja antes de vender")
    almacen_id = almacen_id or db.almacen_de_venta()
    serie = ajustes.get(f"serie_{tipo}") or config.SERIES_DEFECTO[tipo]
    permitir_negativo = bool(ajustes.get("permitir_stock_negativo"))
    momento = fecha or fh_texto(ahora())

    with db.transaccion() as con:
        numero = _siguiente_numero(con, serie)
        documento = documento_venta(serie, numero)
        venta_id = con.execute(
            "INSERT INTO ventas (tipo, serie, numero, fecha, cliente_id, almacen_id, caja_id, usuario, subtotal, "
            "descuento, gravado, exonerado, impuesto, icbper, total, pagado, saldo, vuelto, vence, notas) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (tipo, serie, numero, momento, cliente["id"], almacen_id, caja_id, usuario, totales["subtotal"],
             totales["descuento"], totales["gravado"], totales["exonerado"], totales["impuesto"], totales["icbper"],
             total, pagado, saldo, vuelto, str(vence) if vence and saldo > EPS else None, notas or "")).lastrowid
        costo_total = 0.0
        recetas = _recetas(con, {i["producto_id"] for i in items})
        for item, importe in zip(items, totales["importes"]):
            factor = float(item.get("factor") or 1)
            base = float(item["cantidad"]) * factor
            partes = inventario.mover(con, item["producto_id"], almacen_id, -base, "venta", documento=documento,
                                      origen="venta", origen_id=venta_id, usuario=usuario, fecha=momento,
                                      permitir_negativo=permitir_negativo)
            if partes:
                costo = sum(p["costo"] * -p["cantidad"] for p in partes) / base
            elif item["producto_id"] in recetas:   # plato: el costo de los insumos que consume
                costo = _consumir_receta(con, venta_id, item, base, recetas[item["producto_id"]], almacen_id,
                                         documento, usuario, momento) / base
            else:  # servicio: su costo de referencia
                costo = con.execute("SELECT costo FROM productos WHERE id = ?", (item["producto_id"],)).fetchone()[0]
            costo_total += costo * base
            con.execute(
                "INSERT INTO venta_items (venta_id, producto_id, descripcion, unidad, factor, cantidad, precio, "
                "descuento, total, costo, impuesto, lotes, icbper, series) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, "
                "?, ?)",
                (venta_id, item["producto_id"], item["descripcion"], item.get("unidad") or "UND", factor,
                 float(item["cantidad"]), float(item["precio"]), float(item.get("descuento") or 0), importe,
                 redondear(costo, 6), item.get("impuesto") or "gravado", inventario.lotes_de_movimientos(partes),
                 item["icbper"], ", ".join(rubros.series_de(item))))
        con.execute("UPDATE ventas SET costo = ? WHERE id = ?", (redondear(costo_total), venta_id))
        for p in reales:
            con.execute("INSERT INTO pagos (venta_id, cliente_id, fecha, metodo, monto, recibido, referencia, tipo, "
                        "caja_id, usuario) VALUES (?, ?, ?, ?, ?, ?, ?, 'venta', ?, ?)",
                        (venta_id, cliente["id"], momento, p["metodo"], p["monto"], p.get("recibido") or 0,
                         (p.get("referencia") or "").strip(), caja_id, usuario))
        if electronico:   # entra a la cola de envío en la misma transacción: no hay venta sin su comprobante
            sunat.encolar(con, "venta", venta_id, tipo, serie, numero, momento)
    return venta_id


def anular_venta(db, venta_id, usuario, motivo, caja_actual=None):
    """Anula la venta: devuelve el stock, anula los pagos y deja constancia de quién y por qué.

    Un comprobante electrónico ya informado (o en cola para informarse) no se anula aquí: necesita una nota de
    crédito o una comunicación de baja (sunat.py). Si SUNAT lo rechazó o quedó con error sin llegar a enviarse, sí."""
    if len((motivo or "").strip()) < 5:
        raise ValueError("Escribe el motivo de la anulación")
    venta = obtener(db, venta_id)
    if not venta:
        raise ValueError("La venta no existe")
    if venta["estado"] == "anulada":
        raise NoPermitido("La venta ya está anulada")
    if venta.get("sunat_estado") in ("pendiente", "enviado", "aceptado", "observado"):
        raise NoPermitido("Es un comprobante electrónico: anúlalo con una nota de crédito o una comunicación de baja")
    with db.transaccion() as con:
        anular_en(con, venta, usuario, motivo, caja_actual)
    return venta


def _validar_series(db, items, ajustes):
    """Los productos que piden serie o IMEI deben traer una por unidad, sin repetir y sin vender antes."""
    if "series" not in config.modulos_activos(ajustes):
        return
    ids = {i["producto_id"] for i in items}
    productos = {f["id"]: f for f in db._consultar(
        f"SELECT id, nombre, atributos FROM productos WHERE id IN ({', '.join('?' * len(ids))})", list(ids))}
    vistas = set()
    for item in items:
        producto = productos.get(item["producto_id"])
        series = rubros.series_de(item)
        if not producto or not rubros.requiere_serie(producto, ajustes):
            continue
        unidades = float(item["cantidad"]) * float(item.get("factor") or 1)
        if len(series) != round(unidades) or abs(unidades - round(unidades)) > 1e-9:
            raise ValueError(f"Indica {plural_series(unidades)} de «{item['descripcion']}» (uno por unidad)")
        for serie in series:
            if serie.upper() in vistas:
                raise ValueError(f"La serie {serie} está repetida en la venta")
            vistas.add(serie.upper())
            vendida = rubros.serie_vendida(db, serie, item["producto_id"])
            if vendida:
                raise ValueError(f"La serie {serie} ya se vendió en {vendida}")


def plural_series(n):
    n = int(round(n))
    return "el número de serie o IMEI" if n == 1 else f"los {n} números de serie o IMEI"


def _recetas(con, producto_ids):
    """{plato: [(insumo_id, cantidad por plato)]} de los productos indicados que tienen receta."""
    if not producto_ids:
        return {}
    marcas = ", ".join("?" * len(producto_ids))
    recetas = {}
    for fila in con.execute(f"SELECT producto_id, insumo_id, cantidad FROM recetas WHERE producto_id IN ({marcas})",
                            list(producto_ids)):
        recetas.setdefault(fila[0], []).append((fila[1], fila[2]))
    return recetas


def _consumir_receta(con, venta_id, item, platos, receta, almacen_id, documento, usuario, momento):
    """Saca del stock los insumos de `platos` unidades del plato. Devuelve el costo total consumido."""
    costo_total = 0.0
    for insumo_id, por_plato in receta:
        cantidad_ = por_plato * platos
        partes = inventario.mover(con, insumo_id, almacen_id, -cantidad_, "venta", documento=documento,
                                  origen="venta", origen_id=venta_id, usuario=usuario, fecha=momento,
                                  detalle=f"Receta: {item['descripcion']}", permitir_negativo=True)
        if not partes:
            continue
        costo = sum(p["costo"] * -p["cantidad"] for p in partes)
        costo_total += costo
        con.execute("INSERT INTO venta_insumos (venta_id, insumo_id, cantidad, costo, lotes, plato) VALUES "
                    "(?, ?, ?, ?, ?, ?)", (venta_id, insumo_id, cantidad_, redondear(costo / cantidad_, 6),
                                           inventario.lotes_de_movimientos(partes), item["descripcion"]))
    return costo_total


def anular_en(con, venta, usuario, motivo, caja_actual=None):
    """La anulación dentro de una transacción ya abierta (también la usan las notas de crédito y las bajas)."""
    venta_id = venta["id"]
    momento = fh_texto(ahora())
    for insumo in con.execute("SELECT * FROM venta_insumos WHERE venta_id = ?", (venta_id,)).fetchall():
        devuelto = 0.0
        for lote, vence, cant in json.loads(insumo["lotes"]) if insumo["lotes"] else []:
            inventario.mover(con, insumo["insumo_id"], venta["almacen_id"], cant, "anulacion_venta",
                             costo=insumo["costo"], documento=venta["documento"], origen="venta", origen_id=venta_id,
                             lote=lote, vence=vence, usuario=usuario, detalle=f"Receta: {insumo['plato']}",
                             fecha=momento)
            devuelto += cant
        if insumo["cantidad"] - devuelto > 1e-9:
            inventario.mover(con, insumo["insumo_id"], venta["almacen_id"], insumo["cantidad"] - devuelto,
                             "anulacion_venta", costo=insumo["costo"], documento=venta["documento"], origen="venta",
                             origen_id=venta_id, usuario=usuario, detalle=f"Receta: {insumo['plato']}", fecha=momento)
    for item in venta["items"]:
        base = item["cantidad"] * item["factor"]
        devuelto = 0.0
        for lote, vence, cant in json.loads(item["lotes"]) if item["lotes"] else []:
            inventario.mover(con, item["producto_id"], venta["almacen_id"], cant, "anulacion_venta",
                             costo=item["costo"], documento=venta["documento"], origen="venta", origen_id=venta_id,
                             lote=lote, vence=vence, usuario=usuario, detalle=motivo, fecha=momento)
            devuelto += cant
        if base - devuelto > 1e-9:
            inventario.mover(con, item["producto_id"], venta["almacen_id"], base - devuelto, "anulacion_venta",
                             costo=item["costo"], documento=venta["documento"], origen="venta",
                             origen_id=venta_id, usuario=usuario, detalle=motivo, fecha=momento)
    # El efectivo cobrado en una caja que ya se cerró sale ahora de la caja abierta.
    abierta = caja_actual["id"] if caja_actual else None
    devolver = sum(p["monto"] for p in venta["pagos"] if not p["anulado"] and p["metodo"] == "efectivo"
                   and p["caja_id"] != abierta)
    con.execute("UPDATE pagos SET anulado = 1 WHERE venta_id = ?", (venta_id,))
    con.execute("UPDATE ventas SET estado = 'anulada', anulada = ?, anulada_por = ?, motivo_anulacion = ?, "
                "saldo = 0 WHERE id = ?", (momento, usuario, motivo.strip(), venta_id))
    if abierta and devolver > EPS:
        con.execute("INSERT INTO caja_movimientos (caja_id, fecha, tipo, concepto, monto, detalle, usuario) "
                    "VALUES (?, ?, 'egreso', ?, ?, ?, ?)", (abierta, momento, "Devolución por anulación",
                                                           redondear(devolver), venta["documento"], usuario))


def cobrar(db, cliente_id, monto, metodo, usuario=None, caja_id=None, referencia="", venta_id=None):
    """Abono de un cliente: se aplica a la venta indicada o a sus ventas más antiguas con saldo."""
    monto = redondear(monto)
    if monto <= 0:
        raise ValueError("El monto debe ser mayor que cero")
    if metodo not in config.METODOS_PAGO or metodo == "credito":
        raise ValueError("Método de pago no válido")
    momento = fh_texto(ahora())
    with db.transaccion() as con:
        sql = "SELECT id, saldo FROM ventas WHERE cliente_id = ? AND estado = 'emitida' AND saldo > 0.004 "
        parametros = [cliente_id]
        if venta_id:
            sql += "AND id = ? "
            parametros.append(venta_id)
        pendientes = con.execute(sql + "ORDER BY fecha, id", parametros).fetchall()
        deuda = redondear(sum(v["saldo"] for v in pendientes))
        if monto > deuda + EPS:
            raise ValueError(f"El abono supera la deuda ({deuda:,.2f})")
        resto = monto
        for v in pendientes:
            if resto <= EPS:
                break
            aplica = redondear(min(resto, v["saldo"]))
            con.execute("INSERT INTO pagos (venta_id, cliente_id, fecha, metodo, monto, recibido, referencia, tipo, "
                        "caja_id, usuario) VALUES (?, ?, ?, ?, ?, ?, ?, 'abono', ?, ?)",
                        (v["id"], cliente_id, momento, metodo, aplica, aplica if metodo == "efectivo" else 0,
                         referencia or "", caja_id, usuario))
            con.execute("UPDATE ventas SET pagado = pagado + ?, saldo = MAX(0, saldo - ?) WHERE id = ?",
                        (aplica, aplica, v["id"]))
            resto = redondear(resto - aplica)
    return monto


# ── Consultas ──

_SELECT_VENTA = (
    "SELECT v.*, c.nombre AS cliente, c.tipo_doc AS cliente_tipo_doc, c.num_doc AS cliente_doc, "
    "(SELECT GROUP_CONCAT(DISTINCT pg.metodo) FROM pagos pg WHERE pg.venta_id = v.id AND pg.tipo = 'venta') AS metodos, "
    "(SELECT COUNT(*) FROM venta_items i WHERE i.venta_id = v.id) AS items, "
    "e.estado AS sunat_estado, e.baja_estado AS sunat_baja "
    "FROM ventas v JOIN clientes c ON c.id = v.cliente_id "
    "LEFT JOIN cpe e ON e.origen = 'venta' AND e.origen_id = v.id ")


def _con_documento(fila):
    fila["documento"] = documento_venta(fila["serie"], fila["numero"])
    return fila


def listar(db, desde=None, hasta=None, cliente_id=None, estado=None, usuario=None, con_saldo=False, caja_id=None,
           limite=None):
    sql, parametros = _SELECT_VENTA + "WHERE 1 = 1 ", []
    if desde and hasta:
        sql += "AND substr(v.fecha, 1, 10) BETWEEN ? AND ? "
        parametros += [str(desde), str(hasta)]
    if cliente_id:
        sql += "AND v.cliente_id = ? "
        parametros.append(cliente_id)
    if estado:
        sql += "AND v.estado = ? "
        parametros.append(estado)
    if usuario:
        sql += "AND v.usuario = ? "
        parametros.append(usuario)
    if con_saldo:
        sql += "AND v.estado = 'emitida' AND v.saldo > 0.004 "
    if caja_id:
        sql += "AND v.caja_id = ? "
        parametros.append(caja_id)
    sql += "ORDER BY v.id DESC"
    if limite:
        sql += f" LIMIT {int(limite)}"
    return [_con_documento(f) for f in db._consultar(sql, parametros)]


def obtener(db, venta_id):
    venta = db._uno(_SELECT_VENTA + "WHERE v.id = ?", (venta_id,))
    if not venta:
        return None
    _con_documento(venta)
    venta["items"] = db._consultar("SELECT i.*, p.codigo, p.barras, p.codigo_sunat, p.unidad AS unidad_producto "
                                   "FROM venta_items i JOIN productos p ON p.id = i.producto_id WHERE i.venta_id = ? "
                                   "ORDER BY i.id", (venta_id,))
    venta["pagos"] = db._consultar("SELECT * FROM pagos WHERE venta_id = ? ORDER BY id", (venta_id,))
    venta["cliente_datos"] = db.cliente(venta["cliente_id"])
    return venta


def resumen(db, desde, hasta):
    fila = db._uno(
        "SELECT COUNT(*) AS n, COALESCE(SUM(total), 0) AS total, COALESCE(SUM(costo), 0) AS costo, "
        "COALESCE(SUM(impuesto), 0) AS impuesto, COALESCE(SUM(descuento), 0) AS descuento, "
        "COALESCE(SUM(saldo), 0) AS credito FROM ventas WHERE estado = 'emitida' AND "
        "substr(fecha, 1, 10) BETWEEN ? AND ?", (str(desde), str(hasta)))
    fila["anuladas"] = db._valor("SELECT COUNT(*) FROM ventas WHERE estado = 'anulada' AND substr(fecha, 1, 10) "
                                 "BETWEEN ? AND ?", (str(desde), str(hasta))) or 0
    fila["utilidad"] = redondear(fila["total"] - fila["costo"])
    fila["margen"] = fila["utilidad"] / fila["total"] * 100 if fila["total"] else 0.0
    fila["promedio"] = fila["total"] / fila["n"] if fila["n"] else 0.0
    return fila


def por_dia(db, desde, hasta):
    """{fecha: (total, utilidad, n)} de las ventas emitidas."""
    filas = db._consultar("SELECT substr(fecha, 1, 10) AS dia, SUM(total) AS total, SUM(total - costo) AS utilidad, "
                          "COUNT(*) AS n FROM ventas WHERE estado = 'emitida' AND substr(fecha, 1, 10) BETWEEN ? AND ? "
                          "GROUP BY dia", (str(desde), str(hasta)))
    return {f["dia"]: (f["total"], f["utilidad"], f["n"]) for f in filas}


def mas_vendidos(db, desde, hasta, limite=10, categoria_id=None):
    sql = ("SELECT i.producto_id, p.nombre, p.codigo, p.unidad, c.nombre AS categoria, "
           "SUM(i.cantidad * i.factor) AS cantidad, SUM(i.total) AS total, SUM(i.costo * i.cantidad * i.factor) AS costo, "
           "COUNT(DISTINCT v.id) AS ventas FROM venta_items i JOIN ventas v ON v.id = i.venta_id "
           "JOIN productos p ON p.id = i.producto_id LEFT JOIN categorias c ON c.id = p.categoria_id "
           "WHERE v.estado = 'emitida' AND substr(v.fecha, 1, 10) BETWEEN ? AND ? ")
    parametros = [str(desde), str(hasta)]
    if categoria_id:
        sql += "AND p.categoria_id = ? "
        parametros.append(categoria_id)
    sql += "GROUP BY i.producto_id ORDER BY total DESC"
    if limite:
        sql += f" LIMIT {int(limite)}"
    return db._consultar(sql, parametros)


def por_metodo(db, desde, hasta):
    filas = db._consultar("SELECT metodo, SUM(monto) AS total FROM pagos WHERE anulado = 0 AND substr(fecha, 1, 10) "
                          "BETWEEN ? AND ? GROUP BY metodo ORDER BY total DESC", (str(desde), str(hasta)))
    return {f["metodo"]: f["total"] for f in filas}


def por_cobrar(db):
    """Ventas al crédito con saldo pendiente, de la más antigua a la más nueva."""
    return [_con_documento(f) for f in db._consultar(
        _SELECT_VENTA + "WHERE v.estado = 'emitida' AND v.saldo > 0.004 ORDER BY v.fecha, v.id")]


def estado_de_cuenta(db, cliente_id):
    """Ventas y pagos del cliente en orden, con el saldo acumulado."""
    movimientos = []
    for v in listar(db, cliente_id=cliente_id, estado="emitida"):
        movimientos.append({"fecha": v["fecha"], "concepto": f"Venta {v['documento']}", "cargo": v["total"],
                            "abono": 0.0, "venta_id": v["id"]})
    for p in db._consultar("SELECT pg.*, v.serie, v.numero FROM pagos pg JOIN ventas v ON v.id = pg.venta_id WHERE "
                           "pg.cliente_id = ? AND pg.anulado = 0 AND v.estado = 'emitida'", (cliente_id,)):
        concepto = (f"Pago {config.METODOS_PAGO.get(p['metodo'], p['metodo']).lower()}" if p["tipo"] == "venta" else
                    f"Abono {config.METODOS_PAGO.get(p['metodo'], p['metodo']).lower()}")
        movimientos.append({"fecha": p["fecha"], "concepto": f"{concepto} · {documento_venta(p['serie'], p['numero'])}",
                            "cargo": 0.0, "abono": p["monto"], "venta_id": p["venta_id"]})
    movimientos.sort(key=lambda m: (m["fecha"], m["abono"] > 0))
    saldo = 0.0
    for m in movimientos:
        saldo = redondear(saldo + m["cargo"] - m["abono"])
        m["saldo"] = saldo
    return movimientos


# ── Caja ──

def caja_abierta(db):
    return db._uno("SELECT * FROM cajas WHERE estado = 'abierta' ORDER BY id DESC LIMIT 1")


def abrir_caja(db, usuario, monto_inicial=0.0, notas=""):
    if caja_abierta(db):
        raise NoPermitido("Ya hay una caja abierta")
    if float(monto_inicial or 0) < 0:
        raise ValueError("El monto inicial no puede ser negativo")
    return db._ejecutar("INSERT INTO cajas (usuario, abierta, monto_inicial, notas) VALUES (?, ?, ?, ?)",
                        (usuario, fh_texto(ahora()), redondear(monto_inicial), notas or "")).lastrowid


def movimiento_caja(db, caja_id, tipo, concepto, monto, usuario=None, detalle=""):
    if tipo not in ("ingreso", "egreso"):
        raise ValueError("Tipo no válido")
    monto = redondear(monto)
    if monto <= 0:
        raise ValueError("El monto debe ser mayor que cero")
    caja = db._uno("SELECT estado FROM cajas WHERE id = ?", (caja_id,))
    if not caja or caja["estado"] != "abierta":
        raise NoPermitido("La caja no está abierta")
    if tipo == "egreso" and monto > resumen_caja(db, caja_id)["esperado"] + EPS:
        raise ValueError("No hay tanto efectivo en la caja")
    return db._ejecutar("INSERT INTO caja_movimientos (caja_id, fecha, tipo, concepto, monto, detalle, usuario) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?)", (caja_id, fh_texto(ahora()), tipo, concepto.strip(), monto,
                                                         detalle or "", usuario)).lastrowid


def resumen_caja(db, caja_id):
    caja = db._uno("SELECT * FROM cajas WHERE id = ?", (caja_id,))
    if not caja:
        return None
    pagos = db._consultar("SELECT metodo, tipo, SUM(monto) AS total, COUNT(*) AS n FROM pagos WHERE caja_id = ? AND "
                          "anulado = 0 GROUP BY metodo, tipo", (caja_id,))
    ventas = db._uno("SELECT COUNT(*) AS n, COALESCE(SUM(total), 0) AS total, COALESCE(SUM(saldo), 0) AS credito, "
                     "COALESCE(SUM(total - costo), 0) AS utilidad FROM ventas WHERE caja_id = ? AND estado = 'emitida'",
                     (caja_id,))
    anuladas = db._valor("SELECT COUNT(*) FROM ventas WHERE caja_id = ? AND estado = 'anulada'", (caja_id,)) or 0
    movimientos = db._consultar("SELECT tipo, SUM(monto) AS total FROM caja_movimientos WHERE caja_id = ? "
                                "GROUP BY tipo", (caja_id,))
    proveedores = db._valor("SELECT COALESCE(SUM(monto), 0) FROM compra_pagos WHERE caja_id = ? AND anulado = 0 AND "
                            "metodo = 'efectivo'", (caja_id,)) or 0.0
    por_metodo = {}
    for p in pagos:
        por_metodo[p["metodo"]] = redondear(por_metodo.get(p["metodo"], 0) + p["total"])
    efectivo_ventas = sum(p["total"] for p in pagos if p["metodo"] == "efectivo" and p["tipo"] == "venta")
    efectivo_cobros = sum(p["total"] for p in pagos if p["metodo"] == "efectivo" and p["tipo"] == "abono")
    cobros = sum(p["total"] for p in pagos if p["tipo"] == "abono")
    ingresos = sum(m["total"] for m in movimientos if m["tipo"] == "ingreso")
    egresos = sum(m["total"] for m in movimientos if m["tipo"] == "egreso")
    esperado = redondear(caja["monto_inicial"] + efectivo_ventas + efectivo_cobros + ingresos - egresos - proveedores)
    return {
        "caja": caja, "monto_inicial": caja["monto_inicial"], "ventas_n": ventas["n"], "ventas_total": ventas["total"],
        "ventas_credito": ventas["credito"], "utilidad": ventas["utilidad"], "anuladas": anuladas,
        "efectivo_ventas": redondear(efectivo_ventas), "efectivo_cobros": redondear(efectivo_cobros),
        "cobros": redondear(cobros), "ingresos": redondear(ingresos), "egresos": redondear(egresos),
        "pagos_proveedores": redondear(proveedores), "por_metodo": por_metodo, "esperado": esperado,
    }


def movimientos_de_caja(db, caja_id):
    """Todo lo que pasó por la caja, en orden: ventas, cobros, ingresos, egresos y pagos a proveedores."""
    filas = []
    for p in db._consultar("SELECT pg.*, v.serie, v.numero, c.nombre AS cliente FROM pagos pg JOIN ventas v ON "
                           "v.id = pg.venta_id JOIN clientes c ON c.id = v.cliente_id WHERE pg.caja_id = ?", (caja_id,)):
        documento = documento_venta(p["serie"], p["numero"])
        filas.append({"fecha": p["fecha"], "tipo": "venta" if p["tipo"] == "venta" else "cobro",
                      "concepto": f"{'Venta' if p['tipo'] == 'venta' else 'Cobro'} {documento} · {p['cliente']}",
                      "metodo": p["metodo"], "monto": p["monto"], "anulado": bool(p["anulado"]),
                      "usuario": p["usuario"], "venta_id": p["venta_id"]})
    for m in db._consultar("SELECT * FROM caja_movimientos WHERE caja_id = ?", (caja_id,)):
        filas.append({"fecha": m["fecha"], "tipo": m["tipo"], "concepto": m["concepto"] + (
            f" · {m['detalle']}" if m["detalle"] else ""), "metodo": "efectivo",
            "monto": m["monto"] if m["tipo"] == "ingreso" else -m["monto"], "anulado": False, "usuario": m["usuario"]})
    for p in db._consultar("SELECT cp.*, c.tipo_doc, c.num_doc, pv.nombre AS proveedor FROM compra_pagos cp JOIN "
                           "compras c ON c.id = cp.compra_id LEFT JOIN proveedores pv ON pv.id = c.proveedor_id "
                           "WHERE cp.caja_id = ? AND cp.metodo = 'efectivo'", (caja_id,)):
        filas.append({"fecha": p["fecha"], "tipo": "proveedor", "concepto": f"Pago a {p['proveedor'] or 'proveedor'} · "
                      f"{config.DOCUMENTOS_COMPRA.get(p['tipo_doc'], '')} {p['num_doc']}".strip(),
                      "metodo": "efectivo", "monto": -p["monto"], "anulado": bool(p["anulado"]),
                      "usuario": p["usuario"]})
    filas.sort(key=lambda f: f["fecha"])
    return filas


def cerrar_caja(db, caja_id, contado, usuario, detalle=None, notas=""):
    datos = resumen_caja(db, caja_id)
    if not datos or datos["caja"]["estado"] != "abierta":
        raise NoPermitido("La caja no está abierta")
    contado = redondear(contado)
    if contado < 0:
        raise ValueError("El monto contado no puede ser negativo")
    diferencia = redondear(contado - datos["esperado"])
    db._ejecutar("UPDATE cajas SET estado = 'cerrada', cerrada = ?, cerrada_por = ?, esperado = ?, contado = ?, "
                 "diferencia = ?, detalle = ?, notas = ? WHERE id = ?",
                 (fh_texto(ahora()), usuario, datos["esperado"], contado, diferencia,
                  json.dumps(detalle or {}, ensure_ascii=False), notas or "", caja_id))
    return diferencia


def cajas(db, desde=None, hasta=None, limite=200):
    sql, parametros = "SELECT * FROM cajas WHERE 1 = 1 ", []
    if desde and hasta:
        sql += "AND substr(abierta, 1, 10) BETWEEN ? AND ? "
        parametros += [str(desde), str(hasta)]
    filas = db._consultar(sql + "ORDER BY id DESC LIMIT ?", [*parametros, limite])
    for f in filas:
        f["ventas"] = db._valor("SELECT COALESCE(SUM(total), 0) FROM ventas WHERE caja_id = ? AND estado = 'emitida'",
                                (f["id"],)) or 0.0
    return filas
