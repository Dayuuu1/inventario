"""Restaurante: ambientes y mesas, pedidos (mesa, para llevar y delivery), comandas a cocina y bar, pantalla de
cocina, pre-cuenta, cobro total o por platos, mover y unir mesas, y recetas.

Un pedido es la cuenta abierta de una mesa (o un pedido para llevar o delivery). Sus ítems pasan por:
nuevo (aún se puede cambiar) → enviado (en la comanda) → preparando → listo → servido; o anulado (con motivo).
Los ítems sin área de preparación (una gaseosa del refrigerador) pasan directo a «servido» al enviarse.

El cobro usa el mismo motor de ventas (ventas.registrar_venta): boleta, factura o nota de venta, con SUNAT si está
activo. Se puede cobrar todo o solo algunos platos (cuenta dividida); cada ítem cobrado guarda su venta. Cuando ya no
queda nada por cobrar, el pedido se cierra y la mesa queda libre.
"""

from .basedatos import NoPermitido
from .utils import ahora, fh_texto, redondear

ESTADOS_ITEM = {"nuevo": "Por enviar", "enviado": "En cola", "preparando": "Preparando", "listo": "Listo",
                "servido": "Servido", "anulado": "Anulado"}
TIPOS_PEDIDO = {"mesa": "Mesa", "llevar": "Para llevar", "delivery": "Delivery"}
ABIERTOS = ("abierto", "cuenta")
EPS = 1e-9


# ── Ambientes y mesas ──

def ambientes(db):
    return db._consultar("SELECT a.*, (SELECT COUNT(*) FROM mesas m WHERE m.ambiente_id = a.id AND m.activo = 1) "
                         "AS mesas FROM ambientes a WHERE a.activo = 1 ORDER BY a.orden, a.id")


def guardar_ambiente(db, nombre, ambiente_id=None):
    nombre = (nombre or "").strip()
    if len(nombre) < 2:
        raise ValueError("Escribe el nombre del ambiente (Salón, Terraza…)")
    if db._valor("SELECT 1 FROM ambientes WHERE nombre = ? AND activo = 1 AND id != ?", (nombre, ambiente_id or 0)):
        raise ValueError("Ya existe un ambiente con ese nombre")
    if ambiente_id:
        db._ejecutar("UPDATE ambientes SET nombre = ? WHERE id = ?", (nombre, ambiente_id))
        return ambiente_id
    existente = db._valor("SELECT id FROM ambientes WHERE nombre = ?", (nombre,))
    if existente:     # uno borrado con el mismo nombre: se reactiva
        db._ejecutar("UPDATE ambientes SET activo = 1 WHERE id = ?", (existente,))
        return existente
    orden = (db._valor("SELECT MAX(orden) FROM ambientes") or 0) + 1
    return db._ejecutar("INSERT INTO ambientes (nombre, orden) VALUES (?, ?)", (nombre, orden)).lastrowid


def borrar_ambiente(db, ambiente_id):
    if db._valor("SELECT 1 FROM pedidos p JOIN mesas m ON m.id = p.mesa_id WHERE m.ambiente_id = ? AND p.estado IN "
                 "('abierto', 'cuenta')", (ambiente_id,)):
        raise NoPermitido("Hay mesas ocupadas en este ambiente")
    with db.transaccion() as con:
        con.execute("UPDATE mesas SET activo = 0 WHERE ambiente_id = ?", (ambiente_id,))
        con.execute("UPDATE ambientes SET activo = 0 WHERE id = ?", (ambiente_id,))


def guardar_mesa(db, ambiente_id, nombre, capacidad=4, mesa_id=None):
    nombre = (nombre or "").strip()
    if not nombre:
        raise ValueError("Escribe el nombre o número de la mesa")
    capacidad = max(1, int(capacidad or 1))
    otra = db._valor("SELECT id FROM mesas WHERE ambiente_id = ? AND nombre = ? AND id != ?",
                     (ambiente_id, nombre, mesa_id or 0))
    if otra and db._valor("SELECT activo FROM mesas WHERE id = ?", (otra,)):
        raise ValueError("Ya hay una mesa con ese nombre en el ambiente")
    if otra and not mesa_id:
        db._ejecutar("UPDATE mesas SET activo = 1, capacidad = ? WHERE id = ?", (capacidad, otra))
        return otra
    if mesa_id:
        db._ejecutar("UPDATE mesas SET ambiente_id = ?, nombre = ?, capacidad = ? WHERE id = ?",
                     (ambiente_id, nombre, capacidad, mesa_id))
        return mesa_id
    orden = (db._valor("SELECT MAX(orden) FROM mesas WHERE ambiente_id = ?", (ambiente_id,)) or 0) + 1
    return db._ejecutar("INSERT INTO mesas (ambiente_id, nombre, capacidad, orden) VALUES (?, ?, ?, ?)",
                        (ambiente_id, nombre, capacidad, orden)).lastrowid


def crear_mesas(db, ambiente_id, cantidad, capacidad=4, prefijo="Mesa"):
    """Agrega `cantidad` mesas numeradas a continuación de las que ya hay («Mesa 7», «Mesa 8»…)."""
    usados = set()
    for fila in db._consultar("SELECT m.nombre FROM mesas m JOIN ambientes a ON a.id = m.ambiente_id WHERE "
                              "m.activo = 1 AND a.activo = 1"):
        partes = fila["nombre"].rsplit(" ", 1)
        if len(partes) == 2 and partes[1].isdigit():
            usados.add(int(partes[1]))
    creadas, numero = [], 1
    while len(creadas) < int(cantidad):
        if numero not in usados:
            creadas.append(guardar_mesa(db, ambiente_id, f"{prefijo} {numero}", capacidad))
        numero += 1
    return creadas


def borrar_mesa(db, mesa_id):
    if db._valor("SELECT 1 FROM pedidos WHERE mesa_id = ? AND estado IN ('abierto', 'cuenta')", (mesa_id,)):
        raise NoPermitido("La mesa está ocupada")
    db._ejecutar("UPDATE mesas SET activo = 0 WHERE id = ?", (mesa_id,))


def mesas(db, ambiente_id=None):
    """Mesas con su pedido abierto (si lo tienen): total, ítems listos para servir, minutos ocupada."""
    sql = ("SELECT m.*, a.nombre AS ambiente, p.id AS pedido_id, p.numero, p.apertura, p.personas, p.mozo, "
           "p.estado AS pedido_estado, "
           "(SELECT COALESCE(SUM(i.cantidad * i.precio), 0) FROM pedido_items i WHERE i.pedido_id = p.id AND "
           " i.estado != 'anulado') AS total, "
           "(SELECT COUNT(*) FROM pedido_items i WHERE i.pedido_id = p.id AND i.estado = 'listo') AS listos, "
           "(SELECT COUNT(*) FROM pedido_items i WHERE i.pedido_id = p.id AND i.estado = 'nuevo') AS por_enviar "
           "FROM mesas m JOIN ambientes a ON a.id = m.ambiente_id "
           "LEFT JOIN pedidos p ON p.mesa_id = m.id AND p.estado IN ('abierto', 'cuenta') "
           "WHERE m.activo = 1 AND a.activo = 1 ")
    parametros = []
    if ambiente_id:
        sql += "AND m.ambiente_id = ? "
        parametros.append(ambiente_id)
    filas = db._consultar(sql + "ORDER BY a.orden, m.orden, m.id", parametros)
    momento = ahora()
    for f in filas:
        f["minutos"] = _minutos(f["apertura"], momento) if f["pedido_id"] else 0
    return filas


def _minutos(desde, momento=None):
    from datetime import datetime
    momento = momento or ahora()
    return max(0, int((momento - datetime.fromisoformat(desde[:19])).total_seconds() // 60))


# ── Pedidos ──

def abrir_pedido(db, tipo="mesa", mesa_id=None, personas=0, mozo="", nombre="", telefono="", direccion="",
                 usuario=None, notas=""):
    if tipo not in TIPOS_PEDIDO:
        raise ValueError("Tipo de pedido no válido")
    if tipo == "mesa":
        if not mesa_id:
            raise ValueError("Elige la mesa")
        if db._valor("SELECT 1 FROM pedidos WHERE mesa_id = ? AND estado IN ('abierto', 'cuenta')", (mesa_id,)):
            raise NoPermitido("La mesa ya está ocupada")
    elif not (nombre or "").strip():
        raise ValueError("Escribe el nombre del cliente" + (" y la dirección" if tipo == "delivery" else ""))
    if tipo == "delivery" and not (direccion or "").strip():
        raise ValueError("Escribe la dirección de entrega")
    with db.transaccion() as con:
        numero = (con.execute("SELECT COALESCE(MAX(numero), 0) FROM pedidos").fetchone()[0] or 0) + 1
        return con.execute(
            "INSERT INTO pedidos (numero, tipo, mesa_id, apertura, personas, mozo, nombre, telefono, direccion, "
            "notas, usuario) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (numero, tipo, mesa_id if tipo == "mesa" else None, fh_texto(ahora()), int(personas or 0),
             (mozo or "").strip(), (nombre or "").strip(), (telefono or "").strip(), (direccion or "").strip(),
             (notas or "").strip(), usuario)).lastrowid


def pedido(db, pedido_id):
    p = db._uno("SELECT p.*, m.nombre AS mesa, a.nombre AS ambiente FROM pedidos p LEFT JOIN mesas m ON "
                "m.id = p.mesa_id LEFT JOIN ambientes a ON a.id = m.ambiente_id WHERE p.id = ?", (pedido_id,))
    if not p:
        return None
    p["items"] = db._consultar("SELECT i.*, pr.unidad, pr.impuesto, pr.icbper FROM pedido_items i JOIN productos pr "
                               "ON pr.id = i.producto_id WHERE i.pedido_id = ? ORDER BY i.id", (pedido_id,))
    vigentes = [i for i in p["items"] if i["estado"] != "anulado"]
    p["total"] = redondear(sum(i["cantidad"] * i["precio"] for i in vigentes))
    p["pagado"] = redondear(sum(i["cantidad"] * i["precio"] for i in vigentes if i["venta_id"]))
    p["por_cobrar"] = redondear(p["total"] - p["pagado"])
    p["por_enviar"] = sum(1 for i in vigentes if i["estado"] == "nuevo")
    p["listos"] = sum(1 for i in vigentes if i["estado"] == "listo")
    p["minutos"] = _minutos(p["apertura"])
    p["titulo"] = titulo(p)
    return p


def titulo(p):
    if p["tipo"] == "mesa":
        return f"{p.get('mesa') or 'Mesa'}" + (f" · {p['ambiente']}" if p.get("ambiente") else "")
    return f"{TIPOS_PEDIDO[p['tipo']]} #{p['numero']} · {p['nombre']}"


def pedidos_abiertos(db, tipos=("llevar", "delivery")):
    marcas = ", ".join("?" * len(tipos))
    filas = db._consultar(
        f"SELECT p.*, (SELECT COALESCE(SUM(i.cantidad * i.precio), 0) FROM pedido_items i WHERE i.pedido_id = p.id "
        f"AND i.estado != 'anulado') AS total, (SELECT COUNT(*) FROM pedido_items i WHERE i.pedido_id = p.id AND "
        f"i.estado = 'listo') AS listos FROM pedidos p WHERE p.estado IN ('abierto', 'cuenta') AND p.tipo IN "
        f"({marcas}) ORDER BY p.id", list(tipos))
    for f in filas:
        f["minutos"] = _minutos(f["apertura"])
        f["titulo"] = titulo(f)
    return filas


def _pedido_abierto(db, pedido_id):
    p = db._uno("SELECT * FROM pedidos WHERE id = ?", (pedido_id,))
    if not p or p["estado"] not in ABIERTOS:
        raise NoPermitido("El pedido ya está cerrado")
    return p


def agregar(db, pedido_id, producto, cantidad=1.0, notas="", usuario=None):
    """Agrega un plato o bebida. Si ya hay uno igual sin enviar (mismas notas), suma la cantidad."""
    _pedido_abierto(db, pedido_id)
    cantidad = float(cantidad)
    if cantidad <= 0:
        raise ValueError("Cantidad no válida")
    notas = (notas or "").strip()
    igual = db._uno("SELECT id, cantidad FROM pedido_items WHERE pedido_id = ? AND producto_id = ? AND estado = "
                    "'nuevo' AND notas = ? AND venta_id IS NULL", (pedido_id, producto["id"], notas))
    if igual:
        db._ejecutar("UPDATE pedido_items SET cantidad = ? WHERE id = ?", (igual["cantidad"] + cantidad, igual["id"]))
        return igual["id"]
    area = producto.get("area") or ""
    with db.transaccion() as con:
        item_id = con.execute(
            "INSERT INTO pedido_items (pedido_id, producto_id, descripcion, cantidad, precio, notas, area, creado, "
            "usuario) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (pedido_id, producto["id"], producto["nombre"], cantidad, float(producto["precio"]), notas, area,
             fh_texto(ahora()), usuario)).lastrowid
        con.execute("UPDATE pedidos SET estado = 'abierto' WHERE id = ?", (pedido_id,))   # pidió algo más
    return item_id


def _item(db, item_id):
    item = db._uno("SELECT * FROM pedido_items WHERE id = ?", (item_id,))
    if not item:
        raise ValueError("El ítem no existe")
    return item


def cambiar(db, item_id, cantidad=None, notas=None, precio=None):
    """Cambia un ítem que aún no se envió a cocina (cantidad 0 = quitarlo)."""
    item = _item(db, item_id)
    _pedido_abierto(db, item["pedido_id"])
    if item["estado"] != "nuevo":
        raise NoPermitido("Ya se envió a cocina: para quitarlo, anúlalo")
    if cantidad is not None and float(cantidad) <= EPS:
        db._ejecutar("DELETE FROM pedido_items WHERE id = ?", (item_id,))
        return
    cambios = {}
    if cantidad is not None:
        cambios["cantidad"] = float(cantidad)
    if notas is not None:
        cambios["notas"] = notas.strip()
    if precio is not None:
        if float(precio) < 0:
            raise ValueError("Precio no válido")
        cambios["precio"] = float(precio)
    if cambios:
        db._ejecutar(f"UPDATE pedido_items SET {', '.join(f'{k} = ?' for k in cambios)} WHERE id = ?",
                     [*cambios.values(), item_id])


def anular_item(db, item_id, motivo, usuario=None):
    """Quita un ítem ya enviado (queda en el historial con su motivo y avisa a cocina)."""
    item = _item(db, item_id)
    _pedido_abierto(db, item["pedido_id"])
    if item["venta_id"]:
        raise NoPermitido("Ese ítem ya se cobró")
    if item["estado"] == "nuevo":
        db._ejecutar("DELETE FROM pedido_items WHERE id = ?", (item_id,))
        return
    if len((motivo or "").strip()) < 3:
        raise ValueError("Escribe el motivo de la anulación")
    db._ejecutar("UPDATE pedido_items SET estado = 'anulado', motivo = ?, usuario = ? WHERE id = ?",
                 (motivo.strip(), usuario, item_id))


def enviar_a_cocina(db, pedido_id):
    """Envía lo nuevo del pedido. Devuelve {área: {"comanda": n, "items": [...]}} para imprimir las comandas
    (los ítems sin área pasan a «servido» y no generan comanda)."""
    _pedido_abierto(db, pedido_id)
    momento = fh_texto(ahora())
    comandas = {}
    with db.transaccion() as con:
        nuevos = con.execute("SELECT * FROM pedido_items WHERE pedido_id = ? AND estado = 'nuevo' ORDER BY id",
                             (pedido_id,)).fetchall()
        for item in nuevos:
            area = item["area"] or ""
            if not area:
                con.execute("UPDATE pedido_items SET estado = 'servido', enviado = ? WHERE id = ?",
                            (momento, item["id"]))
                continue
            if area not in comandas:
                fila = con.execute("SELECT ultimo FROM correlativos WHERE serie = 'COMANDA'").fetchone()
                numero = (fila[0] if fila else 0) + 1
                con.execute("INSERT INTO correlativos (serie, ultimo) VALUES ('COMANDA', ?) ON CONFLICT (serie) DO "
                            "UPDATE SET ultimo = excluded.ultimo", (numero,))
                comandas[area] = {"comanda": numero, "items": []}
            con.execute("UPDATE pedido_items SET estado = 'enviado', enviado = ?, comanda = ? WHERE id = ?",
                        (momento, comandas[area]["comanda"], item["id"]))
            comandas[area]["items"].append(dict(item))
    return comandas


def avanzar(db, item_id, estado=None):
    """Cocina: enviado → preparando → listo; el mozo: listo → servido. `estado` fuerza uno en particular."""
    item = _item(db, item_id)
    siguiente = {"enviado": "preparando", "preparando": "listo", "listo": "servido"}
    nuevo = estado or siguiente.get(item["estado"])
    if nuevo not in ("preparando", "listo", "servido", "enviado") or item["estado"] in ("anulado", "nuevo"):
        raise NoPermitido("Ese ítem no se puede cambiar")
    db._ejecutar("UPDATE pedido_items SET estado = ?, listo = CASE WHEN ? = 'listo' THEN ? ELSE listo END WHERE "
                 "id = ?", (nuevo, nuevo, fh_texto(ahora()), item_id))
    return nuevo


def servir_listos(db, pedido_id):
    db._ejecutar("UPDATE pedido_items SET estado = 'servido' WHERE pedido_id = ? AND estado = 'listo'", (pedido_id,))


def cocina(db, area=None):
    """Lo que tiene que preparar cocina o bar, agrupado por comanda (la más antigua primero)."""
    sql = ("SELECT i.*, p.numero, p.tipo, p.nombre AS cliente, p.mozo, m.nombre AS mesa FROM pedido_items i "
           "JOIN pedidos p ON p.id = i.pedido_id LEFT JOIN mesas m ON m.id = p.mesa_id "
           "WHERE i.estado IN ('enviado', 'preparando', 'listo') AND p.estado IN ('abierto', 'cuenta') ")
    parametros = []
    if area:
        sql += "AND i.area = ? "
        parametros.append(area)
    grupos = {}
    momento = ahora()
    for item in db._consultar(sql + "ORDER BY i.comanda, i.id", parametros):
        clave = (item["comanda"], item["area"])
        if clave not in grupos:
            destino = item["mesa"] if item["tipo"] == "mesa" else f"{TIPOS_PEDIDO[item['tipo']]} #{item['numero']}"
            grupos[clave] = {"comanda": item["comanda"], "area": item["area"], "destino": destino,
                             "mozo": item["mozo"], "cliente": item["cliente"], "tipo": item["tipo"],
                             "enviado": item["enviado"], "minutos": _minutos(item["enviado"], momento), "items": []}
        grupos[clave]["items"].append(item)
    return list(grupos.values())


def pedir_cuenta(db, pedido_id):
    """Pre-cuenta impresa: la mesa queda como «pidió la cuenta»."""
    _pedido_abierto(db, pedido_id)
    db._ejecutar("UPDATE pedidos SET estado = 'cuenta', precuenta = ? WHERE id = ?", (fh_texto(ahora()), pedido_id))


def editar_pedido(db, pedido_id, **datos):
    _pedido_abierto(db, pedido_id)
    campos = {k: v for k, v in datos.items() if k in ("personas", "mozo", "nombre", "telefono", "direccion", "notas")}
    if campos:
        db._ejecutar(f"UPDATE pedidos SET {', '.join(f'{k} = ?' for k in campos)} WHERE id = ?",
                     [*campos.values(), pedido_id])


def mover(db, pedido_id, mesa_id):
    p = _pedido_abierto(db, pedido_id)
    if p["tipo"] != "mesa":
        raise NoPermitido("Solo se mueven los pedidos de mesa")
    if db._valor("SELECT 1 FROM pedidos WHERE mesa_id = ? AND estado IN ('abierto', 'cuenta')", (mesa_id,)):
        raise NoPermitido("La mesa de destino está ocupada: usa «Unir mesas»")
    db._ejecutar("UPDATE pedidos SET mesa_id = ? WHERE id = ?", (mesa_id, pedido_id))


def unir(db, pedido_id, destino_id):
    """Pasa todo lo de un pedido a otro (dos mesas que se juntan) y cierra el primero."""
    if pedido_id == destino_id:
        raise ValueError("Elige otra mesa")
    _pedido_abierto(db, pedido_id)
    destino = _pedido_abierto(db, destino_id)
    with db.transaccion() as con:
        con.execute("UPDATE pedido_items SET pedido_id = ? WHERE pedido_id = ?", (destino_id, pedido_id))
        con.execute("UPDATE pedidos SET estado = 'unido', cierre = ?, notas = ? WHERE id = ?",
                    (fh_texto(ahora()), f"Unido al pedido #{destino['numero']}", pedido_id))
        con.execute("UPDATE pedidos SET personas = personas + (SELECT personas FROM pedidos WHERE id = ?) "
                    "WHERE id = ?", (pedido_id, destino_id))


def anular_pedido(db, pedido_id, motivo, usuario=None):
    _pedido_abierto(db, pedido_id)
    if db._valor("SELECT 1 FROM pedido_items WHERE pedido_id = ? AND venta_id IS NOT NULL", (pedido_id,)):
        raise NoPermitido("Parte del pedido ya se cobró: anula esa venta en Ventas")
    if len((motivo or "").strip()) < 3:
        raise ValueError("Escribe el motivo")
    with db.transaccion() as con:
        con.execute("UPDATE pedido_items SET estado = 'anulado', motivo = ? WHERE pedido_id = ? AND estado != "
                    "'anulado'", (motivo.strip(), pedido_id))
        con.execute("UPDATE pedidos SET estado = 'anulado', cierre = ?, notas = ?, usuario = COALESCE(usuario, ?) "
                    "WHERE id = ?", (fh_texto(ahora()), motivo.strip(), usuario, pedido_id))


# ── Cobro ──

def por_cobrar(db, pedido_id, seleccion=None):
    """Líneas para el motor de ventas (como el carrito del punto de venta). `seleccion`: {item_id: cantidad} para
    cobrar solo una parte; None = todo lo que falta cobrar."""
    p = pedido(db, pedido_id)
    lineas = []
    for i in p["items"]:
        if i["estado"] == "anulado" or i["venta_id"]:
            continue
        cantidad_ = i["cantidad"] if seleccion is None else min(float(seleccion.get(i["id"], 0)), i["cantidad"])
        if cantidad_ <= EPS:
            continue
        producto = db.producto(i["producto_id"])
        lineas.append({"item_id": i["id"], "producto": producto, "producto_id": i["producto_id"],
                       "presentacion_id": None, "descripcion": i["descripcion"], "unidad": i["unidad"], "factor": 1.0,
                       "cantidad": cantidad_, "precio": i["precio"], "descuento": 0.0, "impuesto": i["impuesto"],
                       "manual": True, "decimales": False, "presentacion": None})
    return lineas


def registrar_cobro(db, pedido_id, venta_id, lineas):
    """Marca como cobradas las líneas (dividiendo el ítem si se cobró solo una parte). Cierra el pedido si ya no
    queda nada. Devuelve True si se cerró."""
    with db.transaccion() as con:
        for linea in lineas:
            item = con.execute("SELECT * FROM pedido_items WHERE id = ?", (linea["item_id"],)).fetchone()
            resto = item["cantidad"] - linea["cantidad"]
            if resto > EPS:   # se cobró una parte: el resto queda en otra línea
                columnas = [c for c in item.keys() if c not in ("id", "cantidad")]
                con.execute(f"INSERT INTO pedido_items ({', '.join(columnas)}, cantidad) VALUES "
                            f"({', '.join('?' * len(columnas))}, ?)", [item[c] for c in columnas] + [resto])
                con.execute("UPDATE pedido_items SET cantidad = ?, venta_id = ? WHERE id = ?",
                            (linea["cantidad"], venta_id, item["id"]))
            else:
                con.execute("UPDATE pedido_items SET venta_id = ? WHERE id = ?", (venta_id, item["id"]))
        pendiente = con.execute("SELECT COUNT(*) FROM pedido_items WHERE pedido_id = ? AND estado != 'anulado' AND "
                                "venta_id IS NULL", (pedido_id,)).fetchone()[0]
        if not pendiente:
            con.execute("UPDATE pedidos SET estado = 'cerrado', cierre = ? WHERE id = ?",
                        (fh_texto(ahora()), pedido_id))
    return not pendiente


def ventas_del_pedido(db, pedido_id):
    ids = [f["venta_id"] for f in db._consultar("SELECT DISTINCT venta_id FROM pedido_items WHERE pedido_id = ? AND "
                                                "venta_id IS NOT NULL", (pedido_id,))]
    return ids


def resumen(db):
    filas = mesas(db)
    ocupadas = [m for m in filas if m["pedido_id"]]
    otros = pedidos_abiertos(db)
    return {"mesas": len(filas), "ocupadas": len(ocupadas), "libres": len(filas) - len(ocupadas),
            "cuenta": sum(1 for m in ocupadas if m["pedido_estado"] == "cuenta"),
            "en_mesas": redondear(sum(m["total"] for m in ocupadas)), "para_llevar": len(otros),
            "listos": sum(m["listos"] for m in ocupadas) + sum(o["listos"] for o in otros),
            "personas": sum(m["personas"] or 0 for m in ocupadas)}


# ── Recetas ──

def receta(db, producto_id):
    return db._consultar("SELECT r.insumo_id, r.cantidad, p.nombre, p.unidad, p.costo FROM recetas r JOIN productos p "
                         "ON p.id = r.insumo_id WHERE r.producto_id = ? ORDER BY p.nombre", (producto_id,))


def guardar_receta(db, producto_id, lineas):
    """`lineas`: [{"insumo_id", "cantidad"}] (cantidad en la unidad del insumo, por cada plato)."""
    vistos = set()
    for linea in lineas:
        if linea["insumo_id"] == producto_id:
            raise ValueError("Un plato no puede ser insumo de sí mismo")
        if linea["insumo_id"] in vistos:
            raise ValueError("Un insumo está repetido en la receta")
        if float(linea.get("cantidad") or 0) <= 0:
            raise ValueError("Indica la cantidad de cada insumo")
        vistos.add(linea["insumo_id"])
    with db.transaccion() as con:
        con.execute("DELETE FROM recetas WHERE producto_id = ?", (producto_id,))
        for linea in lineas:
            con.execute("INSERT INTO recetas (producto_id, insumo_id, cantidad) VALUES (?, ?, ?)",
                        (producto_id, linea["insumo_id"], float(linea["cantidad"])))


def costo_receta(db, producto_id):
    return redondear(sum(r["cantidad"] * r["costo"] for r in receta(db, producto_id)), 4)


# ── Configuración rápida ──

def preparar(db):
    """Primer uso del módulo: un ambiente con 10 mesas, para empezar a trabajar de inmediato."""
    if not ambientes(db):
        salon = guardar_ambiente(db, "Salón")
        crear_mesas(db, salon, 10)


def mozos(ajustes):
    return [m for m in (ajustes.get("restaurante_mozos") or []) if str(m).strip()]
