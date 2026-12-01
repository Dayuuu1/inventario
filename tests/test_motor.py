"""Motor: kardex, costo promedio, lotes FEFO, ventas, anulaciones, compras, caja y cobros."""

import pytest
from conftest import item

from nucleo import compras, inventario, ventas
from nucleo.basedatos import DatoDuplicado, NoPermitido
from nucleo.inventario import StockInsuficiente


def stock(db, producto_id, almacen_id=None):
    return db.producto(producto_id, almacen_id)["stock"]


# ── Inventario ──

def test_producto_con_stock_inicial_deja_kardex(db, martillo):
    p = db.producto(martillo)
    assert p["stock"] == 10 and p["costo"] == 18.0
    movimientos = inventario.kardex(db, martillo)
    assert len(movimientos) == 1 and movimientos[0]["tipo"] == "inicial" and movimientos[0]["saldo"] == 10


def test_codigo_duplicado(db, martillo):
    with pytest.raises(DatoDuplicado):
        inventario.crear_producto(db, {"codigo": "m001", "nombre": "Otro"})


def test_costo_promedio_ponderado_en_compras_y_salidas(db, martillo, proveedor):
    # 10 a 18.00 + 10 a 22.00 → promedio 20.00
    compras.registrar_compra(db, proveedor, [{"producto_id": martillo, "cantidad": 10, "costo": 22.0}],
                             incluye_impuesto=True)
    assert db.producto(martillo)["costo"] == pytest.approx(20.0)
    # Una salida no cambia el promedio
    inventario.ajustar(db, martillo, 1, -5, "Merma o deterioro", "admin")
    p = db.producto(martillo)
    assert p["stock"] == 15 and p["costo"] == pytest.approx(20.0)
    assert inventario.kardex(db, martillo)[-1]["costo"] == pytest.approx(20.0)


def test_costo_sin_impuesto_cuando_los_precios_no_lo_incluyen(db, proveedor):
    db.guardar_ajustes(precios_incluyen_impuesto=False)
    pid = inventario.crear_producto(db, {"nombre": "Cable N.° 14", "unidad": "M", "precio": 2.2})
    compras.registrar_compra(db, proveedor, [{"producto_id": pid, "cantidad": 100, "costo": 1.18}],
                             incluye_impuesto=True)
    assert db.producto(pid)["costo"] == pytest.approx(1.0)


def test_compra_por_caja_entra_en_unidades(db, martillo, proveedor):
    compras.registrar_compra(db, proveedor, [{"producto_id": martillo, "cantidad": 2, "costo": 240.0, "factor": 12,
                                              "unidad": "CJA x 12"}])
    p = db.producto(martillo)
    assert p["stock"] == 34
    assert p["costo"] == pytest.approx((10 * 18 + 24 * 20) / 34)


def test_lotes_salen_por_fefo_y_vuelven_al_anular(db, jarabe):
    venta_id = ventas.registrar_venta(db, [item(db, jarabe, 4)], [{"metodo": "efectivo", "monto": 60}])
    lotes = {l["lote"]: l["cantidad"] for l in db.lotes(jarabe)}
    assert lotes == {"L2": 4}                     # L1 (vence antes) se agotó primero: 3 de L1 + 1 de L2
    salidas = [m for m in inventario.kardex(db, jarabe) if m["tipo"] == "venta"]
    assert [(m["lote"], m["cantidad"]) for m in salidas] == [("L1", -3), ("L2", -1)]
    ventas.anular_venta(db, venta_id, "admin", "Cliente se arrepintió")
    lotes = {l["lote"]: l["cantidad"] for l in db.lotes(jarabe)}
    assert lotes == {"L1": 3, "L2": 5}
    assert stock(db, jarabe) == 8


def test_stock_insuficiente(db, martillo):
    with pytest.raises(StockInsuficiente):
        ventas.registrar_venta(db, [item(db, martillo, 11)], [{"metodo": "efectivo", "monto": 400}])
    assert stock(db, martillo) == 10   # la transacción no dejó nada a medias
    assert not ventas.listar(db)


def test_stock_negativo_permitido(db, martillo):
    db.guardar_ajustes(permitir_stock_negativo=True)
    ventas.registrar_venta(db, [item(db, martillo, 12)], [{"metodo": "efectivo", "monto": 336}])
    assert stock(db, martillo) == -2


def test_traslado_entre_almacenes(db, martillo, jarabe):
    tienda = db.guardar_almacen("Tienda 2")
    inventario.trasladar(db, 1, tienda, [(martillo, 4), (jarabe, 4)], "admin")
    assert stock(db, martillo, 1) == 6 and stock(db, martillo, tienda) == 4
    assert stock(db, martillo) == 10 and db.producto(martillo)["costo"] == pytest.approx(18.0)
    lotes_tienda = {l["lote"]: l["cantidad"] for l in db.lotes(jarabe, tienda)}
    assert lotes_tienda == {"L1": 3, "L2": 1}
    with pytest.raises(StockInsuficiente):
        inventario.trasladar(db, tienda, 1, [(martillo, 5)], "admin")


def test_toma_de_inventario(db, martillo):
    conteo_id = inventario.crear_conteo(db, 1, "admin")
    with pytest.raises(NoPermitido):
        inventario.crear_conteo(db, 1, "admin")
    inventario.guardar_conteo(db, conteo_id, {martillo: 7})
    assert inventario.aplicar_conteo(db, conteo_id, "admin") == 1
    assert stock(db, martillo) == 7
    ultimo = inventario.kardex(db, martillo)[-1]
    assert ultimo["tipo"] == "conteo" and ultimo["cantidad"] == -3 and ultimo["documento"] == f"INV-{conteo_id:04d}"


def test_servicio_no_mueve_stock(db):
    pid = inventario.crear_producto(db, {"nombre": "Instalación", "tipo": "servicio", "precio": 50, "unidad": "SRV"},
                                    costo=10)
    venta_id = ventas.registrar_venta(db, [item(db, pid, 2)], [{"metodo": "efectivo", "monto": 100}])
    assert not inventario.kardex(db, pid)
    assert ventas.obtener(db, venta_id)["costo"] == 20


def test_borrar_producto_con_historial(db, martillo):
    ventas.registrar_venta(db, [item(db, martillo, 1)], [{"metodo": "efectivo", "monto": 28}])
    with pytest.raises(NoPermitido):
        db.borrar_producto(martillo)
    nuevo = inventario.crear_producto(db, {"nombre": "Sin uso"}, stock_inicial=[{"almacen_id": 1, "cantidad": 2}])
    db.borrar_producto(nuevo)
    assert db.producto(nuevo) is None


# ── Ventas ──

def test_calculo_con_impuesto_incluido_y_descuentos():
    items = [{"cantidad": 2, "precio": 59.0, "descuento": 0, "impuesto": "gravado"},
             {"cantidad": 1, "precio": 10.0, "descuento": 0, "impuesto": "exonerado"}]
    t = ventas.calcular(items, descuento=0, pct=18, incluye=True)
    assert t["total"] == 128.0 and t["gravado"] == 100.0 and t["impuesto"] == 18.0 and t["exonerado"] == 10.0
    t = ventas.calcular(items, descuento=0, pct=18, incluye=False)
    assert t["total"] == pytest.approx(149.24) and t["impuesto"] == pytest.approx(21.24)
    t = ventas.calcular(items, descuento=12.8, pct=18, incluye=True)   # 10 % global, prorrateado
    assert t["total"] == pytest.approx(115.2) and t["gravado"] == 90.0 and t["impuesto"] == pytest.approx(16.2)
    t = ventas.calcular(items, pct=0)
    assert t["impuesto"] == 0 and t["exonerado"] == 128.0


def test_venta_con_vuelto_correlativo_y_utilidad(db, martillo):
    a = ventas.registrar_venta(db, [item(db, martillo, 2)], [{"metodo": "efectivo", "monto": 100, "recibido": 100}],
                               usuario="caja1")
    venta = ventas.obtener(db, a)
    assert venta["documento"] == "NV01-000001" and venta["total"] == 56 and venta["vuelto"] == 44
    assert venta["pagos"][0]["monto"] == 56 and venta["pagos"][0]["recibido"] == 100
    assert venta["costo"] == 36 and venta["saldo"] == 0
    b = ventas.registrar_venta(db, [item(db, martillo, 1)], [{"metodo": "yape", "monto": 28}])
    assert ventas.obtener(db, b)["documento"] == "NV01-000002"
    r = ventas.resumen(db, venta["fecha"][:10], venta["fecha"][:10])
    assert r["n"] == 2 and r["total"] == 84 and r["utilidad"] == 30


def test_tarjeta_no_puede_superar_el_total(db, martillo):
    with pytest.raises(ValueError):
        ventas.registrar_venta(db, [item(db, martillo, 1)], [{"metodo": "tarjeta", "monto": 50}])


def test_factura_exige_ruc_y_credito_exige_cliente(db, martillo, cliente):
    with pytest.raises(ValueError, match="RUC"):
        ventas.registrar_venta(db, [item(db, martillo, 1)], [{"metodo": "efectivo", "monto": 28}], tipo="factura",
                               cliente_id=cliente)
    with pytest.raises(ValueError, match="crédito"):
        ventas.registrar_venta(db, [item(db, martillo, 1)], [])
    empresa = db.guardar_cliente({"tipo_doc": "RUC", "num_doc": "20601234567", "nombre": "Constructora S.A.C."})
    venta_id = ventas.registrar_venta(db, [item(db, martillo, 1)], [{"metodo": "efectivo", "monto": 28}],
                                      tipo="factura", cliente_id=empresa)
    assert ventas.obtener(db, venta_id)["documento"] == "F001-000001"


def test_credito_limite_y_cobros(db, martillo, cliente):
    a = ventas.registrar_venta(db, [item(db, martillo, 5)], [{"metodo": "efectivo", "monto": 40}],
                               cliente_id=cliente)   # 140 - 40 = 100 de saldo
    b = ventas.registrar_venta(db, [item(db, martillo, 3)], [], cliente_id=cliente)   # 84 al crédito
    assert db.cliente(cliente)["saldo"] == 184
    with pytest.raises(ValueError, match="límite"):
        ventas.registrar_venta(db, [item(db, martillo, 2, precio=200)], [], cliente_id=cliente)
    ventas.cobrar(db, cliente, 120, "efectivo", "admin")       # paga toda la primera y 20 de la segunda
    assert ventas.obtener(db, a)["saldo"] == 0 and ventas.obtener(db, b)["saldo"] == 64
    with pytest.raises(ValueError):
        ventas.cobrar(db, cliente, 100, "efectivo")
    cuenta = ventas.estado_de_cuenta(db, cliente)
    assert cuenta[-1]["saldo"] == 64


def test_anular_venta_devuelve_stock_costo_y_caja(db, martillo):
    caja = ventas.abrir_caja(db, "caja1", 100)
    venta_id = ventas.registrar_venta(db, [item(db, martillo, 3)], [{"metodo": "efectivo", "monto": 84}],
                                      caja_id=caja)
    assert ventas.resumen_caja(db, caja)["esperado"] == 184
    ventas.anular_venta(db, venta_id, "admin", "Error de digitación", ventas.caja_abierta(db))
    assert stock(db, martillo) == 10 and db.producto(martillo)["costo"] == pytest.approx(18.0)
    assert ventas.resumen_caja(db, caja)["esperado"] == 100
    with pytest.raises(NoPermitido):
        ventas.anular_venta(db, venta_id, "admin", "Otra vez")


def test_anular_venta_de_caja_cerrada_sale_de_la_caja_abierta(db, martillo):
    primera = ventas.abrir_caja(db, "caja1", 0)
    venta_id = ventas.registrar_venta(db, [item(db, martillo, 1)], [{"metodo": "efectivo", "monto": 28}],
                                      caja_id=primera)
    ventas.cerrar_caja(db, primera, 28, "caja1")
    segunda = ventas.abrir_caja(db, "caja1", 50)
    ventas.anular_venta(db, venta_id, "admin", "Producto fallado", ventas.caja_abierta(db))
    assert ventas.resumen_caja(db, segunda)["esperado"] == 22


def test_caja_arqueo(db, martillo, proveedor):
    caja = ventas.abrir_caja(db, "caja1", 50)
    with pytest.raises(NoPermitido):
        ventas.abrir_caja(db, "otro", 0)
    ventas.registrar_venta(db, [item(db, martillo, 2)], [{"metodo": "efectivo", "monto": 100, "recibido": 100}],
                           caja_id=caja)
    ventas.registrar_venta(db, [item(db, martillo, 1)], [{"metodo": "tarjeta", "monto": 28}], caja_id=caja)
    ventas.movimiento_caja(db, caja, "egreso", "Movilidad", 6, "caja1")
    compras.registrar_compra(db, proveedor, [{"producto_id": martillo, "cantidad": 1, "costo": 20}],
                             pagos=[{"metodo": "efectivo", "monto": 20}], caja_id=caja)
    r = ventas.resumen_caja(db, caja)
    assert r["efectivo_ventas"] == 56 and r["por_metodo"]["tarjeta"] == 28
    assert r["esperado"] == 50 + 56 - 6 - 20
    assert len(ventas.movimientos_de_caja(db, caja)) == 4
    diferencia = ventas.cerrar_caja(db, caja, 79, "caja1", {"50": 1, "20": 1, "5": 1, "2": 2})
    assert diferencia == -1
    assert ventas.caja_abierta(db) is None


def test_exigir_caja_abierta(db, martillo):
    db.guardar_ajustes(exigir_caja_abierta=True)
    with pytest.raises(ValueError, match="caja"):
        ventas.registrar_venta(db, [item(db, martillo, 1)], [{"metodo": "efectivo", "monto": 28}])


def test_precio_por_mayor_y_presentacion(db, martillo):
    db.actualizar_producto(martillo, {"precio_mayor": 25.0, "cantidad_mayor": 6})
    p = db.producto(martillo)
    assert ventas.precio_para(p, 5) == 28 and ventas.precio_para(p, 6) == 25
    db.guardar_presentaciones(martillo, [{"nombre": "Caja x 6", "factor": 6, "precio": 150, "barras": "17750000000014"}])
    producto, presentacion = db.producto_por_codigo("17750000000014")
    assert producto["id"] == martillo and presentacion["factor"] == 6
    venta = {**item(db, martillo, 1, precio=150), "factor": 6, "unidad": "Caja x 6"}
    ventas.registrar_venta(db, [venta], [{"metodo": "efectivo", "monto": 150}])
    assert stock(db, martillo) == 4


# ── Compras ──

def test_compra_al_credito_pago_y_anulacion(db, martillo, proveedor):
    compra_id = compras.registrar_compra(db, proveedor, [{"producto_id": martillo, "cantidad": 5, "costo": 20}],
                                         num_doc="F001-123", pagos=[{"metodo": "transferencia", "monto": 40}])
    c = compras.obtener(db, compra_id)
    assert c["total"] == 100 and c["saldo"] == 60 and c["documento"] == "Factura F001-123"
    assert db.proveedor(proveedor)["saldo"] == 60
    compras.pagar(db, compra_id, 60, "efectivo", "admin")
    assert compras.obtener(db, compra_id)["saldo"] == 0
    compras.anular_compra(db, compra_id, "admin", "Mercadería devuelta")
    assert stock(db, martillo) == 10 and db.producto(martillo)["costo"] == pytest.approx(18.0)


def test_no_se_anula_una_compra_ya_vendida(db, proveedor):
    pid = inventario.crear_producto(db, {"nombre": "Brocha 2\"", "precio": 8})
    compra_id = compras.registrar_compra(db, proveedor, [{"producto_id": pid, "cantidad": 3, "costo": 4}])
    ventas.registrar_venta(db, [item(db, pid, 2)], [{"metodo": "efectivo", "monto": 16}])
    with pytest.raises(StockInsuficiente):
        compras.anular_compra(db, compra_id, "admin", "Error en la factura")


def test_compra_con_lote_obligatorio(db, jarabe, proveedor):
    with pytest.raises(ValueError, match="lote"):
        compras.registrar_compra(db, proveedor, [{"producto_id": jarabe, "cantidad": 2, "costo": 8}])
    compras.registrar_compra(db, proveedor, [{"producto_id": jarabe, "cantidad": 2, "costo": 8, "lote": "L3",
                                              "vence": "2027-12-31"}])
    assert {l["lote"] for l in db.lotes(jarabe)} == {"L1", "L2", "L3"}


def test_por_vencer(db, jarabe):
    from datetime import timedelta

    from nucleo.utils import hoy
    inventario.ajustar(db, jarabe, 1, 2, "Bonificación del proveedor", lote="L0", vence=hoy() + timedelta(days=10))
    lotes = inventario.por_vencer(db, 30)
    assert [l["lote"] for l in lotes] == ["L0"] and lotes[0]["dias"] == 10
