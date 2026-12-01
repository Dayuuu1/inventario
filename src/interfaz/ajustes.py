"""Ajustes: negocio y marca, impuestos, ventas y comprobantes, inventario, catálogos, almacenes, usuarios,
respaldos y bitácora. Cada cambio queda en la bitácora."""

import os

import flet as ft

from nucleo import config, respaldo, ventas
from nucleo.basedatos import DatoDuplicado, NoPermitido
from nucleo.seguridad import problema_contrasena
from nucleo.utils import abrir_con_sistema, coincide, fh_corta, formatear_bytes, numero, plural, ruc_valido

from . import estilo
from .bienvenida import SelectorColor
from .estilo import (Marca, accion, actualizar, boton, campo, con_evento, desplegable, fila_ajuste, grupo, secundario,
                     tarea, tarjeta)
from .medios import preparar_logo

APARTADOS = [
    ("negocio", "Negocio y marca", ft.Icons.STOREFRONT_OUTLINED),
    ("impuestos", "Moneda e impuestos", ft.Icons.PERCENT),
    ("ventas", "Ventas y comprobantes", ft.Icons.RECEIPT_LONG_OUTLINED),
    ("inventario", "Inventario", ft.Icons.WAREHOUSE_OUTLINED),
    ("catalogos", "Categorías y unidades", ft.Icons.CATEGORY_OUTLINED),
    ("almacenes", "Almacenes y tiendas", ft.Icons.STORE_MALL_DIRECTORY_OUTLINED),
    ("usuarios", "Usuarios y roles", ft.Icons.MANAGE_ACCOUNTS_OUTLINED),
    ("respaldo", "Respaldo y migración", ft.Icons.BACKUP_OUTLINED),
    ("bitacora", "Bitácora", ft.Icons.HISTORY),
    ("acerca", "Acerca de", ft.Icons.INFO_OUTLINE),
]


def _titulo(texto_, detalle=None):
    controles = [ft.Text(texto_, size=15, weight=ft.FontWeight.W_700)]
    if detalle:
        controles.append(secundario(detalle, 12.5))
    return ft.Column(controles, spacing=3)


class Ajustes:
    def __init__(self, app):
        self.app = app
        self.db = app.db
        self.apartado = "negocio"
        self.menu = ft.Column(spacing=2)
        self.cuerpo = ft.Container(expand=True)
        self.zonas = {}
        self.control = ft.Container(ft.Column([
            estilo.encabezado("Ajustes", "Personaliza el sistema para tu negocio. Los cambios quedan en la bitácora"),
            ft.Row([estilo.zona(self.zonas, "menu", ft.Container(self.menu, width=230)),
                    estilo.zona(self.zonas, "cuerpo", ft.Container(self.cuerpo, expand=True))], spacing=20,
                   expand=True, vertical_alignment=ft.CrossAxisAlignment.START),
        ], spacing=16, expand=True), padding=ft.Padding.symmetric(horizontal=28, vertical=24), expand=True)

    def al_mostrar(self):
        self.mostrar(self.apartado)

    def mostrar(self, clave):
        self.apartado = clave
        self.menu.controls = []
        for k, texto_, icono in APARTADOS:
            activo = k == clave
            self.menu.controls.append(ft.Container(
                ft.Row([ft.Icon(icono, size=19, color=Marca.primario if activo else ft.Colors.ON_SURFACE_VARIANT),
                        ft.Text(texto_, size=13.5, weight=ft.FontWeight.W_600 if activo else None)], spacing=12),
                padding=ft.Padding.symmetric(horizontal=12, vertical=10), border_radius=9, ink=True,
                bgcolor=estilo.suave(Marca.primario, 0.10) if activo else None, on_click=accion(self.mostrar, k)))
        self.cuerpo.content = ft.Column([getattr(self, f"_{clave}")()], scroll=ft.ScrollMode.AUTO, expand=True)
        actualizar(self.menu, self.cuerpo)

    def _guardar(self, **cambios):
        self.db.guardar_ajustes(**cambios)
        self.app.recargar_ajustes()
        self.app.evento("ajustes.cambiar", ", ".join(cambios))

    def _interruptor(self, clave, al_cambiar=None):
        async def cambiar(e):
            self._guardar(**{clave: bool(e.control.value)})
            if al_cambiar:
                al_cambiar(bool(e.control.value))
        return ft.Switch(value=bool(self.app.ajustes.get(clave)), on_change=cambiar)

    def _opciones(self, clave, opciones, ancho=170, convertir=int):
        async def cambiar(e):
            self._guardar(**{clave: convertir(e.control.value)})
        valor = self.app.ajustes.get(clave)
        if isinstance(valor, float) and valor.is_integer():
            valor = int(valor)   # 10.0 → «10», como la clave de la opción
        return desplegable(None, opciones, valor, on_change=cambiar, ancho=ancho)

    # ── Negocio ──

    def _negocio(self):
        aj = self.app.ajustes
        nombre = campo("Nombre del negocio *", aj.get("empresa_nombre"), expand=True, max_length=80)
        ruc = campo("RUC", aj.get("empresa_ruc"), ancho=180, max_length=11, input_filter=ft.NumbersOnlyInputFilter())
        direccion = campo("Dirección", aj.get("empresa_direccion"), expand=True, max_length=120)
        telefono = campo("Teléfono", aj.get("empresa_telefono"), expand=True, max_length=30)
        correo = campo("Correo", aj.get("empresa_correo"), expand=True, max_length=80)
        lema = campo("Lema o texto bajo el nombre (pantalla de inicio de sesión)", aj.get("empresa_lema"), expand=True,
                     max_length=80)
        rubro = desplegable("Rubro", [(k, v["nombre"]) for k, v in config.RUBROS.items()], aj.get("rubro") or "otro",
                            expand=True)
        color = SelectorColor(aj.get("color_primario"), lambda _: None)
        tema = estilo.segmentos([("light", "Claro"), ("dark", "Oscuro")], aj.get("tema") or "light")
        logo_actual = {"datos": self.app.logo(), "cambio": False}
        vista_logo = ft.Container(width=96, height=96, border_radius=16, bgcolor=ft.Colors.SURFACE_CONTAINER,
                                  alignment=ft.Alignment.CENTER, padding=8)

        def pintar_logo():
            vista_logo.content = ft.Image(src=logo_actual["datos"], fit=ft.BoxFit.CONTAIN) if logo_actual["datos"] \
                else ft.Icon(ft.Icons.IMAGE_OUTLINED, color=ft.Colors.ON_SURFACE_VARIANT, size=36)
            actualizar(vista_logo)
        pintar_logo()

        async def elegir():
            ruta = await self.app.elegir_archivo("Logo del negocio", ["png", "jpg", "jpeg", "webp", "bmp"])
            if ruta:
                try:
                    logo_actual.update(datos=preparar_logo(ruta), cambio=True)
                except Exception as e:
                    self.app.aviso(f"No se pudo leer la imagen: {e}", tipo="error")
                    return
                pintar_logo()

        def quitar():
            logo_actual.update(datos=None, cambio=True)
            pintar_logo()

        async def guardar(_=None):
            if len((nombre.value or "").strip()) < 2:
                self.app.aviso("Escribe el nombre del negocio", tipo="aviso")
                return
            if ruc.value and not ruc_valido(ruc.value):
                self.app.aviso("El RUC no es válido (11 dígitos que empiezan con 10, 15, 17 o 20)", tipo="aviso")
                return
            self._guardar(empresa_nombre=nombre.value.strip(), empresa_ruc=(ruc.value or "").strip(),
                          empresa_direccion=(direccion.value or "").strip(),
                          empresa_telefono=(telefono.value or "").strip(), empresa_correo=(correo.value or "").strip(),
                          empresa_lema=(lema.value or "").strip(), rubro=rubro.value or "otro",
                          color_primario=color.valor, tema=tema.selected[0])
            if logo_actual["cambio"]:
                self.db.guardar_archivo("logo", logo_actual["datos"], "image/png")
            self.app.aplicar_marca()
            self.app.aviso("Datos del negocio guardados", tipo="ok")

        def categorias_rubro():
            datos = config.RUBROS.get(rubro.value) or config.RUBROS["otro"]
            antes = len(self.db.categorias())
            for c in datos["categorias"]:
                self.db.categoria_id(c)
            nuevas = len(self.db.categorias()) - antes
            self.app.aviso(f"Se agregaron {nuevas} categorías del rubro" if nuevas else "Ya tenías esas categorías",
                           tipo="ok")

        return ft.Column([
            estilo.tarjeta(ft.Column([
                _titulo("Datos del negocio", "Aparecen en los comprobantes, las cotizaciones, las etiquetas, los reportes "
                                             "y el título de la ventana."),
                ft.Row([nombre, ruc], spacing=10), direccion, ft.Row([telefono, correo], spacing=10), lema,
                ft.Row([rubro, boton("Agregar categorías del rubro", ft.Icons.PLAYLIST_ADD, accion(categorias_rubro),
                                     "fantasma")], spacing=10),
            ], spacing=12)),
            estilo.tarjeta(ft.Column([
                _titulo("Marca"),
                ft.Row([vista_logo, ft.Column([
                    ft.Row([boton("Elegir logo…", ft.Icons.UPLOAD_OUTLINED, tarea(elegir)),
                            boton("Quitar", on_click=accion(quitar), tipo="fantasma")], spacing=6),
                    secundario("PNG con fondo transparente o JPG. Se recortan los bordes vacíos.", 12)], spacing=6,
                    expand=True)], spacing=16),
                estilo.etiqueta("Color de la marca"), color.control,
                estilo.etiqueta("Tema de la interfaz"), tema,
            ], spacing=12)),
            ft.Row([boton("Guardar cambios", ft.Icons.CHECK, tarea(guardar), "primario")],
                   alignment=ft.MainAxisAlignment.END),
        ], spacing=16)

    # ── Impuestos ──

    def _impuestos(self):
        aj = self.app.ajustes
        moneda = campo("Símbolo de moneda", aj.get("moneda"), ancho=170, max_length=4)
        nombre = campo("Nombre del impuesto", aj.get("impuesto_nombre"), ancho=200, max_length=10)
        pct = estilo.campo_numero("Tasa (%)", aj.get("impuesto_pct"), 2, ancho=140)
        incluye = ft.Switch(label="Los precios de venta ya incluyen el impuesto",
                            value=bool(aj.get("precios_incluyen_impuesto")))

        async def guardar(_=None):
            tasa = numero(pct.value, None)
            if tasa is None or not 0 <= tasa <= 50:
                self.app.aviso("Escribe una tasa entre 0 y 50 %", tipo="aviso")
                return
            if not (moneda.value or "").strip():
                self.app.aviso("Escribe el símbolo de la moneda", tipo="aviso")
                return
            self._guardar(moneda=moneda.value.strip(), impuesto_nombre=(nombre.value or "IGV").strip(),
                          impuesto_pct=tasa, precios_incluyen_impuesto=bool(incluye.value))
            self.app.aplicar_marca()
            self.app.aviso("Impuestos guardados", tipo="ok")

        return ft.Column([
            estilo.tarjeta(ft.Column([
                _titulo("Moneda e impuesto", "Se aplica a las ventas nuevas: las ya registradas conservan sus montos."),
                ft.Row([moneda, nombre, pct], spacing=10), incluye,
                estilo.aviso_caja("Perú: IGV 18 %. Negocios de la Amazonía (Ley 27037) o del Nuevo RUS: tasa 0 %. "
                                  "Cada producto puede marcarse además como exonerado o inafecto en su ficha.",
                                  Marca.primario, ft.Icons.INFO_OUTLINE, 12),
            ], spacing=12)),
            ft.Row([boton("Guardar", ft.Icons.CHECK, tarea(guardar), "primario")], alignment=ft.MainAxisAlignment.END),
        ], spacing=16)

    # ── Ventas y comprobantes ──

    def _ventas(self):
        aj = self.app.ajustes
        series = {}
        filas_series = []
        for tipo, nombre in config.COMPROBANTES.items():
            serie = campo("Serie", aj.get(f"serie_{tipo}"), ancho=110, max_length=6,
                          input_filter=ft.InputFilter(regex_string=r"^[A-Za-z0-9]*$"),
                          capitalization=ft.TextCapitalization.CHARACTERS)
            siguiente = estilo.campo_numero("Próximo número", ventas.proximo_numero(self.db, aj.get(f"serie_{tipo}")),
                                            0, ancho=150)
            series[tipo] = (serie, siguiente)
            filas_series.append(ft.Row([ft.Text(nombre, size=13.5, weight=ft.FontWeight.W_600, expand=True), serie,
                                        siguiente], spacing=10))
        mensaje = campo("Mensaje al pie del comprobante", aj.get("ticket_mensaje"), max_length=120)
        leyenda = campo("Leyenda en boletas y facturas", aj.get("ticket_leyenda"), max_length=160)

        async def guardar_series(_=None):
            try:
                cambios = {}
                for tipo, (serie, siguiente) in series.items():
                    valor = (serie.value or "").strip().upper()
                    if len(valor) < 2:
                        raise ValueError(f"Escribe la serie de {config.COMPROBANTES[tipo].lower()}")
                    cambios[f"serie_{tipo}"] = valor
                    numero_ = int(numero(siguiente.value, 0) or 0)
                    if numero_ and numero_ != ventas.proximo_numero(self.db, valor):
                        ventas.fijar_correlativo(self.db, valor, numero_)
                if len(set(cambios.values())) != len(cambios):
                    raise ValueError("Cada tipo de comprobante necesita su propia serie")
            except ValueError as e:
                self.app.aviso(str(e), tipo="aviso")
                return
            self._guardar(**cambios, ticket_mensaje=(mensaje.value or "").strip(),
                          ticket_leyenda=(leyenda.value or "").strip())
            self.app.aviso("Comprobantes guardados", tipo="ok")
            self.mostrar("ventas")

        return ft.Column([
            grupo([
                fila_ajuste(ft.Icons.LOCK_OUTLINE, "Exigir caja abierta para vender",
                            "Cada venta queda en una caja con su arqueo al cerrar.",
                            self._interruptor("exigir_caja_abierta")),
                fila_ajuste(ft.Icons.RECEIPT_OUTLINED, "Comprobante por defecto", "El que aparece elegido en cada venta.",
                            self._opciones("comprobante_defecto", list(config.COMPROBANTES.items()), 190, str)),
                fila_ajuste(ft.Icons.DISCOUNT_OUTLINED, "Descuento máximo del cajero",
                            "Supervisores y administradores no tienen límite.",
                            self._opciones("descuento_max_pct", [(0, "Sin descuentos"), (5, "5 %"), (10, "10 %"),
                                                                 (15, "15 %"), (20, "20 %"), (30, "30 %"),
                                                                 (50, "50 %")], 170, float)),
                fila_ajuste(ft.Icons.REMOVE_SHOPPING_CART_OUTLINED, "Permitir vender sin stock",
                            "El stock puede quedar en negativo (no recomendado).",
                            self._interruptor("permitir_stock_negativo")),
            ]),
            grupo([
                fila_ajuste(ft.Icons.PRINT_OUTLINED, "Formato del comprobante",
                            "Ticket para impresoras térmicas o una hoja A4.",
                            self._opciones("ticket_ancho", [(80, "Ticket 80 mm"), (58, "Ticket 58 mm"), (0, "Hoja A4")])),
                fila_ajuste(ft.Icons.OPEN_IN_NEW, "Abrir el comprobante al terminar cada venta",
                            "Se abre el PDF listo para imprimir.", self._interruptor("ticket_abrir")),
                fila_ajuste(ft.Icons.REQUEST_QUOTE_OUTLINED, "Validez de las cotizaciones", None,
                            self._opciones("cotizacion_dias", [(3, "3 días"), (7, "7 días"), (15, "15 días"),
                                                               (30, "30 días")])),
            ]),
            estilo.tarjeta(ft.Column([
                _titulo("Series y numeración", "Cada comprobante lleva su serie y un número correlativo que no se repite."),
                *filas_series, mensaje, leyenda,
                estilo.aviso_caja("InventaPro numera los comprobantes internamente. Para que una boleta o factura tenga "
                                  "validez tributaria debe emitirse electrónicamente (SUNAT o un proveedor OSE/PSE).",
                                  estilo.AMBAR, ft.Icons.INFO_OUTLINE, 12),
                ft.Row([boton("Guardar comprobantes", ft.Icons.CHECK, tarea(guardar_series), "primario")],
                       alignment=ft.MainAxisAlignment.END),
            ], spacing=12)),
        ], spacing=16)

    # ── Inventario ──

    def _inventario(self):
        almacenes = self.db.almacenes(activos=True)
        return ft.Column([
            grupo([
                fila_ajuste(ft.Icons.EVENT_BUSY_OUTLINED, "Control de lotes y vencimientos",
                            "Habilita en cada producto el registro de lote y fecha de vencimiento (salida FEFO).",
                            self._interruptor("usar_lotes")),
                fila_ajuste(ft.Icons.NOTIFICATIONS_ACTIVE_OUTLINED, "Avisar vencimientos con anticipación", None,
                            self._opciones("dias_alerta_vencimiento", [(15, "15 días"), (30, "30 días"), (60, "60 días"),
                                                                       (90, "90 días")])),
                fila_ajuste(ft.Icons.STORE_MALL_DIRECTORY_OUTLINED, "Este equipo vende desde",
                            "El almacén o tienda cuyo stock descuentan las ventas de esta PC.",
                            self._opciones("almacen_venta", [(0, "El principal")] +
                                           [(a["id"], a["nombre"]) for a in almacenes], 200)),
            ]),
            estilo.aviso_caja("El costo de cada producto se calcula por promedio ponderado: cada compra o entrada con "
                              "costo lo recalcula y las salidas salen a ese costo. Así el kardex queda valorizado.",
                              Marca.primario, ft.Icons.CALCULATE_OUTLINED, 12),
        ], spacing=16)

    # ── Catálogos ──

    def _catalogos(self):
        from .productos import dialogo_categoria
        categorias = ft.Column(spacing=0)
        for c in self.db.categorias():
            categorias.controls.append(ft.Container(ft.Row([
                estilo.punto(c["color"] or estilo.GRIS, 12), ft.Text(c["nombre"], size=13.5, expand=True),
                secundario(plural(c["productos"], "producto"), 12),
                estilo.boton_icono(ft.Icons.EDIT_OUTLINED, "Editar",
                                   accion(dialogo_categoria, self.app, c, lambda _: self.mostrar("catalogos")), 17),
                estilo.boton_icono(ft.Icons.DELETE_OUTLINE, "Eliminar", accion(self._borrar_categoria, c), 17)],
                spacing=10), padding=ft.Padding.symmetric(horizontal=14, vertical=4),
                border=ft.Border(bottom=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT))))
        unidades = ft.Column(spacing=0)
        for u in self.db.unidades():
            unidades.controls.append(ft.Container(ft.Row([
                ft.Text(u["codigo"], size=13, weight=ft.FontWeight.W_700, width=60),
                ft.Text(u["nombre"], size=13.5, expand=True),
                estilo.insignia("Fracciones", estilo.CIAN, tam=10.5) if u["decimales"] else ft.Container(),
                secundario(plural(u["productos"], "producto"), 12),
                estilo.boton_icono(ft.Icons.EDIT_OUTLINED, "Editar", accion(self._unidad, u), 17),
                estilo.boton_icono(ft.Icons.DELETE_OUTLINE, "Eliminar", accion(self._borrar_unidad, u), 17)],
                spacing=10), padding=ft.Padding.symmetric(horizontal=14, vertical=4),
                border=ft.Border(bottom=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT))))
        marcas = self.db.marcas()
        return ft.Column([
            tarjeta(ft.Column([
                ft.Row([_titulo("Categorías", "Agrupan los productos en el punto de venta y en los reportes."),
                        ft.Container(expand=True),
                        boton("Nueva", ft.Icons.ADD, accion(dialogo_categoria, self.app, None,
                                                           lambda _: self.mostrar("catalogos")))]),
                categorias if categorias.controls else secundario("Sin categorías", 12.5)], spacing=10)),
            tarjeta(ft.Column([
                ft.Row([_titulo("Unidades de medida", "«Fracciones» permite vender 1.5 kg o 2.75 m."),
                        ft.Container(expand=True), boton("Nueva", ft.Icons.ADD, accion(self._unidad, None))]),
                unidades], spacing=10)),
            tarjeta(ft.Column([
                _titulo("Marcas", "Se crean solas al escribirlas en la ficha del producto."),
                ft.Row(wrap=True, spacing=6, run_spacing=6, controls=[
                    estilo.insignia(f"{m['nombre']} · {m['productos']}", estilo.GRIS) for m in marcas])
                if marcas else secundario("Sin marcas", 12.5)], spacing=10)),
        ], spacing=16)

    def _borrar_categoria(self, categoria):
        def borrar():
            self.db.borrar_categoria(categoria["id"])
            self.app.evento("categoria.borrar", categoria["nombre"])
            self.mostrar("catalogos")
        self.app.confirmar("¿Eliminar la categoría?", f"Los {categoria['productos']} productos de «{categoria['nombre']}» "
                           "quedan sin categoría.", "Eliminar", borrar, icono=ft.Icons.DELETE_OUTLINE)

    def _unidad(self, unidad):
        app = self.app
        codigo = campo("Código *", (unidad or {}).get("codigo") or "", ancho=120, max_length=6,
                       disabled=unidad is not None, capitalization=ft.TextCapitalization.CHARACTERS)
        nombre = campo("Nombre *", (unidad or {}).get("nombre") or "", expand=True, max_length=30, autofocus=True)
        decimales = ft.Switch(label="Se vende en fracciones (decimales)", value=bool((unidad or {}).get("decimales")))

        async def guardar(_=None):
            try:
                self.db.guardar_unidad(codigo.value, nombre.value, decimales.value)
            except ValueError as e:
                nombre.error = str(e)
                actualizar(nombre)
                return
            app.evento("unidad.guardar", codigo.value)
            app.cerrar_dialogo()
            self.mostrar("catalogos")

        app.dialogo("Unidad de medida", ft.Column([ft.Row([codigo, nombre], spacing=10), decimales], tight=True,
                                                  spacing=12), [
            boton("Cancelar", on_click=accion(app.cerrar_dialogo), tipo="fantasma"),
            boton("Guardar", ft.Icons.CHECK, tarea(guardar), "primario")], ancho=420, icono=ft.Icons.STRAIGHTEN)

    def _borrar_unidad(self, unidad):
        try:
            self.db.borrar_unidad(unidad["codigo"])
        except NoPermitido as e:
            self.app.aviso(str(e), tipo="aviso")
            return
        self.mostrar("catalogos")

    # ── Almacenes ──

    def _almacenes(self):
        filas = []
        for a in self.db.almacenes():
            filas.append(fila_ajuste(
                ft.Icons.WAREHOUSE_OUTLINED if a["id"] == 1 else ft.Icons.STORE_MALL_DIRECTORY_OUTLINED,
                a["nombre"] + (" (principal)" if a["id"] == 1 else ""),
                f"{plural(a['productos'], 'producto')} con stock" +
                (f" · {self.app.dinero(a['valor'])} a costo" if self.app.puede("ver_costos") else "") +
                (f" · {a['direccion']}" if a["direccion"] else "") + ("" if a["activo"] else " · INACTIVO"),
                estilo.boton_icono(ft.Icons.EDIT_OUTLINED, "Editar", accion(self._almacen, a), 18)))
        return ft.Column([
            ft.Row([secundario("Usa varios almacenes si tienes depósito y tienda, o varias sucursales. El stock se "
                               "controla por almacén y se mueve entre ellos con traslados.", 12.5, expand=True),
                    boton("Nuevo almacén", ft.Icons.ADD, accion(self._almacen, None), "primario")], spacing=12),
            grupo(filas),
        ], spacing=16)

    def _almacen(self, almacen):
        app = self.app
        nombre = campo("Nombre *", (almacen or {}).get("nombre") or "", autofocus=True, max_length=60,
                       hint_text="Ej.: Depósito, Tienda centro")
        direccion = campo("Dirección", (almacen or {}).get("direccion") or "", max_length=120)
        activo = ft.Switch(label="Activo", value=bool((almacen or {}).get("activo", 1)),
                           disabled=bool(almacen and almacen["id"] == 1))

        async def guardar(_=None):
            try:
                self.db.guardar_almacen(nombre.value, direccion.value, almacen["id"] if almacen else None,
                                        bool(activo.value))
            except ValueError as e:
                nombre.error = str(e)
                actualizar(nombre)
                return
            app.evento("almacen.guardar", nombre.value)
            app.cerrar_dialogo()
            app.secciones.pop("inventario", None)
            self.mostrar("almacenes")

        app.dialogo("Almacén", ft.Column([nombre, direccion, activo], tight=True, spacing=12), [
            boton("Cancelar", on_click=accion(app.cerrar_dialogo), tipo="fantasma"),
            boton("Guardar", ft.Icons.CHECK, tarea(guardar), "primario")], ancho=420,
            icono=ft.Icons.STORE_MALL_DIRECTORY_OUTLINED)

    # ── Usuarios ──

    def _usuarios(self):
        filas = []
        for u in self.db.usuarios():
            rol, _ = config.ROLES.get(u["rol"], (u["rol"], ""))
            detalle = rol + (f" · último acceso {fh_corta(u['ultimo_acceso'])}" if u["ultimo_acceso"] else
                             " · nunca ingresó") + ("" if u["activo"] else " · DESACTIVADO")
            filas.append(fila_ajuste(ft.Icons.PERSON_OUTLINE, f"{u['nombre']} ({u['usuario']})", detalle,
                                     estilo.boton_icono(ft.Icons.EDIT_OUTLINED, "Editar", accion(self._usuario, u), 18)))
        roles = [ft.Row([estilo.insignia(nombre, Marca.primario), secundario(descripcion, 12, expand=True)], spacing=10)
                 for nombre, descripcion in config.ROLES.values()]
        return ft.Column([
            ft.Row([secundario("Cada persona entra con su usuario: todo lo que hace queda registrado a su nombre.", 12.5,
                               expand=True), boton("Nuevo usuario", ft.Icons.PERSON_ADD_ALT, accion(self._usuario, None),
                                                   "primario")], spacing=12),
            grupo(filas),
            tarjeta(ft.Column([_titulo("Roles"), *roles], spacing=10)),
        ], spacing=16)

    def _usuario(self, cuenta):
        app = self.app
        nuevo = cuenta is None
        usuario = campo("Usuario *", (cuenta or {}).get("usuario") or "", max_length=30, disabled=not nuevo,
                        input_filter=ft.InputFilter(regex_string=r"^[A-Za-z0-9._-]*$"), autofocus=nuevo)
        nombre = campo("Nombre completo *", (cuenta or {}).get("nombre") or "", max_length=80)
        rol = desplegable("Rol", [(k, v[0]) for k, v in config.ROLES.items()], (cuenta or {}).get("rol") or "cajero")
        clave = campo("Contraseña *", contrasena=True, visible=nuevo)
        activo = ft.Switch(label="Cuenta activa", value=bool((cuenta or {}).get("activo", 1)), visible=not nuevo)
        error = ft.Text("", size=12.5, color=estilo.ROJO, visible=False)

        async def guardar(_=None):
            problema = None
            if len((nombre.value or "").strip()) < 3:
                problema = "Escribe el nombre completo"
            elif nuevo and len((usuario.value or "").strip()) < 3:
                problema = "El usuario debe tener al menos 3 caracteres"
            elif nuevo:
                problema = problema_contrasena(clave.value or "", usuario.value or "")
            if not nuevo and cuenta["rol"] == "admin" and (rol.value != "admin" or not activo.value) and \
                    self.db.administradores_activos() <= 1:
                problema = "Debe quedar al menos un administrador activo"
            if problema:
                error.value, error.visible = problema, True
                actualizar(error)
                return
            try:
                if nuevo:
                    self.db.crear_usuario(usuario.value.strip(), nombre.value.strip(), rol.value, clave.value)
                else:
                    self.db.actualizar_usuario(cuenta["id"], nombre.value.strip(), rol.value, bool(activo.value))
            except DatoDuplicado as e:
                error.value, error.visible = str(e), True
                actualizar(error)
                return
            app.evento("usuario.crear" if nuevo else "usuario.editar",
                       f"{usuario.value} · {config.ROLES[rol.value][0]}")
            app.cerrar_dialogo()
            app.aviso("Usuario guardado", tipo="ok")
            self.mostrar("usuarios")

        def restablecer():
            from .acceso import dialogo_cambiar_contrasena
            app.cerrar_dialogo()
            dialogo_cambiar_contrasena(app, cuenta, propia=cuenta["id"] == app.usuario["id"])

        acciones = [boton("Cancelar", on_click=accion(app.cerrar_dialogo), tipo="fantasma"),
                    boton("Guardar", ft.Icons.CHECK, tarea(guardar), "primario")]
        if not nuevo:
            acciones.insert(0, boton("Cambiar contraseña", ft.Icons.PASSWORD, accion(restablecer), "fantasma"))
        app.dialogo("Nuevo usuario" if nuevo else "Editar usuario", ft.Column([
            usuario, nombre, rol, clave, activo,
            secundario("Al menos 8 caracteres, con letras y números." if nuevo else "", 12), error], tight=True,
            spacing=12), acciones, ancho=440, icono=ft.Icons.MANAGE_ACCOUNTS_OUTLINED)

    # ── Respaldo ──

    def _respaldo(self):
        aj = self.app.ajustes
        resumen = self.db.resumen()
        carpeta = aj.get("respaldo_carpeta") or ""
        estado_externo = (f"{carpeta} · última copia {fh_corta(aj.get('respaldo_externo_ultimo'))}"
                          if carpeta and aj.get("respaldo_externo_ultimo") else carpeta or "Sin configurar")

        async def elegir_carpeta():
            ruta = await self.app.elegir_carpeta("Carpeta para el respaldo diario (USB, disco externo o red)")
            if ruta:
                self._guardar(respaldo_carpeta=ruta, respaldo_externo_ultimo="")
                self.app.en_segundo_plano(self.app._respaldos_automaticos,
                                          lambda _: (self.app.aviso("Respaldo externo configurado", tipo="ok"),
                                                     self.mostrar("respaldo")))

        def quitar_carpeta():
            self._guardar(respaldo_carpeta="", respaldo_externo_ultimo="")
            self.mostrar("respaldo")

        return ft.Column([
            tarjeta(ft.Column([
                _titulo("Tus datos", f"Carpeta: {config.DATOS_DIR}"),
                ft.Row([estilo.insignia(f"{n} {t}", estilo.GRIS) for t, n in resumen["filas"].items()], wrap=True,
                       spacing=6, run_spacing=6),
                secundario(f"Base de datos de {formatear_bytes(resumen['tamano'])} · SQLite {resumen['sqlite']} · "
                           f"integridad {'correcta' if resumen['integridad'] else 'CON PROBLEMAS'}", 12),
                ft.Row([boton("Abrir la carpeta", ft.Icons.FOLDER_OPEN_OUTLINED,
                              accion(abrir_con_sistema, config.DATOS_DIR), "fantasma")]),
            ], spacing=10)),
            grupo([
                fila_ajuste(ft.Icons.SAVE_OUTLINED, "Copia diaria dentro del equipo",
                            "Se guardan las últimas 14 (protege si el archivo se daña).",
                            self._interruptor("respaldo_local")),
                fila_ajuste(ft.Icons.USB_OUTLINED, "Copia diaria en otra unidad", estado_externo,
                            ft.Row([boton("Elegir carpeta…", ft.Icons.FOLDER_OUTLINED, tarea(elegir_carpeta)),
                                    boton("Quitar", on_click=accion(quitar_carpeta), tipo="fantasma")
                                    if carpeta else ft.Container()], spacing=6, tight=True)),
            ]),
            tarjeta(ft.Column([
                _titulo("Exportar y restaurar", "Para llevar los datos a otra PC o guardar una copia segura. El respaldo "
                                                "se cifra con la contraseña que elijas (AES-256)."),
                ft.Row([boton("Exportar respaldo…", ft.Icons.UPLOAD_OUTLINED, accion(self._exportar), "primario"),
                        boton("Restaurar desde archivo…", ft.Icons.RESTORE, tarea(self._restaurar))], spacing=10),
                estilo.aviso_caja("Restaurar reemplaza todos los datos de este equipo por los del respaldo (antes se "
                                  "guarda una copia de los actuales).", estilo.AMBAR, ft.Icons.WARNING_AMBER_ROUNDED, 12),
            ], spacing=12)),
        ], spacing=16)

    def _exportar(self):
        app = self.app
        clave = campo("Contraseña del respaldo", contrasena=True, autofocus=True)
        repetir = campo("Repite la contraseña", contrasena=True)
        error = ft.Text("", size=12.5, color=estilo.ROJO, visible=False)

        async def exportar(_=None):
            if len(clave.value or "") < 6:
                error.value, error.visible = "Al menos 6 caracteres", True
            elif clave.value != repetir.value:
                error.value, error.visible = "Las contraseñas no coinciden", True
            else:
                app.cerrar_dialogo()
                ruta = await app.guardar_como("Guardar respaldo", respaldo.nombre_respaldo(app.ajustes.get(
                    "empresa_nombre")), [config.EXTENSION_RESPALDO.lstrip(".")])
                if not ruta:
                    return
                contrasena = clave.value
                app.aviso("Exportando…", tipo="info")
                app.en_segundo_plano(lambda: respaldo.exportar(app.db, ruta, contrasena, app.usuario["usuario"]),
                                     lambda _: (app.evento("respaldo.exportar", ruta),
                                                app.aviso("Respaldo exportado", tipo="ok")))
                return
            actualizar(error)

        app.dialogo("Exportar respaldo", ft.Column([
            secundario("Guárdala bien: sin esta contraseña el respaldo no se puede abrir.", 12.5), clave, repetir, error],
            tight=True, spacing=12), [
            boton("Cancelar", on_click=accion(app.cerrar_dialogo), tipo="fantasma"),
            boton("Exportar", ft.Icons.UPLOAD_OUTLINED, tarea(exportar), "primario")], ancho=420,
            icono=ft.Icons.BACKUP_OUTLINED)

    async def _restaurar(self):
        app = self.app
        ruta = await app.elegir_archivo("Elige el respaldo", [config.EXTENSION_RESPALDO.lstrip(".")])
        if not ruta:
            return
        try:
            cifrado = respaldo.necesita_contrasena(ruta)
        except respaldo.RespaldoNoValido as e:
            app.aviso(str(e), tipo="error")
            return
        clave = campo("Contraseña del respaldo", contrasena=True, autofocus=True, visible=cifrado)
        error = ft.Text("", size=12.5, color=estilo.ROJO, visible=False)

        async def restaurar(_=None):
            try:
                paquete = respaldo.abrir(ruta, clave.value or None)
            except (respaldo.ContrasenaIncorrecta, respaldo.RespaldoNoValido) as e:
                error.value, error.visible = str(e), True
                actualizar(error)
                return
            m = paquete["manifiesto"]
            app.cerrar_dialogo()
            app.confirmar("¿Reemplazar los datos?",
                          f"Respaldo de «{m.get('empresa')}» creado el {fh_corta(m.get('creado'))} en {m.get('terminal')} "
                          f"({m['filas'].get('productos', 0)} productos, {m['filas'].get('ventas', 0)} ventas). Los datos "
                          "actuales se reemplazan y tendrás que volver a iniciar sesión.", "Restaurar",
                          lambda: app.reabrir_datos(paquete), icono=ft.Icons.RESTORE)

        clave.on_submit = tarea(restaurar)
        app.dialogo("Restaurar respaldo", ft.Column([secundario(os.path.basename(ruta), 12.5), clave, error], tight=True,
                                                    spacing=12), [
            boton("Cancelar", on_click=accion(app.cerrar_dialogo), tipo="fantasma"),
            boton("Continuar", ft.Icons.ARROW_FORWARD, tarea(restaurar), "primario")], ancho=420,
            icono=ft.Icons.RESTORE)

    # ── Bitácora ──

    def _bitacora(self):
        eventos = self.db.bitacora(limite=400)
        lista = ft.Column(spacing=0)
        buscar = campo(None, pista="Buscar en la bitácora", icono=ft.Icons.SEARCH)

        def pintar(_=None):
            texto_ = buscar.value or ""
            lista.controls = [ft.Container(ft.Row([
                secundario(fh_corta(e["fecha"]), 11.5, width=110), ft.Text(e["usuario"] or "sistema", size=12.5, width=90),
                estilo.insignia(e["accion"], Marca.primario, tam=10.5),
                secundario(e["detalle"], 12, expand=True, max_lines=2)], spacing=10),
                padding=ft.Padding.symmetric(vertical=6), border=ft.Border(bottom=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT)))
                for e in eventos if not texto_ or coincide(texto_, e["accion"], e["detalle"], e["usuario"])][:250]
            actualizar(lista)

        buscar.on_change = con_evento(pintar)
        pintar()
        return tarjeta(ft.Column([_titulo("Bitácora", "Inicios de sesión, ventas, anulaciones, ajustes, cambios de "
                                                      "precios y configuración (los 400 más recientes)."),
                                  buscar, lista], spacing=12))

    # ── Acerca de ──

    def _acerca(self):
        return tarjeta(ft.Column([
            ft.Row([ft.Image(src="icon.png", width=64, height=64),
                    ft.Column([ft.Text(f"{config.APP_NOMBRE} {config.APP_VERSION}", size=20, weight=ft.FontWeight.W_700),
                               secundario(f"{config.APP_DESCRIPCION} · {config.EDITOR}", 13)], spacing=2)], spacing=16),
            secundario("Inventario con kardex valorizado (costo promedio ponderado), lotes y vencimientos, varios "
                       "almacenes, punto de venta con lector de códigos de barras, caja con arqueo, compras y cuentas "
                       "por pagar, clientes con crédito, etiquetas, reportes en Excel/PDF y respaldos cifrados.", 12.5),
            secundario(f"Equipo: {config.TERMINAL} · Datos: {config.DATOS_DIR} · Registro de eventos: "
                       f"{config.REGISTRO_PATH}", 12),
            secundario("Atajos: F1 vender · F2 buscar · F4 cliente · F6 descuento · F8 en espera · F9 cobrar · "
                       "F11 pantalla completa · Ctrl+L bloquear.", 12),
        ], spacing=12))
