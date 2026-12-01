"""Módulos por rubro: tallas y colores, datos del rubro, listas de precios, series e IMEI con garantía."""

import json
from datetime import date

import pytest
from conftest import item

from nucleo import config, documentos, inventario, negocio, rubros, ventas
from nucleo.basedatos import BaseDatos


@pytest.fixture
def modelo(db):
    db.guardar_ajustes(modulos=["variantes"])
    return inventario.crear_producto(db, {"codigo": "POLO", "nombre": "Polo piqué", "tipo": "modelo", "precio": 35,
                                          "categoria_id": db.categoria_id("Ropa")}, costo=15)


def test_tallas_y_colores(db, modelo):
    stock = {("S", "Negro"): 4, ("M", "Negro"): 2}
    creados = rubros.crear_variantes(db, modelo, "S M L", "Negro, Blanco", stock, "admin")
    assert len(creados) == 6
    tallas, colores, celdas = rubros.matriz(db, modelo)
    assert tallas == ["S", "M", "L"] and colores == ["Negro", "Blanco"]
    s_negro = celdas[("S", "Negro")]
    assert s_negro["stock"] == 4 and s_negro["precio"] == 35 and s_negro["costo"] == 15
    assert s_negro["nombre"] == "Polo piqué · S · Negro" and s_negro["codigo"] == "POLO-S-NEGR"
    assert len(s_negro["barras"]) == 13 and len({c["barras"] for c in celdas.values()}) == 6
    assert db.producto(modelo)["stock"] == 0                    # el modelo no tiene stock propio
    assert rubros.stock_de_modelos(db)[modelo] == (6, 6)
    # Repetir no duplica; agregar una talla crea solo lo nuevo
    assert rubros.crear_variantes(db, modelo, "S M L XL", "Negro Blanco") and len(rubros.variantes(db, modelo)) == 8
    rubros.aplicar_precio(db, modelo, 39.9)
    assert {v["precio"] for v in rubros.variantes(db, modelo)} == {39.9}
    # Cada variante se vende como un producto normal (con su código de barras)
    producto, _ = db.producto_por_codigo(s_negro["barras"])
    venta_id = ventas.registrar_venta(db, [item(db, producto["id"], 2)], [{"metodo": "efectivo", "monto": 80}])
    assert db.producto(s_negro["id"])["stock"] == 2 and ventas.obtener(db, venta_id)["total"] == 79.8
    with pytest.raises(ValueError):
        rubros.crear_variantes(db, s_negro["id"], "S", "Rojo")   # solo un modelo tiene variantes


def test_datos_del_rubro_y_busqueda(db):
    db.guardar_ajustes(modulos=["farmacia", "libreria"])
    ajustes = db.ajustes()
    assert [c[0] for c in config.campos_de_modulos(ajustes)][:2] == ["principio_activo", "concentracion"]
    pid = inventario.crear_producto(db, {"codigo": "PAN", "nombre": "Panadol forte", "precio": 1.5,
                                         "atributos": json.dumps({"principio_activo": "Paracetamol",
                                                                  "concentracion": "1 g", "receta": True})})
    producto = db.producto(pid)
    assert "Paracetamol" in rubros.texto_busqueda(producto)
    assert rubros.resumen_atributos(producto, ajustes) == "Paracetamol · 1 g · Con receta"
    assert rubros.requiere_receta(producto, ajustes)
    assert not rubros.requiere_receta(producto, dict(ajustes, modulos=[]))


def test_listas_de_precios(db, martillo, cliente):
    db.guardar_ajustes(modulos=["listas"])
    mayorista = rubros.guardar_lista(db, "Mayorista", -10)
    especial = rubros.guardar_lista(db, "Especial", 0)
    with pytest.raises(ValueError):
        rubros.guardar_lista(db, "mayorista", 5)
    producto = db.producto(martillo)
    assert rubros.precio_en_lista(db, mayorista, producto, 28) == 25.2
    rubros.fijar_precio(db, especial, martillo, 20)
    assert rubros.precio_en_lista(db, especial, producto, 28) == 20
    rubros.fijar_precio(db, especial, martillo, None)
    assert rubros.precio_en_lista(db, especial, producto, 28) == 28
    db.guardar_cliente({"tipo_doc": "DNI", "num_doc": "11112222", "nombre": "Bodega Lucho", "lista_id": mayorista})
    lista = {l["nombre"]: l for l in rubros.listas(db)}
    assert lista["Mayorista"]["clientes"] == 1
    rubros.borrar_lista(db, mayorista)
    assert [l["nombre"] for l in rubros.listas(db)] == ["Especial"]
    assert db._valor("SELECT lista_id FROM clientes WHERE nombre = 'Bodega Lucho'") is None


def test_series_imei_y_garantia(db, cliente):
    db.guardar_ajustes(modulos=["series"])
    ajustes = db.ajustes()
    celular = inventario.crear_producto(db, {"codigo": "CEL", "nombre": "Celular X10", "precio": 900, "atributos":
                                             json.dumps({"series": True, "garantia_meses": 12})},
                                        stock_inicial=[{"almacen_id": 1, "cantidad": 5}])
    linea = item(db, celular, 2)
    with pytest.raises(ValueError, match="números de serie"):
        ventas.registrar_venta(db, [linea], [{"metodo": "efectivo", "monto": 1800}], ajustes=ajustes)
    with pytest.raises(ValueError, match="repetida"):
        ventas.registrar_venta(db, [dict(linea, series=["IMEI-1", "imei-1"])], [{"metodo": "efectivo",
                                                                                 "monto": 1800}], ajustes=ajustes)
    venta_id = ventas.registrar_venta(db, [dict(linea, series=["IMEI-1", "IMEI-2"])],
                                      [{"metodo": "efectivo", "monto": 1800}], cliente_id=cliente, ajustes=ajustes)
    venta = ventas.obtener(db, venta_id)
    assert venta["items"][0]["series"] == "IMEI-1, IMEI-2"
    assert documentos.ticket(venta, ajustes)[:4] == b"%PDF"
    with pytest.raises(ValueError, match="ya se vendió"):
        ventas.registrar_venta(db, [dict(item(db, celular, 1), series=["IMEI-2"])],
                               [{"metodo": "efectivo", "monto": 900}], ajustes=ajustes)
    encontrados = rubros.garantias(db, "imei-2")
    assert len(encontrados) == 1 and encontrados[0]["cliente"] == "Ana Quispe" and encontrados[0]["vigente"]
    assert encontrados[0]["vence"].year == date.today().year + 1 or encontrados[0]["vence"].month != date.today().month
    assert not rubros.garantias(db, "IMEI-1", hoy=date(2099, 1, 1))[0]["vigente"]   # ya venció
    ventas.anular_venta(db, venta_id, "admin", "Devolución")
    assert rubros.garantias(db, "IMEI-1")[0]["anulada"]
    # Anulada la venta, la serie se puede volver a vender
    ventas.registrar_venta(db, [dict(item(db, celular, 1), series=["IMEI-1"])], [{"metodo": "efectivo",
                                                                                  "monto": 900}], ajustes=ajustes)
    # Sin el módulo, no se exige la serie
    ventas.registrar_venta(db, [item(db, celular, 1)], [{"metodo": "efectivo", "monto": 900}],
                           ajustes=dict(ajustes, modulos=[]))


@pytest.mark.parametrize("rubro,modulo", [("ropa", "variantes"), ("farmacia", "farmacia"), ("tecnologia", "series"),
                                          ("distribuidora", "listas"), ("libreria", "libreria")])
def test_cada_rubro_activa_su_modulo(tmp_path, rubro, modulo):
    db = BaseDatos(str(tmp_path / f"{rubro}.db"))
    negocio.preparar(db, rubro, ejemplos=True)
    assert config.modulos_activos(db.ajustes()) == [modulo]
    productos = db.productos()
    if rubro == "ropa":
        modelos = [p for p in productos if p["tipo"] == "modelo"]
        assert len(modelos) == 2 and len(rubros.variantes(db, modelos[0]["id"])) == 12
    if rubro == "farmacia":
        amoxi = next(p for p in productos if p["nombre"].startswith("Amoxicilina"))
        assert rubros.atributos(amoxi)["receta"] is True
    if rubro == "tecnologia":
        audifonos = next(p for p in productos if p["nombre"] == "Audífonos inalámbricos")
        assert rubros.atributos(audifonos) == {"garantia_meses": 12, "series": True}
    db.cerrar()
