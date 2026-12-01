"""Facturación electrónica: reglas de SUNAT, comprobante que cuadra con lo cobrado, cola de envío, proveedor
Nubefact (con un servidor falso), notas de crédito, bajas, reemisión, representación impresa y migración."""

import io
import json
import sqlite3
import urllib.error

import pytest
from conftest import item

from nucleo import config, documentos, inventario, sunat, ventas
from nucleo.basedatos import BaseDatos, NoPermitido


def ruc(base10):
    """RUC válido a partir de sus 10 primeros dígitos (calcula el dígito verificador)."""
    resto = 11 - sum(int(d) * p for d, p in zip(base10, [5, 4, 3, 2, 7, 6, 5, 4, 3, 2])) % 11
    return base10 + str(0 if resto == 10 else 1 if resto == 11 else resto)


RUC_EMISOR = ruc("2060123456")
RUC_CLIENTE = ruc("2045678901")


@pytest.fixture
def ajustes(db):
    db.guardar_ajustes(sunat_activo=True, sunat_proveedor="prueba", empresa_ruc=RUC_EMISOR)
    return db.ajustes()


@pytest.fixture
def empresa(db):
    return db.guardar_cliente({"tipo_doc": "RUC", "num_doc": RUC_CLIENTE, "nombre": "Constructora Selva S.A.C.",
                               "direccion": "Av. León Velarde 123", "limite_credito": 0})


@pytest.fixture
def bolsa(db):
    return inventario.crear_producto(db, {"codigo": "BOL1", "nombre": "Bolsa plástica", "precio": 0.1, "icbper": 1},
                                     costo=0.02, stock_inicial=[{"almacen_id": 1, "cantidad": 100}])


def cpe(db, venta_id):
    return sunat.de_venta(db, venta_id)


class ServidorFalso:
    """Hace de la API de Nubefact: guarda lo que recibe y responde lo que el test le indique."""

    def __init__(self):
        self.pedidos = []
        self.respuestas = []

    def __call__(self, pedido, timeout=None):
        self.pedidos.append(json.loads(pedido.data.decode("utf-8")))
        self.autorizacion = pedido.get_header("Authorization")
        respuesta = self.respuestas.pop(0) if self.respuestas else {"aceptada_por_sunat": True,
                                                                    "sunat_responsecode": "0"}
        if isinstance(respuesta, Exception):
            raise respuesta
        if isinstance(respuesta, tuple):          # (código HTTP, cuerpo): error con JSON
            codigo, cuerpo = respuesta
            raise urllib.error.HTTPError(pedido.full_url, codigo, "error", {}, io.BytesIO(json.dumps(cuerpo).encode()))
        return io.BytesIO(json.dumps(respuesta).encode("utf-8"))


def nubefact(servidor):
    return sunat.EmisorNubefact("https://api.nubefact.com/api/v1/abc", "secreto", abrir=servidor)


# ── Reglas ──

def test_reglas_de_sunat_al_vender(db, martillo, empresa, cliente, ajustes):
    caro = [item(db, martillo, 1, precio=750)]
    with pytest.raises(ValueError, match="necesita el nombre y el DNI"):
        ventas.registrar_venta(db, caro, [{"metodo": "efectivo", "monto": 750}], tipo="boleta", ajustes=ajustes)
    venta = ventas.registrar_venta(db, caro, [{"metodo": "efectivo", "monto": 750}], cliente_id=cliente, tipo="boleta",
                                   ajustes=ajustes)
    assert cpe(db, venta)["estado"] == "pendiente"
    with pytest.raises(ValueError, match="fecha de pago"):
        ventas.registrar_venta(db, [item(db, martillo, 1)], [], cliente_id=empresa, tipo="factura", ajustes=ajustes)
    factura = ventas.registrar_venta(db, [item(db, martillo, 1)], [], cliente_id=empresa, tipo="factura",
                                     ajustes=ajustes, vence="2026-12-31")
    assert cpe(db, factura)["serie"] == "F001" and ventas.obtener(db, factura)["vence"] == "2026-12-31"
    malo = db.guardar_cliente({"tipo_doc": "RUC", "num_doc": "20123456789", "nombre": "RUC mal escrito"})
    with pytest.raises(ValueError, match="RUC del cliente no es válido"):
        ventas.registrar_venta(db, [item(db, martillo, 1)], [{"metodo": "efectivo", "monto": 28}], cliente_id=malo,
                               tipo="factura", ajustes=ajustes)
    with pytest.raises(ValueError, match="Nuevo RUS"):
        ventas.registrar_venta(db, [item(db, martillo, 1)], [{"metodo": "efectivo", "monto": 28}], cliente_id=empresa,
                               tipo="factura", ajustes=dict(ajustes, sunat_regimen="nrus"))
    nota = ventas.registrar_venta(db, [item(db, martillo, 1)], [{"metodo": "efectivo", "monto": 28}], ajustes=ajustes)
    assert cpe(db, nota) is None   # la nota de venta sigue siendo interna


def test_series_y_configuracion(db):
    assert sunat.validar_serie("b002", "boleta") == "B002"
    for serie, tipo in (("F01", "factura"), ("B001", "factura"), ("NV01", "boleta"), ("FC01", "nc_boleta")):
        with pytest.raises(ValueError):
            sunat.validar_serie(serie, tipo)
    problemas = sunat.validar_configuracion(dict(db.ajustes(), sunat_proveedor="nubefact"))
    assert any("RUC" in p for p in problemas) and any("ruta" in p for p in problemas)
    assert not sunat.validar_configuracion(dict(db.ajustes(), empresa_ruc=RUC_EMISOR))


def test_el_comprobante_cuadra_con_lo_cobrado(db, martillo, bolsa, cliente, ajustes):
    exonerado = inventario.crear_producto(db, {"codigo": "LIB1", "nombre": "Libro", "precio": 33.33,
                                               "impuesto": "exonerado"}, stock_inicial=[{"almacen_id": 1, "cantidad": 5}])
    items = [item(db, martillo, 3, descuento=1.5), item(db, exonerado, 1), item(db, bolsa, 2)]
    venta_id = ventas.registrar_venta(db, items, [{"metodo": "efectivo", "monto": 200}], cliente_id=cliente,
                                      tipo="boleta", descuento=4.17, ajustes=ajustes)
    venta = ventas.obtener(db, venta_id)
    assert venta["icbper"] == 1.0 and venta["total"] == pytest.approx(84 - 1.5 + 33.33 + 0.2 - 4.17 + 1.0)
    doc = sunat.documento(db, cpe(db, venta_id), ajustes)
    t = doc["totales"]
    assert t["total"] == pytest.approx(venta["total"]) and t["icbper"] == 1.0
    assert sum(l["total"] for l in doc["lineas"]) + t["icbper"] == pytest.approx(t["total"])
    assert t["gravada"] + t["igv"] + t["exonerada"] + t["icbper"] == pytest.approx(t["total"])
    for linea in doc["lineas"]:
        assert linea["valor"] + linea["igv"] == pytest.approx(linea["total"])
        if linea["afectacion"] == "10":
            assert linea["igv"] == pytest.approx(linea["valor"] * 0.18, abs=0.02)
    assert [l["afectacion"] for l in doc["lineas"]] == ["10", "20", "10"]
    assert doc["lineas"][2]["bolsas"] == 2 and doc["cliente"]["tipo"] == "1"
    # Amazonía: lo gravado sale exonerado con su leyenda
    amazonia = sunat.documento(db, cpe(db, venta_id), dict(ajustes, sunat_amazonia=True))
    assert {l["afectacion"] for l in amazonia["lineas"]} == {"20"} and amazonia["amazonia"]
    assert amazonia["totales"]["igv"] == 0 and amazonia["totales"]["total"] == pytest.approx(venta["total"])


def test_igv_agregado_al_precio_tambien_cuadra(db, martillo, cliente, ajustes):
    ajustes = dict(ajustes, precios_incluyen_impuesto=False)
    venta_id = ventas.registrar_venta(db, [item(db, martillo, 3, precio=10.33)], [{"metodo": "efectivo",
                                                                                   "monto": 100}],
                                      cliente_id=cliente, tipo="boleta", ajustes=ajustes)
    venta = ventas.obtener(db, venta_id)
    doc = sunat.documento(db, cpe(db, venta_id), ajustes)
    assert doc["totales"]["total"] == pytest.approx(venta["total"]) == pytest.approx(36.57)


# ── Cola y proveedores ──

def test_modo_de_prueba_acepta_y_genera_el_qr(db, martillo, ajustes):
    venta_id = ventas.registrar_venta(db, [item(db, martillo, 1)], [{"metodo": "efectivo", "monto": 28}],
                                      tipo="boleta", ajustes=ajustes)
    resumen = sunat.procesar(db, ajustes)
    fila = cpe(db, venta_id)
    assert fila["estado"] == "aceptado" and fila["hash"] and resumen["aceptado"] == 1
    campos = fila["qr"].split("|")
    assert campos[:4] == [RUC_EMISOR, "03", "B001", "1"] and campos[5] == "28.00" and campos[9] == fila["hash"]
    with pytest.raises(NoPermitido):   # ya no se anula como una nota de venta
        ventas.anular_venta(db, venta_id, "admin", "Error de prueba")


def test_nubefact_envia_el_json_y_guarda_la_respuesta(db, martillo, empresa, bolsa, ajustes):
    venta_id = ventas.registrar_venta(db, [item(db, martillo, 2), item(db, bolsa, 1)],
                                      [{"metodo": "transferencia", "monto": 20}], cliente_id=empresa, tipo="factura",
                                      ajustes=ajustes, vence="2027-01-15")
    servidor = ServidorFalso()
    servidor.respuestas = [{"aceptada_por_sunat": True, "sunat_responsecode": "0", "sunat_description": "Aceptada",
                            "codigo_hash": "abc123=", "cadena_para_codigo_qr": "QR|TEXTO|", "enlace": "https://x/y",
                            "enlace_del_pdf": "https://x/y.pdf", "pdf_zip_base64": "A" * 5000}]
    fila = sunat.enviar(db, cpe(db, venta_id)["id"], ajustes, nubefact(servidor))
    enviado = servidor.pedidos[0]
    assert servidor.autorizacion == 'Token token="secreto"'
    assert enviado["operacion"] == "generar_comprobante" and enviado["tipo_de_comprobante"] == 1
    assert enviado["serie"] == "F001" and enviado["cliente_tipo_de_documento"] == "6"
    assert enviado["cliente_numero_de_documento"] == RUC_CLIENTE
    assert enviado["condiciones_de_pago"] == "CRÉDITO" and enviado["venta_al_credito"][0]["fecha_de_pago"] == "15-01-2027"
    assert enviado["total"] == pytest.approx(ventas.obtener(db, venta_id)["total"])
    assert enviado["total_impuestos_bolsas"] == 0.5 and enviado["items"][1]["impuesto_bolsas"] == 0.5
    assert enviado["items"][0]["tipo_de_igv"] == 1 and enviado["items"][0]["unidad_de_medida"] == "NIU"
    assert fila["estado"] == "aceptado" and fila["hash"] == "abc123=" and fila["enlace_pdf"] == "https://x/y.pdf"
    assert "pdf_zip_base64" not in json.loads(fila["respuesta"])


def test_sin_internet_queda_en_cola_y_luego_sale(db, martillo, ajustes):
    venta_id = ventas.registrar_venta(db, [item(db, martillo, 1)], [{"metodo": "efectivo", "monto": 28}],
                                      tipo="boleta", ajustes=ajustes)
    servidor = ServidorFalso()
    servidor.respuestas = [urllib.error.URLError("sin red")]
    fila = sunat.enviar(db, cpe(db, venta_id)["id"], ajustes, nubefact(servidor))
    assert fila["estado"] == "pendiente" and fila["intentos"] == 1 and fila["proximo_intento"]
    assert "Se reintentará" in fila["mensaje"]
    assert sunat.contar(db)["pendiente"] == 1 and sunat.contar(db)["primer_vencimiento"] == sunat.fecha_limite(fila)
    sunat.reintentar_todos(db)    # «Enviar pendientes ahora»
    servidor.respuestas = [{"aceptada_por_sunat": False, "sunat_responsecode": ""}]   # boleta: SUNAT responde luego
    assert sunat.procesar(db, ajustes, nubefact(servidor))["enviado"] == 1
    sunat.reintentar_todos(db)
    servidor.respuestas = [{"aceptada_por_sunat": True, "sunat_responsecode": "0"}]
    sunat.procesar(db, ajustes, nubefact(servidor))
    assert servidor.pedidos[-1]["operacion"] == "consultar_comprobante" and cpe(db, venta_id)["estado"] == "aceptado"


def test_respuestas_del_proveedor(db, martillo, ajustes):
    ids = [ventas.registrar_venta(db, [item(db, martillo, 1)], [{"metodo": "efectivo", "monto": 28}], tipo="boleta",
                                  ajustes=ajustes) for _ in range(3)]
    servidor = ServidorFalso()
    # Ya existe (se perdió una respuesta): se consulta en vez de duplicar
    servidor.respuestas = [(400, {"errors": "Este documento ya existe", "codigo": 23}),
                           {"aceptada_por_sunat": True, "sunat_responsecode": "0"}]
    assert sunat.enviar(db, cpe(db, ids[0])["id"], ajustes, nubefact(servidor))["estado"] == "aceptado"
    assert [p["operacion"] for p in servidor.pedidos] == ["generar_comprobante", "consultar_comprobante"]
    # Token inválido: error de configuración (no se reintenta solo)
    servidor.respuestas = [(401, {"errors": "Token incorrecto", "codigo": 10})]
    fila = sunat.enviar(db, cpe(db, ids[1])["id"], ajustes, nubefact(servidor))
    assert fila["estado"] == "error" and "Revisa la configuración" in fila["mensaje"]
    assert sunat.reintentar(db, fila["id"])["estado"] == "pendiente"
    # SUNAT lo rechaza: el número queda usado y la venta se reemite con el siguiente
    servidor.respuestas = [{"aceptada_por_sunat": False, "sunat_responsecode": "2800",
                            "sunat_description": "El dato ingresado en el tipo de documento no es válido"}]
    fila = sunat.enviar(db, cpe(db, ids[2])["id"], ajustes, nubefact(servidor))
    assert fila["estado"] == "rechazado" and fila["codigo"] == "2800"
    nuevo = sunat.reemitir(db, ids[2])
    fila = cpe(db, ids[2])
    assert nuevo == "B001-000004" and fila["estado"] == "pendiente" and fila["numero"] == 4
    assert json.loads(fila["historial"])[0]["documento"] == "B001-000003"
    assert inventario.kardex(db, martillo)[-1]["documento"] == "B001-000004"


def test_probar_conexion(db):
    servidor = ServidorFalso()
    servidor.respuestas = [(400, {"errors": "El documento no existe", "codigo": 24})]
    assert "correcta" in nubefact(servidor).probar()
    servidor.respuestas = [(401, {"errors": "Token incorrecto", "codigo": 10})]
    with pytest.raises(ValueError):
        nubefact(servidor).probar()
    assert "prueba" in sunat.probar_conexion({"sunat_proveedor": "prueba"})
    with pytest.raises(ValueError, match="ruta o el token"):
        sunat.crear_emisor({"sunat_proveedor": "nubefact", "sunat_ruta": "", "sunat_token": ""})


# ── Anular ──

def test_nota_de_credito_devuelve_el_stock_y_se_envia(db, martillo, empresa, ajustes):
    venta_id = ventas.registrar_venta(db, [item(db, martillo, 2)], [{"metodo": "efectivo", "monto": 56}],
                                      cliente_id=empresa, tipo="factura", ajustes=ajustes)
    sunat.procesar(db, ajustes)
    with pytest.raises(ValueError, match="motivo"):
        sunat.emitir_nota_credito(db, venta_id, "99", "Devolución", "admin")
    nota_id = sunat.emitir_nota_credito(db, venta_id, "06", "El cliente devolvió todo", "admin", ajustes=ajustes)
    venta = ventas.obtener(db, venta_id)
    assert venta["estado"] == "anulada" and "FC01-000001" in venta["motivo_anulacion"]
    assert db.producto(martillo)["stock"] == 10
    servidor = ServidorFalso()
    fila_nota = sunat.obtener(db, db._valor("SELECT id FROM cpe WHERE origen = 'nota' AND origen_id = ?", (nota_id,)))
    fila_nota = sunat.enviar(db, fila_nota["id"], ajustes, nubefact(servidor))
    enviado = servidor.pedidos[0]
    assert enviado["tipo_de_comprobante"] == 3 and enviado["serie"] == "FC01"
    assert enviado["documento_que_se_modifica_tipo"] == 1 and enviado["documento_que_se_modifica_numero"] == 1
    assert enviado["tipo_de_nota_de_credito"] == 6 and fila_nota["estado"] == "aceptado"
    assert "venta_al_credito" not in enviado
    # La segunda nota de crédito de boletas usa su propia serie
    boleta = ventas.registrar_venta(db, [item(db, martillo, 1)], [{"metodo": "efectivo", "monto": 28}],
                                    tipo="boleta", ajustes=ajustes)
    sunat.emitir_nota_credito(db, boleta, "01", "Error al cobrar", "admin", ajustes=ajustes)
    assert sunat.notas_de_venta(db, boleta)[0]["documento"] == "BC01-000001"


def test_nota_de_credito_espera_a_su_comprobante(db, martillo, ajustes):
    venta_id = ventas.registrar_venta(db, [item(db, martillo, 1)], [{"metodo": "efectivo", "monto": 28}],
                                      tipo="boleta", ajustes=ajustes)
    nota_id = sunat.emitir_nota_credito(db, venta_id, "01", "Se anuló en caja", "admin", ajustes=ajustes)
    fila_nota = db._uno("SELECT id FROM cpe WHERE origen = 'nota' AND origen_id = ?", (nota_id,))
    assert sunat.enviar(db, fila_nota["id"], ajustes)["estado"] == "pendiente"   # la boleta aún no se envió
    sunat.procesar(db, ajustes)      # primero la boleta, luego la nota
    assert cpe(db, venta_id)["estado"] == "aceptado"
    assert sunat.obtener(db, fila_nota["id"])["estado"] == "aceptado"


def test_comunicacion_de_baja(db, martillo, ajustes):
    venta_id = ventas.registrar_venta(db, [item(db, martillo, 1)], [{"metodo": "efectivo", "monto": 28}],
                                      tipo="boleta", ajustes=ajustes)
    sunat.procesar(db, ajustes)
    sunat.comunicar_baja(db, venta_id, "No se entregó al cliente", "admin")
    assert ventas.obtener(db, venta_id)["estado"] == "anulada" and cpe(db, venta_id)["baja_estado"] == "pendiente"
    with pytest.raises(ValueError, match="ya está anulada"):
        sunat.comunicar_baja(db, venta_id, "Otra vez", "admin")
    servidor = ServidorFalso()
    servidor.respuestas = [{"aceptada_por_sunat": False, "sunat_ticket_numero": "T-1"},
                           {"aceptada_por_sunat": True, "sunat_responsecode": "0"}]
    sunat.procesar(db, ajustes, nubefact(servidor))
    assert cpe(db, venta_id)["baja_estado"] == "enviada" and cpe(db, venta_id)["baja_ticket"] == "T-1"
    db._ejecutar("UPDATE cpe SET proximo_intento = NULL")
    sunat.procesar(db, ajustes, nubefact(servidor))
    fila = cpe(db, venta_id)
    assert fila["estado"] == "anulado" and fila["baja_estado"] == "aceptada"
    assert [p["operacion"] for p in servidor.pedidos] == ["generar_anulacion", "consultar_anulacion"]


def test_baja_vencida_no_procede(db, martillo, ajustes):
    venta_id = ventas.registrar_venta(db, [item(db, martillo, 1)], [{"metodo": "efectivo", "monto": 28}],
                                      tipo="boleta", ajustes=ajustes, fecha="2026-01-02 10:00:00")
    sunat.procesar(db, ajustes)
    with pytest.raises(ValueError, match="nota de crédito"):
        sunat.comunicar_baja(db, venta_id, "Muy tarde para dar de baja", "admin")


def test_un_comprobante_rechazado_se_anula_normalmente(db, martillo, ajustes):
    venta_id = ventas.registrar_venta(db, [item(db, martillo, 1)], [{"metodo": "efectivo", "monto": 28}],
                                      tipo="boleta", ajustes=ajustes)
    db._ejecutar("UPDATE cpe SET estado = 'rechazado'")
    with pytest.raises(ValueError, match="anula la venta normalmente"):
        sunat.emitir_nota_credito(db, venta_id, "01", "Rechazada por SUNAT", "admin")
    ventas.anular_venta(db, venta_id, "admin", "SUNAT la rechazó")
    assert ventas.obtener(db, venta_id)["estado"] == "anulada"


# ── Impresión y base de datos ──

def test_representacion_impresa(db, martillo, empresa, ajustes):
    venta_id = ventas.registrar_venta(db, [item(db, martillo, 1)], [], cliente_id=empresa, tipo="factura",
                                      ajustes=dict(ajustes, sunat_amazonia=True), vence="2027-02-01")
    ajustes = dict(ajustes, sunat_amazonia=True)
    sunat.procesar(db, ajustes)
    venta = ventas.obtener(db, venta_id)
    electronico = sunat.datos_impresion(db, cpe(db, venta_id), ajustes)
    assert electronico["titulo"] == "Factura electrónica" and electronico["prueba"]
    assert electronico["leyendas"] == [sunat.LEYENDA_AMAZONIA] and electronico["forma_pago"] == "Crédito"
    for ancho in (80, 58):
        assert documentos.ticket(venta, ajustes, None, ancho, electronico)[:4] == b"%PDF"
    assert documentos.comprobante_a4(venta, ajustes, None, electronico)[:4] == b"%PDF"
    nota_id = sunat.emitir_nota_credito(db, venta_id, "01", "Anulación de la operación", "admin", ajustes=ajustes)
    nota = dict(sunat.notas_de_venta(db, venta_id)[0])
    datos_nota = sunat.datos_impresion(db, sunat.obtener(db, nota["cpe_id"]), ajustes)
    assert datos_nota["referencia"]["serie"] == "F001" and nota["id"] == nota_id
    assert documentos.ticket(ventas.obtener(db, venta_id), ajustes, None, 80, datos_nota, nota)[:4] == b"%PDF"
    assert documentos.comprobante_a4(ventas.obtener(db, venta_id), ajustes, None, datos_nota, nota)[:4] == b"%PDF"
    assert len(documentos._qr_png("20601234560|01|F001|1|0.00|28.00|2026-12-01|6|20456789012|abc=|")) > 200


def test_una_base_anterior_recibe_las_columnas_nuevas(tmp_path):
    """Una base de la versión 1 (tablas sin las columnas de SUNAT) se abre y queda al día."""
    from nucleo.basedatos import COLUMNAS_NUEVAS
    ruta = str(tmp_path / "vieja.db")
    con = sqlite3.connect(ruta)
    con.executescript("""
        CREATE TABLE productos (id INTEGER PRIMARY KEY, codigo TEXT, barras TEXT, nombre TEXT);
        CREATE TABLE unidades (codigo TEXT PRIMARY KEY, nombre TEXT, decimales INTEGER);
        CREATE TABLE ventas (id INTEGER PRIMARY KEY, fecha TEXT, cliente_id INTEGER, saldo REAL);
        CREATE TABLE venta_items (id INTEGER PRIMARY KEY, venta_id INTEGER, producto_id INTEGER);
        INSERT INTO productos (codigo, barras, nombre) VALUES ('A1', '', 'Producto antiguo');
    """)
    con.close()
    db = BaseDatos(ruta)
    for tabla, columna, _ in COLUMNAS_NUEVAS:
        assert columna in {f["name"] for f in db._consultar(f"PRAGMA table_info({tabla})")}, (tabla, columna)
    assert db._uno("SELECT icbper, codigo_sunat FROM productos") == {"icbper": 0, "codigo_sunat": ""}
    from nucleo.basedatos import VERSION_ESQUEMA
    assert db._valor("PRAGMA user_version") == VERSION_ESQUEMA
    db.cerrar()


def test_unidades_sunat(db, martillo, ajustes):
    db.guardar_unidad("ROL", "Rollo", False, "ro")
    rollo = inventario.crear_producto(db, {"codigo": "R1", "nombre": "Cable en rollo", "precio": 50, "unidad": "ROL"},
                                      stock_inicial=[{"almacen_id": 1, "cantidad": 3}])
    venta_id = ventas.registrar_venta(db, [item(db, rollo, 1), item(db, martillo, 1)], [{"metodo": "efectivo",
                                                                                         "monto": 78}],
                                      tipo="boleta", ajustes=ajustes)
    doc = sunat.documento(db, cpe(db, venta_id), ajustes)
    assert [l["unidad"] for l in doc["lineas"]] == ["RO", "NIU"]
    assert config.UNIDADES_SUNAT["KG"] == "KGM"
