"""Herramientas de cada rubro sobre el mismo inventario:

- Datos del rubro (atributos): principio activo, ISBN, garantía… en un JSON de la ficha del producto; entran en la
  búsqueda (buscar «paracetamol» muestra todas las marcas).
- Tallas y colores: un «modelo» (tipo modelo, sin stock propio) y sus variantes, que son productos normales con
  modelo_id, talla y color: cada una con su stock, código de barras, kardex y precio. Así compras, inventario,
  etiquetas y reportes funcionan sin cambios.
- Listas de precios: un % sobre el precio normal o precios propios por producto; cada cliente puede tener la suya.
- Series e IMEI: se piden al vender los productos que lo indican y quedan en la venta; la búsqueda de garantías
  encuentra el equipo, el comprobante, el cliente y hasta cuándo tiene garantía.
"""

import json
from datetime import date

from . import codigos, config, inventario
from .basedatos import DatoDuplicado
from .utils import coincide, documento_venta, fh_desde, redondear


# ── Datos del rubro ──

def atributos(producto):
    try:
        datos = json.loads((producto or {}).get("atributos") or "{}")
    except ValueError:
        datos = {}
    return datos if isinstance(datos, dict) else {}


def texto_busqueda(producto):
    """Lo que se compara al buscar, además del nombre y los códigos."""
    valores = [str(v) for v in atributos(producto).values() if isinstance(v, (str, int, float)) and str(v).strip()]
    return " ".join(valores + [producto.get("talla") or "", producto.get("color") or ""])


def resumen_atributos(producto, ajustes):
    """Una línea para mostrar bajo el nombre: «Paracetamol 500 mg · Tableta · Lab. Portugal»."""
    datos = atributos(producto)
    partes = []
    for clave, etiqueta, tipo in config.campos_de_modulos(ajustes):
        valor = datos.get(clave)
        if tipo == "si_no":
            if valor and clave == "receta":
                partes.append("Con receta")
            continue
        if valor not in (None, "", 0):
            partes.append(f"{valor} meses de garantía" if clave == "garantia_meses" else str(valor))
    return " · ".join(partes)


def requiere_serie(producto, ajustes):
    return "series" in config.modulos_activos(ajustes) and bool(atributos(producto).get("series"))


def requiere_receta(producto, ajustes):
    return "farmacia" in config.modulos_activos(ajustes) and bool(atributos(producto).get("receta"))


# ── Tallas y colores ──

def variantes(db, modelo_id, activos=True):
    sql = db._select_producto() + "WHERE p.modelo_id = ? "
    if activos:
        sql += "AND p.activo = 1 "
    return db._consultar(sql + "ORDER BY p.id", (modelo_id,))


def matriz(db, modelo_id):
    """(tallas, colores, {(talla, color): variante}) en el orden en que se crearon."""
    tallas, colores, celdas = [], [], {}
    for v in variantes(db, modelo_id):
        if v["talla"] not in tallas:
            tallas.append(v["talla"])
        if v["color"] not in colores:
            colores.append(v["color"])
        celdas[(v["talla"], v["color"])] = v
    return tallas, colores, celdas


def _lista(texto):
    if isinstance(texto, (list, tuple)):
        valores = texto
    else:
        valores = str(texto or "").replace(",", " ").split()
    vistos = []
    for v in valores:
        v = str(v).strip()
        if v and v.upper() not in {x.upper() for x in vistos}:
            vistos.append(v)
    return vistos


def _abreviar(texto):
    return "".join(c for c in texto.upper() if c.isalnum())[:4] or "X"


def crear_variantes(db, modelo_id, tallas, colores, stock=None, usuario=None):
    """Crea las combinaciones de talla × color que falten (las existentes no se tocan). `stock`: {(talla, color):
    cantidad} inicial de las nuevas. Devuelve los ids creados."""
    modelo = db.producto(modelo_id)
    if not modelo or modelo["tipo"] != "modelo":
        raise ValueError("Elige un modelo con tallas y colores")
    tallas, colores = _lista(tallas) or ["Única"], _lista(colores) or [""]
    existentes = {(v["talla"].upper(), v["color"].upper()) for v in variantes(db, modelo_id, activos=False)}
    creados = []
    siguiente = (db._valor("SELECT MAX(id) FROM productos") or 0) + 1
    for color in colores:
        for talla in tallas:
            if (talla.upper(), color.upper()) in existentes:
                continue
            barras = codigos.interno(siguiente)
            while db.barras_en_uso(barras):
                siguiente += 1
                barras = codigos.interno(siguiente)
            siguiente += 1
            nombre = " · ".join(x for x in (modelo["nombre"], talla, color) if x)
            codigo = "-".join(x for x in (modelo["codigo"], _abreviar(talla), _abreviar(color) if color else "") if x)
            n = 2
            while db._valor("SELECT 1 FROM productos WHERE codigo = ?", (codigo,)):
                codigo = f"{codigo.rsplit('~', 1)[0]}~{n}"
                n += 1
            cantidad = float((stock or {}).get((talla, color)) or 0)
            datos = {k: modelo[k] for k in ("categoria_id", "marca_id", "unidad", "precio", "precio_mayor",
                                             "cantidad_mayor", "impuesto", "stock_min", "ubicacion", "atributos")}
            datos.update(codigo=codigo, barras=barras, nombre=nombre, tipo="producto", modelo_id=modelo_id,
                         talla=talla, color=color, lotes=0)
            try:
                creados.append(inventario.crear_producto(
                    db, datos, modelo["costo"], [{"almacen_id": 1, "cantidad": cantidad}] if cantidad > 0 else None,
                    usuario))
            except DatoDuplicado:
                continue
    return creados


def aplicar_precio(db, modelo_id, precio, precio_mayor=None):
    """El precio del modelo pasa a todas sus variantes."""
    db._ejecutar("UPDATE productos SET precio = ?, precio_mayor = COALESCE(?, precio_mayor) WHERE modelo_id = ?",
                 (float(precio), precio_mayor, modelo_id))


def stock_de_modelos(db):
    """{modelo_id: (stock total, variantes activas)} para mostrarlo en el catálogo."""
    filas = db._consultar("SELECT p.modelo_id, COUNT(*) AS n, COALESCE(SUM((SELECT SUM(s.cantidad) FROM stock s "
                          "WHERE s.producto_id = p.id)), 0) AS stock FROM productos p WHERE p.modelo_id IS NOT NULL "
                          "AND p.activo = 1 GROUP BY p.modelo_id")
    return {f["modelo_id"]: (f["stock"], f["n"]) for f in filas}


# ── Listas de precios ──

def listas(db, activas=True):
    sql = ("SELECT l.*, (SELECT COUNT(*) FROM lista_precios lp WHERE lp.lista_id = l.id) AS propios, "
           "(SELECT COUNT(*) FROM clientes c WHERE c.lista_id = l.id) AS clientes FROM listas_precio l ")
    if activas:
        sql += "WHERE l.activo = 1 "
    return db._consultar(sql + "ORDER BY l.nombre")


def guardar_lista(db, nombre, ajuste=0.0, lista_id=None):
    nombre = (nombre or "").strip()
    if len(nombre) < 2:
        raise ValueError("Escribe el nombre de la lista (Mayorista, Bodeguero…)")
    ajuste = float(ajuste or 0)
    if ajuste <= -100:
        raise ValueError("El ajuste no puede ser de -100 % o menos")
    if db._valor("SELECT 1 FROM listas_precio WHERE nombre = ? AND id != ? AND activo = 1", (nombre, lista_id or 0)):
        raise ValueError("Ya existe una lista con ese nombre")
    if lista_id:
        db._ejecutar("UPDATE listas_precio SET nombre = ?, ajuste = ? WHERE id = ?", (nombre, ajuste, lista_id))
        return lista_id
    existente = db._valor("SELECT id FROM listas_precio WHERE nombre = ?", (nombre,))
    if existente:
        db._ejecutar("UPDATE listas_precio SET activo = 1, ajuste = ? WHERE id = ?", (ajuste, existente))
        return existente
    return db._ejecutar("INSERT INTO listas_precio (nombre, ajuste) VALUES (?, ?)", (nombre, ajuste)).lastrowid


def borrar_lista(db, lista_id):
    with db.transaccion() as con:
        con.execute("UPDATE clientes SET lista_id = NULL WHERE lista_id = ?", (lista_id,))
        con.execute("UPDATE listas_precio SET activo = 0 WHERE id = ?", (lista_id,))


def precios_de_lista(db, lista_id):
    return {f["producto_id"]: f["precio"] for f in db._consultar(
        "SELECT producto_id, precio FROM lista_precios WHERE lista_id = ?", (lista_id,))}


def fijar_precio(db, lista_id, producto_id, precio):
    """Precio propio del producto en la lista (None o vacío = vuelve al % de la lista)."""
    if precio in (None, ""):
        db._ejecutar("DELETE FROM lista_precios WHERE lista_id = ? AND producto_id = ?", (lista_id, producto_id))
        return
    if float(precio) < 0:
        raise ValueError("Precio no válido")
    db._ejecutar("INSERT INTO lista_precios (lista_id, producto_id, precio) VALUES (?, ?, ?) ON CONFLICT (lista_id, "
                 "producto_id) DO UPDATE SET precio = excluded.precio", (lista_id, producto_id, float(precio)))


def precio_en_lista(db, lista_id, producto, precio_base, propios=None):
    """El precio de la lista: el propio del producto o el base con el % de la lista."""
    if not lista_id:
        return precio_base
    propios = precios_de_lista(db, lista_id) if propios is None else propios
    if producto["id"] in propios:
        return float(propios[producto["id"]])
    ajuste = db._valor("SELECT ajuste FROM listas_precio WHERE id = ? AND activo = 1", (lista_id,)) or 0
    return redondear(precio_base * (1 + float(ajuste) / 100))


# ── Series e IMEI ──

def series_de(item):
    texto = item.get("series") if isinstance(item, dict) else item
    if isinstance(texto, (list, tuple)):
        return [str(s).strip() for s in texto if str(s).strip()]
    return [s.strip() for s in str(texto or "").split(",") if s.strip()]


def serie_vendida(db, serie, producto_id):
    """El comprobante vigente en el que ya se vendió esa serie (o None)."""
    for fila in db._consultar("SELECT v.serie, v.numero, i.series FROM venta_items i JOIN ventas v ON v.id = "
                              "i.venta_id WHERE i.producto_id = ? AND v.estado = 'emitida' AND i.series LIKE ?",
                              (producto_id, f"%{serie}%")):
        if serie.upper() in (s.upper() for s in series_de(fila["series"])):
            return documento_venta(fila["serie"], fila["numero"])
    return None


def garantias(db, texto="", limite=200, hoy=None):
    """Equipos vendidos con serie: [{serie, producto, documento, fecha, cliente, meses, vence, vigente, anulada}]."""
    hoy = hoy or date.today()
    filas = db._consultar(
        "SELECT i.series, i.descripcion, i.venta_id, v.serie AS v_serie, v.numero, v.fecha, v.estado, "
        "c.nombre AS cliente, c.telefono, p.atributos FROM venta_items i JOIN ventas v ON v.id = i.venta_id "
        "JOIN clientes c ON c.id = v.cliente_id JOIN productos p ON p.id = i.producto_id "
        "WHERE i.series != '' ORDER BY v.id DESC LIMIT 2000")
    resultado = []
    for f in filas:
        meses = int(atributos({"atributos": f["atributos"]}).get("garantia_meses") or 0)
        vendida = fh_desde(f["fecha"]).date()
        vence = _sumar_meses(vendida, meses) if meses else None
        documento = documento_venta(f["v_serie"], f["numero"])
        for serie in series_de(f["series"]):
            if texto and not coincide(texto, serie, f["descripcion"], f["cliente"], documento, f["telefono"]):
                continue
            resultado.append({"serie": serie, "producto": f["descripcion"], "documento": documento,
                              "venta_id": f["venta_id"], "fecha": f["fecha"], "cliente": f["cliente"],
                              "telefono": f["telefono"], "meses": meses, "vence": vence,
                              "vigente": bool(vence and vence >= hoy) and f["estado"] == "emitida",
                              "anulada": f["estado"] == "anulada"})
            if len(resultado) >= limite:
                return resultado
    return resultado


def _sumar_meses(dia, meses):
    mes = dia.month - 1 + meses
    anio = dia.year + mes // 12
    mes = mes % 12 + 1
    import calendar
    return date(anio, mes, min(dia.day, calendar.monthrange(anio, mes)[1]))
