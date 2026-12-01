"""Prueba de humo de la interfaz: construye cada pantalla y diálogo con datos de ejemplo (sin ventana) y recorre
los flujos principales (asistente, venta completa, compra, toma de inventario, caja y roles).

Detecta parámetros inválidos de Flet, errores de nombres y fallas al pintar con datos reales.
"""

import asyncio

import flet as ft
import pytest
from conftest import item

from nucleo import compras, inventario, ventas
from nucleo.basedatos import BaseDatos


class _Ventana:
    def __init__(self):
        self.full_screen = False
        self.maximized = False
        self.prevent_close = False
        self.on_event = None

    async def destroy(self):
        pass


class PaginaFalsa:
    """Lo mínimo de ft.Page que usa la app."""

    def __init__(self):
        self.web = True
        self.window = _Ventana()
        self.dialogos = []
        self.loop = asyncio.new_event_loop()
        self.tareas = []
        self.theme_mode = ft.ThemeMode.LIGHT
        self.overlay = []
        self.bgcolor = None
        self.height = 900

    def add(self, *controles):
        self.controles = controles

    def update(self, *_):
        pass

    def show_dialog(self, dialogo):
        assert isinstance(dialogo, (ft.AlertDialog, ft.SnackBar, ft.DatePicker)), type(dialogo)
        dialogo.open = True
        self.dialogos.append(dialogo)

    def run_task(self, funcion, *args):
        self.tareas.append((funcion, args))


def correr(app, corrutina):
    return app.page.loop.run_until_complete(corrutina)


def ultimo_dialogo(app):
    abiertos = [d for d in app.page.dialogos if isinstance(d, ft.AlertDialog) and d.open]
    return abiertos[-1] if abiertos else None


def textos_avisos(app):
    return [d.content.controls[1].value for d in app.page.dialogos if isinstance(d, ft.SnackBar)]


def _crear_app(db, monkeypatch):
    import interfaz.app as modulo
    monkeypatch.setattr(modulo, "BaseDatos", lambda *a, **k: db)
    pagina = PaginaFalsa()
    aplicacion = modulo.App(pagina)

    def sincronico(trabajo, al_terminar=None, al_fallar=None):
        try:
            resultado = trabajo()
        except Exception as e:
            if al_fallar:
                al_fallar(e)
            else:
                raise
            return
        if al_terminar:
            al_terminar(resultado)
    aplicacion.en_segundo_plano = sincronico
    aplicacion.despachar = lambda funcion, *args: funcion(*args)
    return aplicacion


@pytest.fixture
def app(db, martillo, jarabe, cliente, proveedor, monkeypatch):
    db.guardar_ajustes(empresa_nombre="Ferretería El Constructor", empresa_ruc="20601234567", usar_lotes=True,
                       ticket_abrir=False, exigir_caja_abierta=True)
    db.crear_usuario("admin", "Rosa Mamani", "admin", "Clave2026")
    caja = ventas.abrir_caja(db, "admin", 100)
    ventas.registrar_venta(db, [item(db, martillo, 2)], [{"metodo": "efectivo", "monto": 60, "recibido": 60}],
                           caja_id=caja, usuario="admin")
    ventas.registrar_venta(db, [item(db, jarabe, 1)], [], cliente_id=cliente, caja_id=caja, usuario="admin")
    compras.registrar_compra(db, proveedor, [{"producto_id": martillo, "cantidad": 3, "costo": 19}], num_doc="F1-9",
                             pagos=[{"metodo": "transferencia", "monto": 20}])
    db.guardar_presentaciones(martillo, [{"nombre": "Caja x 6", "factor": 6, "precio": 150, "barras": "17750000000014"}])
    aplicacion = _crear_app(db, monkeypatch)
    cuenta, _ = db.autenticar("admin", "Clave2026")
    aplicacion.usuario = cuenta
    aplicacion.mostrar_admin("panel")
    yield aplicacion
    aplicacion.page.loop.close()


def test_asistente_de_primer_arranque(tmp_path, monkeypatch):
    db = BaseDatos(str(tmp_path / "nuevo.db"))
    aplicacion = _crear_app(db, monkeypatch)
    correr(aplicacion, aplicacion.iniciar())
    from interfaz.bienvenida import Bienvenida
    asistente = aplicacion.raiz.content and Bienvenida(aplicacion)
    asistente._elegir_rubro("farmacia")
    asistente._mover(1)
    assert asistente.paso == 1   # elegir el rubro no necesita validación
    asistente._mover(1)
    assert asistente.error.visible   # falta el nombre
    asistente.nombre.value = "Botica Santa Rosa"
    asistente.ruc.value = "20131312955"
    asistente._mover(1)
    assert asistente.paso == 2
    asistente.regimen.value = "exonerado"
    asistente._regimen()
    asistente._mover(1)
    asistente.admin_nombre.value = "Carla Huamán"
    asistente.admin_usuario.value = "carla"
    asistente.admin_clave.value = asistente.admin_repetir.value = "Botica2026"
    asistente._finalizar()
    assert db.hay_usuarios() and aplicacion.usuario["usuario"] == "carla"
    assert db.ajuste("impuesto_pct") == 0 and db.ajuste("usar_lotes") is True
    assert len(db.productos()) == len(__import__("nucleo.config", fromlist=["x"]).RUBROS["farmacia"]["ejemplos"])
    assert aplicacion.vista == "admin"
    db.cerrar()
    aplicacion.page.loop.close()


def test_inicio_de_sesion(app):
    from interfaz.acceso import PantallaAcceso
    app.cerrar_sesion()
    pantalla = PantallaAcceso(app)
    pantalla.usuario.value, pantalla.contrasena.value = "admin", "mala"
    correr(app, pantalla._entrar())
    assert pantalla.error.visible and app.usuario is None
    pantalla.contrasena.value = "Clave2026"
    correr(app, pantalla._entrar())
    assert app.usuario and app.vista == "admin"


def _problemas_de_diseno(control, ruta="", vistos=None):
    """Combinaciones que Flutter no puede dibujar (área gris): una fila con wrap y un hijo expandible."""
    vistos = vistos if vistos is not None else set()
    if control is None or id(control) in vistos or not isinstance(control, ft.Control):
        return []
    vistos.add(id(control))
    problemas = []
    hijos = list(getattr(control, "controls", None) or [])
    if isinstance(control, ft.Row) and control.wrap and any(getattr(h, "expand", None) for h in hijos):
        problemas.append(f"{ruta}/Row(wrap) con hijo expand")
    for atributo in ("content", "title"):
        hijo = getattr(control, atributo, None)
        if isinstance(hijo, ft.Control):
            hijos.append(hijo)
    for n, hijo in enumerate(hijos):
        problemas += _problemas_de_diseno(hijo, f"{ruta}/{type(control).__name__}[{n}]", vistos)
    return problemas


def test_todas_las_secciones(app):
    for clave in ("panel", "vender", "ventas", "caja", "clientes", "productos", "inventario", "compras",
                  "proveedores", "reportes", "ajustes"):
        app.ir(clave)
        assert app.seccion == clave
        assert not _problemas_de_diseno(app.secciones[clave].control), clave


def test_venta_completa_en_el_punto_de_venta(app, db, martillo, jarabe, cliente):
    app.ir("vender")
    v = app.secciones["vender"]
    v.buscar.value = "martillo"
    v.pintar_productos()
    assert any(isinstance(c, ft.Container) for c in v.grilla.controls)
    v.buscar.value = "2*7750000000017"
    correr(app, v._enter())
    assert v.carrito and v.carrito[0]["cantidad"] == 2
    v.buscar.value = "17750000000014"   # presentación «Caja x 6»: descuenta 6 unidades
    correr(app, v._enter())
    v._cambiar_cantidad(v.carrito[0], 1)
    v._editar_linea(v.carrito[0])
    correr(app, ultimo_dialogo(app).actions[-1].on_click())
    v._descuento_global()
    app.cerrar_dialogo()
    v._buscar_cliente()
    v._elegir_cliente(db.cliente(cliente))
    v._poner_en_espera()
    assert not v.carrito and v.en_espera
    v._retomar(0)
    assert v.carrito and v.cliente["id"] == cliente
    correr(app, v._cotizar())
    v.cobrar()
    from interfaz.vender import DialogoCobro
    cobro = DialogoCobro(v, app.caja())
    cobro.abrir()
    cobro.recibido.value = "500"
    cobro._calcular()
    for metodo in ("tarjeta", "credito", "efectivo"):
        cobro.metodo = metodo
        cobro._pintar()
    antes = len(ventas.listar(db))
    correr(app, cobro._confirmar())
    assert not cobro.error.visible, cobro.error.value
    assert len(ventas.listar(db)) == antes + 1 and not v.carrito
    assert "Venta registrada" in ultimo_dialogo(app).title.controls[1].value
    v.tecla(ft.KeyboardEvent(key="F9", shift=False, ctrl=False, alt=False, meta=False)) \
        if False else None   # el teclado se prueba en test_teclado


def test_teclado_y_caja_cerrada(app, db):
    app.ir("vender")
    v = app.secciones["vender"]
    app.cerrar_dialogos()

    class Tecla:
        def __init__(self, key):
            self.key, self.ctrl, self.shift, self.alt, self.meta = key, False, False, False, False
    for tecla in ("F2", "F4", "Escape", "F6", "F8", "F9"):
        app.cerrar_dialogos()
        correr(app, v.tecla(Tecla(tecla)))
    ventas.cerrar_caja(db, app.caja()["id"], 0, "admin")
    v.recargar()
    v.agregar(db.productos()[0])
    v.cobrar()   # sin caja: pide abrirla
    assert ultimo_dialogo(app).title.controls[1].value == "Abrir caja"


def test_dialogos_de_productos_e_inventario(app, db, martillo, jarabe):
    from interfaz import productos as ui
    app.ir("productos")
    vista = app.secciones["productos"]
    for filtro in ("bajo", "agotados", "inactivos", "todos", "activos"):
        vista.filtro.selected = [filtro]
        vista.pintar()
    ficha = ui.FichaProducto(app, None, vista._guardado)
    ficha.abrir()
    for pestana in ("precios", "inventario", "general"):
        ficha.pestana = pestana
        ficha._mostrar_pestana()
    ficha.nombre.value = "Wincha 5 m"
    ficha.precio.value = "18.5"
    ficha.costo.value = "11"
    ficha._margen_desde_precio()
    ficha.margen.value = "40"
    ficha._precio_desde_margen()
    ficha._generar_barras()
    ficha._agregar_presentacion()
    ficha.presentaciones[0].update(nombre="Caja x 10", factor="10", precio="160")
    ficha.stock_inicial.value = "12"
    correr(app, ficha._guardar())
    nuevo, _ = db.producto_por_codigo(ficha.barras.value)
    assert nuevo and nuevo["stock"] == 12 and nuevo["precio"] == pytest.approx(18.33)
    editar = ui.FichaProducto(app, db.producto(jarabe), vista._guardado)
    editar.abrir()
    editar.pestana = "inventario"
    editar._mostrar_pestana()
    correr(app, editar._guardar())
    ui.dialogo_kardex(app, db.producto(martillo))
    ui.dialogo_ajuste(app, db.producto(jarabe), vista.refrescar)
    ui.dialogo_ajuste(app, None)
    ui.dialogo_etiquetas(app, db.productos())
    ui.dialogo_categoria(app, None, lambda _: None)
    vista._etiquetas()
    app.ir("inventario")
    inv = app.secciones["inventario"]
    for clave, _ in __import__("interfaz.inventario", fromlist=["x"]).VISTAS:
        inv.vista = clave
        inv._mostrar()
    inv._nuevo_conteo()
    conteo_id = inventario.crear_conteo(db, 1, "admin")
    inv._abrir_conteo({"id": conteo_id})
    inv.conteo_escaner.value = "7750000000017"
    correr(app, inv._escaneo())
    assert inv.conteo_valores[martillo] == 1
    inv._guardar_conteo()
    inv._aplicar_conteo()
    correr(app, ultimo_dialogo(app).actions[-1].on_click())
    assert db.producto(martillo)["stock"] == 1


def test_compras_caja_ventas_y_contactos(app, db, martillo, jarabe, cliente, proveedor):
    app.ir("compras")
    vista = app.secciones["compras"]
    vista.nueva(proveedor)
    from interfaz.compras import DetalleCompra, NuevaCompra, dialogo_pago_compra
    editor = NuevaCompra(app, proveedor, vista._volver)
    editor._agregar(db.producto(martillo))
    editor._agregar(db.producto(jarabe))
    editor.lineas[0]["cantidad"].value = "5"
    editor.lineas[0]["costo"].value = "20"
    editor.lineas[1]["cantidad"].value = "2"
    editor.lineas[1]["costo"].value = "8"
    correr(app, editor._registrar())
    assert editor.error.visible   # falta el lote del jarabe
    editor.lineas[1]["lote"].value = "L9"
    editor.metodo.value = "credito"
    editor._metodo_cambiado()
    correr(app, editor._registrar())
    compra = compras.listar(db)[0]
    assert compra["saldo"] == compra["total"]
    DetalleCompra(app, compra["id"]).abrir()
    dialogo_pago_compra(app, compra)
    app.ir("caja")
    caja = app.secciones["caja"]
    caja._movimiento("egreso")
    caja._cerrar(ventas.resumen_caja(db, app.caja()["id"]))
    caja._detalle(ventas.cajas(db)[0])
    app.ir("ventas")
    from interfaz.ventas import DetalleVenta
    venta = ventas.listar(db)[0]
    DetalleVenta(app, venta["id"]).abrir()
    detalle = DetalleVenta(app, venta["id"], app.secciones["ventas"].refrescar)
    detalle._anular()
    from interfaz.contactos import FichaCliente, FichaProveedor, dialogo_cobro
    app.ir("clientes")
    clientes = app.secciones["clientes"]
    clientes._abrir(db.cliente(cliente))
    dialogo_cobro(app, db.cliente(cliente))
    ficha = FichaCliente(app, None)
    ficha.tipo_doc.value, ficha.num_doc.value, ficha.nombre.value = "RUC", "20131312954", "Mala S.A.C."
    correr(app, ficha._guardar())
    assert ficha.error.visible
    ficha.num_doc.value = "20131312955"
    correr(app, ficha._guardar())
    app.ir("proveedores")
    app.secciones["proveedores"]._abrir(db.proveedor(proveedor))
    FichaProveedor(app, db.proveedor(proveedor)).abrir()


def test_reportes_y_ajustes(app):
    app.ir("reportes")
    rep = app.secciones["reportes"]
    for clave in rep.tipos_permitidos:
        rep._elegir(clave)
        rep.generar()
        assert rep.reporte is not None and rep.reporte.tipo == clave
    app.ir("ajustes")
    from interfaz.ajustes import APARTADOS
    app.db._ejecutar("INSERT INTO bitacora (fecha, usuario, accion, detalle, terminal) VALUES "
                     "('2026-12-01 10:00:00', 'admin', 'venta', 'desde otra caja', 'CAJA-2')")
    ajustes = app.secciones["ajustes"]
    for clave, _, _ in APARTADOS:
        ajustes.mostrar(clave)
    ajustes._usuario(None)
    ajustes._almacen(None)
    ajustes._unidad(None)
    ajustes._exportar()


@pytest.mark.parametrize("rol", ["cajero", "almacen", "supervisor"])
def test_cada_rol_ve_lo_suyo(app, db, rol):
    from nucleo import config
    db.crear_usuario(f"u_{rol}", f"Usuario {rol}", rol, "Clave2026")
    cuenta, _ = db.autenticar(f"u_{rol}", "Clave2026")
    app.cerrar_sesion()
    app.iniciar_sesion(cuenta)
    assert app.seccion == ("vender" if rol == "cajero" else "panel")
    for clave in config.SECCIONES_TODAS:
        app.ir(clave)
        modulo = config.seccion_de_modulo(clave)
        visible = clave in config.PERMISOS[rol] and (modulo is None or modulo in config.modulos_activos(app.ajustes))
        assert app.seccion == clave if visible else app.seccion != clave, clave
    if rol == "cajero":
        assert not app.puede("ver_costos") and not app.puede("anular")


def test_sin_importaciones_dinamicas():
    """PyInstaller solo empaqueta los módulos que ve importados: importlib o __import__ rompen el .exe."""
    import pathlib
    raiz = pathlib.Path(__file__).resolve().parent.parent / "src"
    dinamicas = [f"{ruta.relative_to(raiz)}:{n}" for ruta in raiz.rglob("*.py")
                 for n, linea in enumerate(ruta.read_text(encoding="utf-8").splitlines(), 1)
                 if "importlib" in linea or "__import__(" in linea]
    assert not dinamicas, dinamicas


def test_cada_seccion_tiene_su_modulo(app):
    from interfaz.app import SECCIONES
    for clave, *_ in SECCIONES:
        assert app._crear_seccion(clave).control is not None


def test_asistente_se_puede_repetir_tras_un_fallo(tmp_path, monkeypatch):
    """Si algo falla después de crear al administrador, volver a pulsar «Empezar» debe funcionar."""
    db = BaseDatos(str(tmp_path / "otro.db"))
    aplicacion = _crear_app(db, monkeypatch)
    from interfaz.bienvenida import Bienvenida
    asistente = Bienvenida(aplicacion)
    asistente.nombre.value = "Bodega Don Lucho"
    asistente.admin_nombre.value, asistente.admin_usuario.value = "Lucho Pérez", "lucho"
    asistente.admin_clave.value = asistente.admin_repetir.value = "Bodega2026"
    asistente.paso = 3
    original = aplicacion.iniciar_sesion
    aplicacion.iniciar_sesion = lambda cuenta: (_ for _ in ()).throw(RuntimeError("falla simulada"))
    with pytest.raises(RuntimeError):
        asistente._finalizar()
    aplicacion.iniciar_sesion = original
    asistente._finalizar()
    assert aplicacion.usuario["usuario"] == "lucho" and aplicacion.vista == "admin"
    assert not asistente.error.visible
    db.cerrar()
    aplicacion.page.loop.close()


# ── Guías de uso ──

class _Tecla:
    def __init__(self, key, ctrl=False):
        self.key, self.ctrl, self.shift, self.alt, self.meta = key, ctrl, False, False, False


def _foto(raiz):
    """Las propiedades que la guía toca, de todos los controles del árbol."""
    from interfaz.guia import _hijos
    foto, pila, vistos = {}, [raiz], set()
    while pila:
        nodo = pila.pop()
        if id(nodo) in vistos:
            continue
        vistos.add(id(nodo))
        foto[id(nodo)] = tuple(repr(getattr(nodo, a, None)) for a in ("opacity", "bgcolor", "shadow"))
        pila.extend(_hijos(nodo))
    return foto


def _con_restaurante(app, db):
    """Activa todos los módulos (restaurante incluido, con sus mesas)."""
    from nucleo import config, restaurante
    db.guardar_ajustes(modulos=list(config.MODULOS))
    restaurante.preparar(db)
    app.aplicar_marca()


def test_cada_vista_tiene_su_guia_y_sus_zonas(app, db):
    from interfaz.app import SECCIONES
    from interfaz.guia import GUIAS
    _con_restaurante(app, db)
    for clave, *_ in SECCIONES:
        app.ir(clave)
        vista = app.secciones[clave]
        assert clave in GUIAS, clave
        zonas = getattr(vista, "zonas", {})
        faltan = [p.zona for p in GUIAS[clave][2] if p.zona and p.zona not in zonas]
        assert not faltan, (clave, faltan)
        assert all(isinstance(c, ft.Container) for c in zonas.values()), clave
        assert not _problemas_de_diseno(vista.control), clave


def test_la_guia_resalta_y_deja_todo_como_estaba(app, db):
    from interfaz.app import SECCIONES
    from interfaz.guia import ATENUADO
    _con_restaurante(app, db)
    for clave, *_ in SECCIONES:
        app.ir(clave)
        antes = _foto(app.raiz)
        assert app.guia.iniciar(clave), clave
        assert app.guia.activa and app.page.overlay == [app.guia.capa]
        assert app.guia.pasos[0][1] is None     # primero, para qué sirve la vista
        for n, (paso, control) in enumerate(app.guia.pasos):
            assert app.guia.i == n
            if control is not None:              # el componente se ilumina con su anillo…
                assert control.shadow and len(control.shadow) == 2, (clave, paso.zona)
                assert app.raiz.content.opacity != ATENUADO
            else:                                # …o, sin componente, se atenúa todo
                assert app.raiz.content.opacity == ATENUADO
            app.guia.siguiente()
        assert not app.guia.activa and app.page.overlay == []
        assert _foto(app.raiz) == antes, clave
        assert clave in db.guias("admin")["vistas"]


def test_recorrido_general_y_teclado(app, db):
    assert app.guia.iniciar("general")
    zonas = [p.zona for p, _ in app.guia.pasos]
    assert "menu:vender" in zonas and "ayuda" in zonas and len(zonas) == 16
    correr(app, app._tecla(_Tecla("Arrow Right")))
    correr(app, app._tecla(_Tecla("Arrow Right")))
    assert app.guia.i == 2
    correr(app, app._tecla(_Tecla("Arrow Left")))
    assert app.guia.i == 1
    correr(app, app._tecla(_Tecla("F1")))         # los atajos no actúan con la guía en pantalla
    assert app.seccion == "panel" and app.guia.activa
    correr(app, app._tecla(_Tecla("Escape")))
    assert not app.guia.activa and "general" in db.guias("admin")["vistas"]


def test_guias_automaticas_la_primera_vez(app, db):
    app.page.tareas.clear()
    app.cerrar_sesion()
    app.iniciar_sesion(db.autenticar("admin", "Clave2026")[0])
    programadas = [args[0] for funcion, args in app.page.tareas if funcion == app.guia._mostrar_luego]
    assert programadas == ["general"]             # el recorrido va antes que las guías de cada vista
    correr(app, app.guia._mostrar_luego("general"))
    assert app.guia.activa and app.guia.automatica
    app.page.tareas.clear()
    while app.guia.activa:
        app.guia.siguiente()
    programadas = [args[0] for funcion, args in app.page.tareas if funcion == app.guia._mostrar_luego]
    assert programadas == ["panel"]               # termina el recorrido: sigue la guía de la vista
    correr(app, app.guia._mostrar_luego("panel"))
    assert app.guia.clave == "panel"
    app.guia.no_mostrar_mas()
    assert not app.guia.activa and db.guias("admin")["automaticas"] is False
    app.page.tareas.clear()
    app.ir("productos")
    assert not [f for f, _ in app.page.tareas if f == app.guia._mostrar_luego]
    app.guia.reiniciar()
    assert db.guias("admin") == {"vistas": [], "automaticas": True}


def test_un_enter_durante_la_guia_no_cobra(app, db):
    app.ir("vender")
    v = app.secciones["vender"]
    v.agregar(db.productos()[0])
    app.cerrar_dialogos()
    assert app.guia.iniciar("vender")
    correr(app, v._enter())
    assert not app.hay_dialogo() and v.hay_venta()
    app.guia.cerrar()


def test_el_cajero_solo_ve_lo_suyo_en_el_recorrido(app, db):
    db.crear_usuario("caja1", "Pedro Quispe", "cajero", "Clave2026")
    app.cerrar_sesion()
    app.iniciar_sesion(db.autenticar("caja1", "Clave2026")[0])
    assert app.guia.iniciar("general")
    zonas = {p.zona for p, _ in app.guia.pasos}
    assert "menu:vender" in zonas and "menu:ajustes" not in zonas and "menu:reportes" not in zonas
    app.guia.cerrar()
    assert db.guias("caja1")["vistas"] == ["general"] and db.guias("admin")["vistas"] == []


# ── Facturación electrónica e inicio de sesión ──

def _activar_sunat(app, db, **extra):
    from test_sunat import RUC_EMISOR
    db.guardar_ajustes(empresa_ruc=RUC_EMISOR, sunat_activo=True, sunat_proveedor="prueba", ticket_abrir=True,
                       **extra)
    app.aplicar_marca()


def test_boleta_electronica_desde_el_punto_de_venta(app, db, martillo, cliente):
    from interfaz.vender import DialogoCobro
    from nucleo import sunat
    _activar_sunat(app, db)
    assert "menu:electronicos" in app.shell.zonas and app.shell.sunat_chip.visible
    app.ir("vender")
    v = app.secciones["vender"]
    app.cerrar_dialogos()
    v.tipo = "boleta"
    v.agregar(db.producto(martillo))
    v.carrito[0].update(precio=750.0, manual=True)   # más de S/ 700: necesita al cliente identificado
    v.cobrar()
    assert any("DNI" in t for t in textos_avisos(app))
    app.cerrar_dialogos()
    v._elegir_cliente(db.cliente(cliente))
    v.carrito[0].update(precio=28.0, manual=False)
    v.pintar_venta()
    assert v.sunat_chip.content is not None   # «Electrónica · modo de prueba»
    cobro = DialogoCobro(v, app.caja())
    cobro.abrir()
    correr(app, cobro._confirmar())
    assert not cobro.error.visible, cobro.error.value
    venta = ventas.listar(db)[0]
    fila = sunat.de_venta(db, venta["id"])
    assert fila["estado"] == "aceptado" and fila["hash"]          # se envió al registrar (en segundo plano)
    assert "aceptado" in app.shell.sunat_texto.value.lower() or "al día" in app.shell.sunat_texto.value
    # Comprobantes SUNAT
    app.ir("electronicos")
    vista = app.secciones["electronicos"]
    assert vista.lista and vista.lista[0]["documento"] == venta["documento"]
    for filtro in ("por_enviar", "problemas", "aceptados", "bajas", "todos"):
        vista.filtro.selected = [filtro]
        vista.pintar()
    vista.detalle(vista.lista[0])
    assert ultimo_dialogo(app) is not None
    app.cerrar_dialogos()
    vista.enviar_todo()
    # Detalle de la venta y anulación con nota de crédito
    from interfaz.ventas import DetalleVenta
    detalle = DetalleVenta(app, venta["id"])
    detalle.abrir()
    detalle._imprimir("a4")
    detalle._imprimir("ticket")
    detalle._anular()
    dialogo = ultimo_dialogo(app)
    assert "Anular" in dialogo.title.controls[1].value
    descripcion = next(c for c in dialogo.content.content.controls if isinstance(c, ft.TextField))
    descripcion.value = "El cliente devolvió el producto"
    correr(app, dialogo.actions[-1].on_click())
    assert ventas.obtener(db, venta["id"])["estado"] == "anulada"
    nota = sunat.notas_de_venta(db, venta["id"])[0]
    assert nota["documento"] == "BC01-000001" and nota["estado"] == "aceptado"
    DetalleVenta(app, venta["id"]).abrir()      # muestra el bloque SUNAT con la nota de crédito


def test_factura_al_credito_pide_la_fecha_de_pago(app, db, martillo):
    from interfaz.vender import DialogoCobro
    from test_sunat import RUC_CLIENTE
    _activar_sunat(app, db)
    empresa = db.guardar_cliente({"tipo_doc": "RUC", "num_doc": RUC_CLIENTE, "nombre": "Constructora S.A.C."})
    app.ir("vender")
    v = app.secciones["vender"]
    app.cerrar_dialogos()
    v._elegir_cliente(db.cliente(empresa))
    v.tipo = "factura"
    v.agregar(db.producto(martillo))
    cobro = DialogoCobro(v, app.caja())
    cobro.abrir()
    cobro.metodo = "credito"
    cobro._pintar()
    correr(app, cobro._confirmar())
    assert not cobro.error.visible, cobro.error.value
    assert ventas.listar(db)[0]["vence"]


def test_ajustes_de_facturacion_y_de_inicio_de_sesion(app, db):
    app.ir("ajustes")
    aj = app.secciones["ajustes"]
    aj.mostrar("facturacion")
    aj.mostrar("acceso")
    from interfaz.acceso import vista_previa_fondo
    for fondo in ("aurora", "imagen", "solido"):
        assert vista_previa_fondo(app, fondo, 0.4) is not None


def test_pantalla_de_inicio_animada(app, db):
    from interfaz.acceso import PantallaAcceso
    for fondo in ("aurora", "solido"):
        db.guardar_ajustes(login_fondo=fondo, login_animaciones=fondo == "aurora")
        app.recargar_ajustes()
        app.cerrar_sesion()
        pantalla = app.raiz.content and PantallaAcceso(app)
        pantalla.usuario.value, pantalla.contrasena.value = "admin", "mala"
        correr(app, pantalla._entrar())
        assert pantalla.error.visible and app.usuario is None
        pantalla.contrasena.value = "Clave2026"
        correr(app, pantalla._entrar())
        assert app.usuario and app.vista == "admin"
    assert db.ajustes()["login_ultimo_usuario"] == "admin"
    assert PantallaAcceso(app).usuario.value == "admin"     # recuerda el último usuario de este equipo


# ── Restaurante ──

def test_restaurante_de_la_mesa_a_la_caja(app, db, cliente):
    from interfaz.restaurante import CuentaMesa, PedidoVista
    from interfaz.vender import DialogoCobro
    from nucleo import inventario, restaurante
    _con_restaurante(app, db)
    db.guardar_ajustes(restaurante_mozos=["Juan", "Rosa"], restaurante_imprimir_comandas=True)
    app.recargar_ajustes()
    lomo = inventario.crear_producto(db, {"codigo": "L1", "nombre": "Lomo saltado", "precio": 22, "tipo": "servicio",
                                          "area": "cocina"})
    jugo = inventario.crear_producto(db, {"codigo": "J9", "nombre": "Jugo", "precio": 6, "tipo": "servicio",
                                          "area": "bar"})
    assert "menu:mesas" in app.shell.zonas and "menu:cocina" in app.shell.zonas
    app.ir("mesas")
    mesas = app.secciones["mesas"]
    assert len(mesas.grilla.controls) == 10
    # Abrir la Mesa 1 desde su diálogo
    primera = restaurante.mesas(db)[0]
    mesas._abrir_mesa(primera)
    correr(app, ultimo_dialogo(app).actions[-1].on_click())
    vista = mesas.pedido_vista
    assert isinstance(vista, PedidoVista) and mesas.control.content is vista.control
    vista.agregar(db.producto(lomo))
    vista.agregar(db.producto(lomo))
    vista.agregar(db.producto(jugo))
    assert vista.p["por_enviar"] == 2 and vista.p["total"] == 50
    vista._editar_item(vista.p["items"][0])              # notas rápidas y cantidad
    app.cerrar_dialogos()
    vista.cobrar()                                       # con platos sin enviar no deja cobrar
    assert any("sin enviar" in t for t in textos_avisos(app))
    vista.enviar_a_cocina()
    assert vista.p["por_enviar"] == 0
    # Cocina
    app.ir("cocina")
    cocina = app.secciones["cocina"]
    assert len(cocina.tablero.controls) == 2           # comanda de cocina y comanda de bar
    grupo = restaurante.cocina(db, "cocina")[0]
    cocina._todos(grupo, "preparando")
    cocina._todos(restaurante.cocina(db, "cocina")[0], "listo")
    cocina._despachar(restaurante.cocina(db, "cocina")[0])
    assert len(restaurante.cocina(db)) == 1             # queda la del bar
    # De vuelta en la mesa: pre-cuenta y cobro por platos
    app.ir("mesas")
    vista = mesas.pedido_vista
    vista.precuenta()
    assert vista.p["estado"] == "cuenta"
    vista.dividir()
    app.cerrar_dialogos()
    lomo_item = next(i for i in vista.p["items"] if i["descripcion"] == "Lomo saltado")
    cuenta = CuentaMesa(vista, restaurante.por_cobrar(db, vista.pedido_id, {lomo_item["id"]: 1}), app.caja())
    cuenta.elegir_comprobante()
    app.cerrar_dialogos()
    cobro = DialogoCobro(cuenta, app.caja())
    cobro.abrir()
    assert cobro.propina is not None                    # el restaurante ofrece registrar la propina
    cobro.propina.value = "2"
    correr(app, cobro._confirmar())
    assert not cobro.error.visible, cobro.error.value
    assert restaurante.pedido(db, vista.pedido_id)["pagado"] == 22
    movimientos = ventas.movimientos_de_caja(db, app.caja()["id"])
    assert any(m["concepto"].startswith("Propina") and m["monto"] == 2 for m in movimientos)
    # El resto con boleta a un cliente
    app.cerrar_dialogos()
    vista.refrescar()
    cuenta = CuentaMesa(vista, restaurante.por_cobrar(db, vista.pedido_id), app.caja())
    cuenta.cliente = db.cliente(cliente)
    cuenta.tipo = "boleta"
    cobro = DialogoCobro(cuenta, app.caja())
    cobro.abrir()
    correr(app, cobro._confirmar())
    assert not cobro.error.visible, cobro.error.value
    assert not restaurante.mesas(db)[0]["pedido_id"]    # la mesa quedó libre
    assert mesas.control.content is mesas.plano


def test_restaurante_para_llevar_mover_y_ajustes(app, db):
    from nucleo import inventario, restaurante
    _con_restaurante(app, db)
    inventario.crear_producto(db, {"codigo": "C1", "nombre": "Ceviche", "precio": 25, "tipo": "servicio",
                                   "area": "cocina"})
    app.ir("mesas")
    mesas = app.secciones["mesas"]
    mesas._nuevo_otro("delivery")
    dialogo = ultimo_dialogo(app)
    campos_ = [c for c in dialogo.content.content.controls[0].controls] + [dialogo.content.content.controls[1]]
    campos_[0].value, campos_[2].value = "Luis", "Jr. Ica 123"
    correr(app, dialogo.actions[-1].on_click())
    assert mesas.pedido_vista.p["tipo"] == "delivery"
    mesas.volver()
    assert len(mesas.otros.controls) == 1
    # Mover y unir desde un pedido de mesa
    m1, m2 = restaurante.mesas(db)[:2]
    p1 = restaurante.abrir_pedido(db, "mesa", m1["id"], 2)
    restaurante.abrir_pedido(db, "mesa", m2["id"], 2)
    mesas.abrir_pedido(p1)
    mesas.pedido_vista._mover()
    app.cerrar_dialogos()
    mesas.pedido_vista._unir()
    app.cerrar_dialogos()
    mesas.pedido_vista._editar()
    app.cerrar_dialogos()
    mesas.pedido_vista._anular_pedido()
    app.cerrar_dialogos()
    # Ajustes: módulos y restaurante
    app.ir("ajustes")
    aj = app.secciones["ajustes"]
    aj.mostrar("modulos")
    aj.mostrar("restaurante")
    aj._ambiente(None)
    app.cerrar_dialogos()
    aj._agregar_mesas(restaurante.ambientes(db)[0])
    app.cerrar_dialogos()
    # Ficha del producto con su receta
    app.ir("productos")
    from interfaz.productos import FichaProducto
    ficha = FichaProducto(app, db.productos()[0], lambda: None)
    ficha.abrir()
    ficha.pestana = "receta"
    ficha._mostrar_pestana()
    ficha._agregar_insumo(db.productos()[1])
    assert ficha.receta


# ── Módulos por rubro ──

def test_tienda_de_ropa_tallas_y_colores(app, db):
    from interfaz.productos import FichaProducto
    from nucleo import inventario, rubros
    db.guardar_ajustes(modulos=["variantes"])
    app.aplicar_marca()
    modelo = inventario.crear_producto(db, {"codigo": "JEAN", "nombre": "Jean clásico", "tipo": "modelo",
                                            "precio": 89}, costo=40)
    app.ir("productos")
    ficha = FichaProducto(app, db.producto(modelo), lambda: None)
    ficha.abrir()
    ficha.pestana = "tallas"
    ficha._mostrar_pestana()
    ficha._tallas_sugeridas("28 30 32")
    ficha._agregar_color("Azul")
    ficha._agregar_color("Negro")
    ficha.stock_variantes[("30", "Azul")].value = "5"
    correr(app, ficha._guardar())
    assert len(rubros.variantes(db, modelo)) == 6
    tallas, colores, celdas = rubros.matriz(db, modelo)
    assert celdas[("30", "Azul")]["stock"] == 5
    # En el punto de venta: el modelo abre la matriz y se elige la talla
    app.ir("vender")
    v = app.secciones["vender"]
    app.cerrar_dialogos()
    assert any(p["id"] == modelo for p in v._filtrados()) and not any(p.get("modelo_id") for p in v._filtrados())
    v.agregar(db.producto(modelo))
    assert "Jean clásico" in ultimo_dialogo(app).title.controls[1].value
    app.cerrar_dialogos()
    v.agregar(celdas[("30", "Azul")])
    assert v.carrito and v.carrito[0]["producto_id"] == celdas[("30", "Azul")]["id"]


def test_tecnologia_series_y_garantias(app, db, cliente):
    import json

    from interfaz.vender import DialogoCobro
    from nucleo import inventario
    db.guardar_ajustes(modulos=["series"])
    app.aplicar_marca()
    celular = inventario.crear_producto(db, {"codigo": "C9", "nombre": "Celular Z", "precio": 700, "atributos":
                                             json.dumps({"series": True, "garantia_meses": 12})},
                                        stock_inicial=[{"almacen_id": 1, "cantidad": 3}])
    app.ir("vender")
    v = app.secciones["vender"]
    app.cerrar_dialogos()
    v.agregar(db.producto(celular))                      # pide la serie
    dialogo = ultimo_dialogo(app)
    campo_serie = dialogo.content.content.controls[1]
    campo_serie.value = "IMEI-77"
    correr(app, dialogo.actions[-1].on_click())
    assert v.carrito[0]["series"] == ["IMEI-77"]
    v._elegir_cliente(db.cliente(cliente))
    cobro = DialogoCobro(v, app.caja())
    cobro.abrir()
    correr(app, cobro._confirmar())
    assert not cobro.error.visible, cobro.error.value
    app.ir("garantias")
    garantias = app.secciones["garantias"]
    garantias.buscar.value = "imei-77"
    garantias.pintar()
    assert "1 equipo vendido" in garantias.subtitulo.value


def test_farmacia_listas_y_libreria(app, db, martillo, cliente):
    import json

    from interfaz.contactos import FichaCliente
    from interfaz.productos import FichaProducto
    from nucleo import inventario, rubros
    db.guardar_ajustes(modulos=["farmacia", "listas", "libreria"])
    app.aplicar_marca()
    pid = inventario.crear_producto(db, {"codigo": "AMX", "nombre": "Amoxil", "precio": 2, "atributos":
                                         json.dumps({"principio_activo": "Amoxicilina", "receta": True})},
                                    stock_inicial=[{"almacen_id": 1, "cantidad": 50}])
    ficha = FichaProducto(app, db.producto(pid), lambda: None)
    ficha.abrir()
    assert set(ficha.campos_rubro) >= {"principio_activo", "receta", "isbn"}
    ficha.campos_rubro["laboratorio"].value = "Bayer"
    correr(app, ficha._guardar())
    assert rubros.atributos(db.producto(pid))["laboratorio"] == "Bayer"
    app.ir("vender")
    v = app.secciones["vender"]
    app.cerrar_dialogos()
    v.buscar.value = "amoxicilina"                        # se busca por principio activo
    assert [p["id"] for p in v._filtrados()] == [pid]
    v.agregar(db.producto(pid))
    assert any("receta" in t for t in textos_avisos(app))
    # Listas de precios: el cliente mayorista paga su precio
    mayorista = rubros.guardar_lista(db, "Mayorista", -10)
    db._ejecutar("UPDATE clientes SET lista_id = ? WHERE id = ?", (mayorista, cliente))
    v._elegir_cliente(db.cliente(cliente))
    assert v.carrito[0]["precio"] == 1.8
    app.ir("ajustes")
    aj = app.secciones["ajustes"]
    aj.mostrar("listas")
    aj._precios_lista(rubros.listas(db)[0])
    app.cerrar_dialogos()
    FichaCliente(app, db.cliente(cliente)).abrir()
    app.cerrar_dialogos()
    assert martillo
