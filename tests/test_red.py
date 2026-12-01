"""Trabajo en red: el motor completo funcionando desde una terminal contra la base de la PC principal."""

import sqlite3
import threading
import time

import pytest
from conftest import item

from nucleo import config, inventario, negocio, red, restaurante, sunat, ventas
from nucleo.basedatos import BaseDatos, DatoDuplicado, NoPermitido

CLAVE = "K7Q2-M9XA"


@pytest.fixture
def servidor(tmp_path):
    ruta = str(tmp_path / "principal.db")
    principal = BaseDatos(ruta)
    negocio.preparar(principal, "ferreteria")
    principal.guardar_ajustes(exigir_caja_abierta=False, empresa_nombre="Ferretería Central")
    principal.crear_usuario("admin", "Rosa Mamani", "admin", "Clave2026")
    servidor_ = red.ServidorDatos(ruta, CLAVE, puerto=0, nombre="CAJA-PRINCIPAL").iniciar()
    yield servidor_, principal
    servidor_.detener()
    principal.cerrar()


def terminal(servidor_, nombre="CAJA-2"):
    return BaseDatos(conexion=red.ConexionRemota("127.0.0.1", CLAVE, servidor_.puerto, terminal=nombre))


def test_una_terminal_trabaja_con_los_datos_de_la_principal(servidor):
    servidor_, principal = servidor
    db = terminal(servidor_)
    assert db.remota and db.ajustes()["empresa_nombre"] == "Ferretería Central"
    cuenta, _ = db.autenticar("admin", "Clave2026")
    assert cuenta and cuenta["nombre"] == "Rosa Mamani"            # usuarios compartidos
    martillo = inventario.crear_producto(db, {"codigo": "M1", "nombre": "Martillo", "precio": 28},
                                         costo=18, stock_inicial=[{"almacen_id": 1, "cantidad": 5}])
    assert principal.producto(martillo)["stock"] == 5               # quedó en la PC principal
    with pytest.raises(DatoDuplicado):                               # los errores de SQLite llegan iguales
        inventario.crear_producto(db, {"codigo": "M1", "nombre": "Otro"})
    venta_id = ventas.registrar_venta(db, [item(db, martillo, 2)], [{"metodo": "efectivo", "monto": 60}],
                                      usuario="admin")
    venta = ventas.obtener(principal, venta_id)
    assert venta["total"] == 56 and venta["vuelto"] == 4 and principal.producto(martillo)["stock"] == 3
    ventas.anular_venta(db, venta_id, "admin", "Prueba en red")
    assert principal.producto(martillo)["stock"] == 5
    db.guardar_archivo("logo", b"\x89PNG\x00binario", "image/png")   # datos binarios
    assert principal.archivo("logo") == b"\x89PNG\x00binario"
    db.evento("admin", "prueba.red", "desde la terminal")
    assert principal.bitacora(limite=1)[0]["terminal"] == config.TERMINAL
    assert [t["terminal"].split(" ")[0] for t in servidor_.terminales()] == ["CAJA-2"]
    db.cerrar()


def test_cada_pc_tiene_su_almacen_e_impresora(servidor, monkeypatch):
    servidor_, principal = servidor
    principal.guardar_ajustes(ticket_ancho=80, empresa_lema="Para todos")
    db = terminal(servidor_)
    monkeypatch.setattr(config, "TERMINAL", "CAJA-2")
    db.guardar_ajustes(ticket_ancho=58, empresa_lema="Cambio general")
    assert db.ajustes()["ticket_ancho"] == 58 and db.ajuste("ticket_ancho") == 58
    monkeypatch.setattr(config, "TERMINAL", "CAJA-PRINCIPAL")
    otra = principal.ajustes()
    assert otra["ticket_ancho"] == 80 and otra["empresa_lema"] == "Cambio general"
    db.cerrar()


def test_clave_equivocada_o_servidor_apagado(servidor):
    servidor_, _ = servidor
    with pytest.raises(red.ErrorRed, match="clave"):
        red.ConexionRemota("127.0.0.1", "OTRA-CLAV", servidor_.puerto)
    assert red.probar("127.0.0.1", CLAVE.lower(), servidor_.puerto)["nombre"] == "CAJA-PRINCIPAL"
    with pytest.raises(red.ErrorRed, match="Sin conexión"):
        red.ConexionRemota("127.0.0.1", CLAVE, 1, espera=1)


def test_dos_cajas_vendiendo_a_la_vez_no_repiten_numero(servidor):
    servidor_, principal = servidor
    producto = inventario.crear_producto(principal, {"codigo": "C1", "nombre": "Clavo", "precio": 1},
                                         stock_inicial=[{"almacen_id": 1, "cantidad": 1000}])
    errores, ids = [], []

    def caja(nombre):
        db = terminal(servidor_, nombre)
        try:
            for _ in range(8):
                ids.append(ventas.registrar_venta(db, [item(db, producto, 1)], [{"metodo": "efectivo", "monto": 1}]))
        except Exception as e:   # noqa: BLE001 - se informa abajo
            errores.append(e)
        finally:
            db.cerrar()

    hilos = [threading.Thread(target=caja, args=(f"CAJA-{n}",)) for n in range(3)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()
    assert not errores, errores
    numeros = [v["numero"] for v in ventas.listar(principal)]
    assert len(numeros) == 24 and len(set(numeros)) == 24
    assert principal.producto(producto)["stock"] == 1000 - 24


def test_una_terminal_que_se_cae_no_bloquea_a_las_demas(servidor):
    servidor_, principal = servidor
    con = red.ConexionRemota("127.0.0.1", CLAVE, servidor_.puerto)
    con.execute("BEGIN IMMEDIATE")
    con.execute("INSERT INTO marcas (nombre) VALUES ('Fantasma')")
    assert con.in_transaction
    servidor_.limpiar(time.time() + red.INACTIVA_EN_TRANSACCION + 1)   # pasó el tiempo: se deshace
    principal.guardar_ajustes(empresa_lema="Sigue funcionando")          # la principal escribe sin esperar
    assert not principal._valor("SELECT 1 FROM marcas WHERE nombre = 'Fantasma'")
    servidor_.limpiar(time.time() + red.INACTIVA + 1)
    assert not servidor_.sesiones
    # La terminal vuelve: abre otra sesión sola si no estaba en medio de una operación
    con.in_transaction = False
    assert con.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0] == 1


def test_el_resto_del_motor_en_red(servidor):
    servidor_, principal = servidor
    db = terminal(servidor_)
    # SUNAT (modo de prueba) y restaurante desde la terminal
    db.guardar_ajustes(sunat_activo=True, sunat_proveedor="prueba", empresa_ruc="20100070970")
    ajustes = db.ajustes()
    producto = inventario.crear_producto(db, {"codigo": "P1", "nombre": "Pintura", "precio": 40},
                                         stock_inicial=[{"almacen_id": 1, "cantidad": 3}])
    venta_id = ventas.registrar_venta(db, [item(db, producto, 1)], [{"metodo": "efectivo", "monto": 40}],
                                      tipo="boleta", ajustes=ajustes)
    sunat.procesar(db, ajustes)
    assert sunat.de_venta(principal, venta_id)["estado"] == "aceptado"
    restaurante.preparar(db)
    mesa = restaurante.mesas(db)[0]
    pedido = restaurante.abrir_pedido(db, "mesa", mesa["id"], 2)
    assert restaurante.mesas(principal)[0]["pedido_id"] == pedido
    with pytest.raises(NoPermitido):
        db.copiar_a("respaldo.db")                    # los respaldos se hacen en la principal
    with pytest.raises(sqlite3.OperationalError):
        db._consultar("ATTACH DATABASE 'x.db' AS x")  # nada de tocar archivos desde la red
    db.cerrar()


def test_version_distinta_avisa(servidor, monkeypatch):
    servidor_, _ = servidor
    from nucleo import basedatos
    monkeypatch.setattr(basedatos, "VERSION_ESQUEMA", basedatos.VERSION_ESQUEMA - 1)
    with pytest.raises(ConnectionError, match="actualiza esta PC"):
        terminal(servidor_)


def test_configuracion_de_la_terminal(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATOS_DIR", str(tmp_path))
    assert red.leer_conexion()["modo"] == "local"
    red.guardar_conexion(modo="terminal", servidor="192.168.1.10", clave=CLAVE)
    assert red.leer_conexion() == {"modo": "terminal", "servidor": "192.168.1.10", "clave": CLAVE,
                                   "puerto": red.PUERTO}
    clave = red.nueva_clave()
    assert len(clave) == 9 and clave[4] == "-" and not set(clave) & set("O0I1L")
    assert isinstance(red.ips_locales(), list)


def test_la_app_como_terminal_y_como_principal(servidor, monkeypatch, tmp_path):
    from test_interfaz import _crear_app
    servidor_, principal = servidor
    monkeypatch.setattr(config, "DATOS_DIR", str(tmp_path))          # conexion.json propio de la terminal
    remota = terminal(servidor_)
    app = _crear_app(remota, monkeypatch)
    app.usuario, _ = remota.autenticar("admin", "Clave2026")
    app.mostrar_admin("panel")
    assert app.shell.red_chip.visible and "Conectada" in app.shell.red_texto.value
    for clave in ("panel", "vender", "ventas", "caja", "clientes", "productos", "inventario", "compras", "reportes",
                  "ajustes"):
        app.ir(clave)
        assert app.seccion == clave
    ajustes = app.secciones["ajustes"]
    ajustes.mostrar("red")           # «Esta PC es una terminal»
    ajustes.mostrar("respaldo")      # los respaldos van en la principal
    app._respaldos_automaticos()     # en la terminal no hace nada
    app.mostrar_conexion()
    assert app.vista == "conexion"
    app.conectar("127.0.0.1", CLAVE, servidor_.puerto)
    assert red.leer_conexion()["modo"] == "terminal" and red.leer_conexion()["servidor"] == "127.0.0.1"
    app.page.loop.close()
    # La PC principal compartiendo sus datos
    app2 = _crear_app(principal, monkeypatch)
    app2.usuario, _ = principal.autenticar("admin", "Clave2026")
    red.encender_servidor(principal.ruta, CLAVE, puerto=0)
    try:
        app2.mostrar_admin("ajustes")
        app2.secciones["ajustes"].mostrar("red")
        assert app2.shell.red_chip.visible and "PC principal" in app2.shell.red_texto.value
    finally:
        red.apagar_servidor()
        app2.page.loop.close()
