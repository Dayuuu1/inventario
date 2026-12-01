"""Restaurante: mesas, pedidos, comandas, cocina, pre-cuenta, cobro total y por platos, recetas, mover y unir."""

import pytest

from nucleo import config, documentos, inventario, negocio, restaurante, ventas
from nucleo.basedatos import NoPermitido


@pytest.fixture
def carta(db):
    """Salón con 4 mesas, terraza con 2, un plato con receta, un jugo (bar) y una gaseosa (se sirve directo)."""
    db.guardar_ajustes(modulos=["restaurante"])
    salon = restaurante.guardar_ambiente(db, "Salón")
    restaurante.crear_mesas(db, salon, 4)
    terraza = restaurante.guardar_ambiente(db, "Terraza")
    restaurante.crear_mesas(db, terraza, 2, capacidad=2)
    arroz = inventario.crear_producto(db, {"codigo": "I1", "nombre": "Arroz", "unidad": "KG", "precio": 0},
                                      costo=4.0, stock_inicial=[{"almacen_id": 1, "cantidad": 10}])
    carne = inventario.crear_producto(db, {"codigo": "I2", "nombre": "Carne", "unidad": "KG", "precio": 0},
                                      costo=30.0, stock_inicial=[{"almacen_id": 1, "cantidad": 5}])
    lomo = inventario.crear_producto(db, {"codigo": "P1", "nombre": "Lomo saltado", "precio": 22, "tipo": "servicio",
                                          "area": "cocina"})
    restaurante.guardar_receta(db, lomo, [{"insumo_id": carne, "cantidad": 0.2}, {"insumo_id": arroz, "cantidad": 0.15}])
    jugo = inventario.crear_producto(db, {"codigo": "P2", "nombre": "Jugo de naranja", "precio": 6, "tipo": "servicio",
                                          "area": "bar"})
    gaseosa = inventario.crear_producto(db, {"codigo": "P3", "nombre": "Gaseosa", "precio": 3.5},
                                        costo=1.6, stock_inicial=[{"almacen_id": 1, "cantidad": 24}])
    return {"salon": salon, "terraza": terraza, "arroz": arroz, "carne": carne, "lomo": lomo, "jugo": jugo,
            "gaseosa": gaseosa}


def mesa(db, nombre):
    return next(m for m in restaurante.mesas(db) if m["nombre"] == nombre)


def test_la_mesa_de_principio_a_fin(db, carta):
    m1 = mesa(db, "Mesa 1")
    pedido_id = restaurante.abrir_pedido(db, "mesa", m1["id"], personas=3, mozo="Juan", usuario="admin")
    with pytest.raises(NoPermitido):
        restaurante.abrir_pedido(db, "mesa", m1["id"])
    restaurante.agregar(db, pedido_id, db.producto(carta["lomo"]), 2, notas="Término medio")
    restaurante.agregar(db, pedido_id, db.producto(carta["lomo"]), 1)          # sin notas: otra línea
    restaurante.agregar(db, pedido_id, db.producto(carta["jugo"]), 2)
    restaurante.agregar(db, pedido_id, db.producto(carta["gaseosa"]), 1)
    restaurante.agregar(db, pedido_id, db.producto(carta["gaseosa"]), 1)       # suma a la misma línea
    p = restaurante.pedido(db, pedido_id)
    assert len(p["items"]) == 4 and p["total"] == 3 * 22 + 2 * 6 + 2 * 3.5 and p["por_enviar"] == 4
    assert mesa(db, "Mesa 1")["pedido_estado"] == "abierto" and mesa(db, "Mesa 1")["por_enviar"] == 4

    comandas = restaurante.enviar_a_cocina(db, pedido_id)
    assert set(comandas) == {"cocina", "bar"} and comandas["cocina"]["comanda"] != comandas["bar"]["comanda"]
    assert len(comandas["cocina"]["items"]) == 2
    p = restaurante.pedido(db, pedido_id)
    estados = {i["descripcion"]: i["estado"] for i in p["items"]}
    assert estados["Gaseosa"] == "servido" and estados["Jugo de naranja"] == "enviado"
    for area, datos in comandas.items():
        assert documentos.comanda(p, area, datos["comanda"], datos["items"], db.ajustes())[:4] == b"%PDF"

    # Cocina: preparar y despachar
    tablero = restaurante.cocina(db, "cocina")
    assert len(tablero) == 1 and tablero[0]["destino"] == "Mesa 1" and len(tablero[0]["items"]) == 2
    for item in tablero[0]["items"]:
        assert restaurante.avanzar(db, item["id"]) == "preparando"
        assert restaurante.avanzar(db, item["id"]) == "listo"
    assert mesa(db, "Mesa 1")["listos"] == 2
    restaurante.servir_listos(db, pedido_id)
    assert not restaurante.cocina(db, "cocina")

    # Pre-cuenta y cobro por platos: uno paga su lomo; luego el resto
    restaurante.pedir_cuenta(db, pedido_id)
    p = restaurante.pedido(db, pedido_id)
    assert p["estado"] == "cuenta" and mesa(db, "Mesa 1")["pedido_estado"] == "cuenta"
    assert documentos.precuenta(p, db.ajustes(), None, 80, 10)[:4] == b"%PDF"
    lomos = [i for i in p["items"] if i["descripcion"] == "Lomo saltado" and i["cantidad"] == 2][0]
    parte = restaurante.por_cobrar(db, pedido_id, {lomos["id"]: 1})
    assert len(parte) == 1 and parte[0]["cantidad"] == 1
    venta1 = ventas.registrar_venta(db, parte, [{"metodo": "efectivo", "monto": 22}], usuario="admin")
    assert not restaurante.registrar_cobro(db, pedido_id, venta1, parte)
    p = restaurante.pedido(db, pedido_id)
    assert p["pagado"] == 22 and p["por_cobrar"] == p["total"] - 22
    resto = restaurante.por_cobrar(db, pedido_id)
    venta2 = ventas.registrar_venta(db, resto, [{"metodo": "tarjeta", "monto": p["por_cobrar"]}], usuario="admin")
    assert restaurante.registrar_cobro(db, pedido_id, venta2, resto)
    assert restaurante.pedido(db, pedido_id)["estado"] == "cerrado" and not mesa(db, "Mesa 1")["pedido_id"]
    assert sorted(restaurante.ventas_del_pedido(db, pedido_id)) == sorted([venta1, venta2])


def test_las_recetas_descuentan_insumos_y_vuelven_al_anular(db, carta):
    lomo = db.producto(carta["lomo"])
    linea = {"producto_id": lomo["id"], "descripcion": lomo["nombre"], "unidad": "UND", "factor": 1, "cantidad": 3,
             "precio": 22, "descuento": 0, "impuesto": "gravado"}
    venta_id = ventas.registrar_venta(db, [linea], [{"metodo": "efectivo", "monto": 66}], usuario="admin")
    assert db.producto(carta["carne"])["stock"] == pytest.approx(5 - 0.6)
    assert db.producto(carta["arroz"])["stock"] == pytest.approx(10 - 0.45)
    venta = ventas.obtener(db, venta_id)
    assert venta["costo"] == pytest.approx(0.6 * 30 + 0.45 * 4)      # el costo real del plato
    assert restaurante.costo_receta(db, carta["lomo"]) == pytest.approx(0.2 * 30 + 0.15 * 4)
    movimientos = [m for m in inventario.kardex(db, carta["carne"]) if m["tipo"] == "venta"]
    assert movimientos and movimientos[-1]["detalle"] == "Receta: Lomo saltado"
    ventas.anular_venta(db, venta_id, "admin", "Error del mozo")
    assert db.producto(carta["carne"])["stock"] == pytest.approx(5)
    assert db.producto(carta["arroz"])["stock"] == pytest.approx(10)


def test_sin_insumos_el_plato_igual_se_vende(db, carta):
    inventario.ajustar(db, carta["carne"], 1, -5, "Se acabó")
    lomo = db.producto(carta["lomo"])
    linea = {"producto_id": lomo["id"], "descripcion": lomo["nombre"], "unidad": "UND", "factor": 1, "cantidad": 1,
             "precio": 22, "descuento": 0, "impuesto": "gravado"}
    ventas.registrar_venta(db, [linea], [{"metodo": "efectivo", "monto": 22}])
    assert db.producto(carta["carne"])["stock"] == pytest.approx(-0.2)   # queda en negativo y alerta en el panel


def test_cambios_anulaciones_mover_y_unir(db, carta):
    p1 = restaurante.abrir_pedido(db, "mesa", mesa(db, "Mesa 1")["id"], 2)
    p2 = restaurante.abrir_pedido(db, "mesa", mesa(db, "Mesa 2")["id"], 4)
    nuevo = restaurante.agregar(db, p1, db.producto(carta["lomo"]))
    restaurante.cambiar(db, nuevo, cantidad=2, notas="Sin cebolla")
    assert restaurante.pedido(db, p1)["items"][0]["notas"] == "Sin cebolla"
    restaurante.enviar_a_cocina(db, p1)
    with pytest.raises(NoPermitido):
        restaurante.cambiar(db, nuevo, cantidad=5)
    with pytest.raises(ValueError):
        restaurante.anular_item(db, nuevo, "")
    restaurante.anular_item(db, nuevo, "El cliente se arrepintió")
    assert restaurante.pedido(db, p1)["total"] == 0
    restaurante.agregar(db, p1, db.producto(carta["jugo"]))
    # Mover: a una mesa libre sí; a una ocupada no
    with pytest.raises(NoPermitido):
        restaurante.mover(db, p1, mesa(db, "Mesa 2")["id"])
    restaurante.mover(db, p1, mesa(db, "Mesa 3")["id"])
    assert mesa(db, "Mesa 3")["pedido_id"] == p1 and not mesa(db, "Mesa 1")["pedido_id"]
    # Unir la mesa 3 con la 2
    restaurante.unir(db, p1, p2)
    destino = restaurante.pedido(db, p2)
    assert destino["personas"] == 6 and any(i["descripcion"] == "Jugo de naranja" for i in destino["items"])
    assert restaurante.pedido(db, p1)["estado"] == "unido" and not mesa(db, "Mesa 3")["pedido_id"]
    # Anular el pedido entero
    restaurante.anular_pedido(db, p2, "Se fueron sin consumir")
    assert restaurante.pedido(db, p2)["estado"] == "anulado" and not mesa(db, "Mesa 2")["pedido_id"]


def test_para_llevar_y_delivery(db, carta):
    with pytest.raises(ValueError, match="nombre"):
        restaurante.abrir_pedido(db, "llevar")
    with pytest.raises(ValueError, match="dirección"):
        restaurante.abrir_pedido(db, "delivery", nombre="Ana")
    llevar = restaurante.abrir_pedido(db, "llevar", nombre="Ana", telefono="987654321")
    delivery = restaurante.abrir_pedido(db, "delivery", nombre="Luis", direccion="Jr. Ica 123")
    restaurante.agregar(db, llevar, db.producto(carta["lomo"]))
    restaurante.enviar_a_cocina(db, llevar)
    abiertos = restaurante.pedidos_abiertos(db)
    assert [p["id"] for p in abiertos] == [llevar, delivery] and abiertos[0]["titulo"].startswith("Para llevar")
    assert restaurante.cocina(db)[0]["destino"].startswith("Para llevar")
    assert restaurante.resumen(db)["para_llevar"] == 2


def test_ambientes_y_mesas(db, carta):
    assert [a["nombre"] for a in restaurante.ambientes(db)] == ["Salón", "Terraza"]
    with pytest.raises(ValueError):
        restaurante.guardar_ambiente(db, "salón")
    assert [m["nombre"] for m in restaurante.mesas(db, carta["terraza"])] == ["Mesa 5", "Mesa 6"]
    restaurante.crear_mesas(db, carta["terraza"], 2)
    assert len(restaurante.mesas(db, carta["terraza"])) == 4
    ocupada = mesa(db, "Mesa 1")
    restaurante.abrir_pedido(db, "mesa", ocupada["id"])
    with pytest.raises(NoPermitido):
        restaurante.borrar_mesa(db, ocupada["id"])
    with pytest.raises(NoPermitido):
        restaurante.borrar_ambiente(db, carta["salon"])
    restaurante.borrar_ambiente(db, carta["terraza"])
    assert [a["nombre"] for a in restaurante.ambientes(db)] == ["Salón"]


def test_el_rubro_restaurante_activa_el_modulo(tmp_path):
    from nucleo.basedatos import BaseDatos
    db = BaseDatos(str(tmp_path / "r.db"))
    negocio.preparar(db, "restaurante", ejemplos=True)
    ajustes = db.ajustes()
    assert config.modulos_activos(ajustes) == ["restaurante"] and len(restaurante.mesas(db)) == 10
    productos = {p["nombre"]: p for p in db.productos()}
    assert productos["Lomo saltado"]["area"] == "cocina" and productos["Gaseosa 500 ml"]["area"] == ""
    assert productos["Jugo de naranja"]["area"] == "bar" and productos["Lomo saltado"]["insumos"] == 3
    assert config.modulos_activos({"rubro": "ferreteria"}) == []
    assert config.modulos_activos({"rubro": "ferreteria", "modulos": ["restaurante"]}) == ["restaurante"]
    db.cerrar()
