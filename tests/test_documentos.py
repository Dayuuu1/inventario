"""Comprobantes, etiquetas, reportes, exportación, importación y respaldos."""

import pytest
from conftest import item

from nucleo import codigos, compras, documentos, exportar, importar, reportes, respaldo, ventas
from nucleo.basedatos import BaseDatos
from nucleo.utils import hoy, ruc_valido


def test_codigos_de_barras():
    assert codigos.es_ean13("7750000000014") and not codigos.es_ean13("7750000000017")
    interno = codigos.interno(25)
    assert interno.startswith("20") and codigos.es_ean13(interno)
    assert len(codigos.barras_ean13(interno)) == 95
    assert ruc_valido("20131312955") and not ruc_valido("20131312954")


def test_importe_en_letras():
    assert documentos.en_letras(128.5) == "CIENTO VEINTIOCHO CON 50/100 SOLES"
    assert documentos.en_letras(21000) == "VEINTIÚN MIL CON 00/100 SOLES"
    assert documentos.en_letras(1_001_100.07, "$") == "UN MILLÓN MIL CIEN CON 07/100 DÓLARES"
    assert documentos.en_letras(31) == "TREINTA Y UNO CON 00/100 SOLES"


def test_comprobantes_y_etiquetas(db, martillo, jarabe, cliente):
    venta_id = ventas.registrar_venta(db, [item(db, martillo, 2, descuento=1), item(db, jarabe, 1)],
                                      [{"metodo": "efectivo", "monto": 50, "recibido": 50}], cliente_id=cliente,
                                      descuento=2)
    venta = ventas.obtener(db, venta_id)
    empresa = db.ajustes()
    for ancho in (80, 58):
        assert documentos.ticket(venta, empresa, None, ancho)[:4] == b"%PDF"
    assert documentos.comprobante_a4(venta, empresa)[:4] == b"%PDF"
    assert documentos.cotizacion(venta["items"], venta, venta["cliente_datos"], empresa)[:4] == b"%PDF"
    caja = ventas.abrir_caja(db, "admin", 20)
    ventas.cerrar_caja(db, caja, 20, "admin", {"20": 1})
    assert documentos.cierre_caja(ventas.resumen_caja(db, caja), empresa)[:4] == b"%PDF"
    for formato in documentos.FORMATOS_ETIQUETA:
        pdf = documentos.etiquetas([(db.producto(martillo), 5), (db.producto(jarabe), 2)], empresa, formato)
        assert pdf[:4] == b"%PDF"


def test_todos_los_reportes_se_generan_y_exportan(db, martillo, jarabe, cliente, proveedor, tmp_path):
    caja = ventas.abrir_caja(db, "admin", 50)
    ventas.registrar_venta(db, [item(db, martillo, 3)], [{"metodo": "efectivo", "monto": 84}], caja_id=caja,
                           usuario="admin")
    ventas.registrar_venta(db, [item(db, jarabe, 1)], [], cliente_id=cliente, caja_id=caja, usuario="admin")
    compras.registrar_compra(db, proveedor, [{"producto_id": martillo, "cantidad": 2, "costo": 19}])
    empresa = db.ajustes()
    for tipo in reportes.TIPOS:
        r = reportes.generar(db, tipo, hoy(), hoy(), dias=400)
        assert r.columnas, tipo
        for formato in ("xlsx", "pdf", "csv"):
            ruta = tmp_path / f"{tipo}.{formato}"
            exportar.exportar(r, formato, str(ruta), empresa)
            assert ruta.stat().st_size > 0
    r = reportes.generar(db, "ventas_productos", hoy(), hoy())
    assert r.totales["total"] == 99 and r.totales["utilidad"] == pytest.approx(99 - 54 - 8)
    assert len(reportes.generar(db, "por_cobrar", hoy(), hoy()).filas) == 1


def test_importar_plantilla_y_catalogo(db, tmp_path):
    ruta = str(tmp_path / "plantilla.xlsx")
    importar.plantilla(ruta)
    creados, actualizados, errores = importar.importar(db, importar.leer(ruta))
    assert (creados, actualizados, errores) == (2, 0, [])
    martillo, _ = db.producto_por_codigo("7751234567895")
    assert martillo["stock"] == 12 and martillo["costo"] == 18 and martillo["marca"] == "Stanley"
    # Volver a importar actualiza sin duplicar ni tocar el stock
    creados, actualizados, errores = importar.importar(db, importar.leer(ruta))
    assert (creados, actualizados) == (0, 2) and db.producto(martillo["id"])["stock"] == 12
    csv = tmp_path / "productos.csv"
    csv.write_text("Nombre;Precio;Stock;Unidad\nTaladro;179,00;3;UND\n;5;1;UND\n", encoding="utf-8-sig")
    creados, _, errores = importar.importar(db, importar.leer(str(csv)))
    assert creados == 1 and len(errores) == 1
    importar.exportar_catalogo(db, str(tmp_path / "catalogo.xlsx"))


def test_respaldo_cifrado_y_restauracion(db, martillo, tmp_path):
    destino = str(tmp_path / "copia.ipbak")
    respaldo.exportar(db, destino, "Secreto2026", "admin")
    assert respaldo.necesita_contrasena(destino)
    with pytest.raises(respaldo.ContrasenaIncorrecta):
        respaldo.abrir(destino, "otra-clave")
    paquete = respaldo.abrir(destino, "Secreto2026")
    assert paquete["manifiesto"]["filas"]["productos"] == 1
    nueva = str(tmp_path / "otro" / "inventario.db")
    otra = BaseDatos(nueva)
    otra.cerrar()
    respaldo.restaurar(paquete, nueva)
    restaurada = BaseDatos(nueva)
    assert restaurada.producto(martillo)["stock"] == 10
    restaurada.cerrar()
    sin_clave = str(tmp_path / "auto.ipbak")
    respaldo.exportar(db, sin_clave)
    assert not respaldo.necesita_contrasena(sin_clave) and respaldo.abrir(sin_clave)["db"]
