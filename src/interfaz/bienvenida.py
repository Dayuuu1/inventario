"""Configuración inicial (primer arranque): rubro, datos del negocio y marca, impuestos y la cuenta de
administrador. El rubro define las categorías, las unidades y si se controlan lotes y vencimientos."""

import flet as ft

from nucleo import config, negocio
from nucleo.basedatos import DatoDuplicado
from nucleo.seguridad import problema_contrasena
from nucleo.utils import numero, ruc_valido

from . import estilo
from .estilo import Marca, accion, actualizar, boton, campo, secundario, tarea
from .medios import preparar_logo

PASOS = [("Tu negocio", ft.Icons.STOREFRONT_OUTLINED), ("Datos y marca", ft.Icons.BADGE_OUTLINED),
         ("Impuestos", ft.Icons.PERCENT), ("Administrador", ft.Icons.ADMIN_PANEL_SETTINGS_OUTLINED)]
REGIMENES = [
    ("igv", "IGV 18 % incluido en los precios", "Lo usual en tiendas: el precio de la etiqueta ya incluye el IGV."),
    ("igv_mas", "IGV 18 % agregado al precio", "Los precios se registran sin IGV y se suma al cobrar."),
    ("exonerado", "Sin impuesto (exonerado / NRUS)", "Amazonía (Ley 27037), Nuevo RUS u otros casos sin IGV."),
    ("otro", "Otro impuesto", "Elige el nombre y la tasa (IVA, ISV…) para otro país."),
]


class SelectorColor:
    """Paleta de colores de marca más un campo hexadecimal."""

    def __init__(self, valor, al_cambiar):
        self.valor = estilo.normalizar_hex(valor)
        self.al_cambiar = al_cambiar
        self.muestras = ft.Row(wrap=True, spacing=8, run_spacing=8)
        self.hex = campo("Hexadecimal", self.valor, ancho=130, max_length=7, counter="", on_change=self._escrito)
        self.control = ft.Column([self.muestras, self.hex], spacing=10)
        self._pintar()

    def _pintar(self):
        self.muestras.controls = [
            ft.Container(width=34, height=34, border_radius=17, bgcolor=c, on_click=accion(self.fijar, c),
                         border=ft.Border.all(3, ft.Colors.ON_SURFACE) if c == self.valor else None,
                         content=ft.Icon(ft.Icons.CHECK, size=18, color=estilo.texto_sobre(c))
                         if c == self.valor else None, alignment=ft.Alignment.CENTER, tooltip=c)
            for c in config.COLORES_MARCA]

    async def _escrito(self, e):
        if estilo.es_hex(e.control.value):
            self.fijar(estilo.normalizar_hex(e.control.value), escribir=False)

    def fijar(self, color, escribir=True):
        self.valor = color
        if escribir:
            self.hex.value = color
        self._pintar()
        actualizar(self.muestras, self.hex)
        self.al_cambiar(color)


class Bienvenida:
    def __init__(self, app):
        self.app = app
        self.paso = 0
        self.rubro = "bodega"
        self.logo = None
        self.rubros = ft.GridView(runs_count=3, max_extent=250, child_aspect_ratio=1.7, spacing=10, run_spacing=10,
                                  expand=True)
        self.nombre = campo("Nombre del negocio *", max_length=80, on_change=accion(self._vista_previa))
        self.ruc = campo("RUC", ancho=170, max_length=11, counter="", input_filter=ft.NumbersOnlyInputFilter())
        self.telefono = campo("Teléfono", expand=True, max_length=30)
        self.direccion = campo("Dirección", expand=True, max_length=120)
        self.color = SelectorColor(config.AJUSTES_DEFECTO["color_primario"], lambda _: self._vista_previa())
        self.logo_vista = ft.Container(width=64, height=64, border_radius=14, bgcolor=ft.Colors.SURFACE_CONTAINER,
                                       alignment=ft.Alignment.CENTER,
                                       content=ft.Icon(ft.Icons.IMAGE_OUTLINED, color=ft.Colors.ON_SURFACE_VARIANT))
        self.previa = ft.Container()
        self.regimen = ft.RadioGroup(content=ft.Column(spacing=8), value="igv", on_change=accion(self._regimen))
        self.impuesto_nombre = campo("Nombre del impuesto", "IGV", ancho=170, max_length=10)
        self.impuesto_pct = estilo.campo_numero("Tasa (%)", 18, 2, ancho=120)
        self.moneda = campo("Símbolo de moneda", "S/", ancho=170, max_length=4)
        self.admin_nombre = campo("Tu nombre completo *", max_length=80)
        self.admin_usuario = campo("Usuario *", "admin", max_length=30,
                                   input_filter=ft.InputFilter(regex_string=r"^[A-Za-z0-9._-]*$"))
        self.admin_clave = campo("Contraseña *", contrasena=True)
        self.admin_repetir = campo("Repite la contraseña *", contrasena=True)
        self.ejemplos = ft.Checkbox(label="Cargar algunos productos de ejemplo del rubro (los puedes borrar o editar)",
                                    value=True)
        self.error = ft.Text("", color=estilo.ROJO, size=12.5, visible=False)
        self.cuerpo = ft.Container(expand=True)
        self.indicador = ft.Row(spacing=0)
        self.botones = ft.Row(spacing=10, alignment=ft.MainAxisAlignment.END)
        tarjeta = ft.Container(
            ft.Column([
                ft.Row([ft.Image(src="icon.png", width=46, height=46),
                        ft.Column([ft.Text(f"Bienvenido a {config.APP_NOMBRE}", size=22, weight=ft.FontWeight.W_700),
                                   secundario("Inventario y punto de venta para tu negocio. Configúralo en cuatro "
                                              "pasos; todo se puede cambiar después en Ajustes.", 13)],
                                  spacing=2, expand=True)], spacing=14),
                ft.Container(self.indicador, padding=ft.Padding.symmetric(vertical=12)),
                self.cuerpo, self.error, self.botones,
            ], spacing=10, expand=True),
            width=900, height=660, padding=32, bgcolor=ft.Colors.SURFACE, border_radius=18,
            shadow=ft.BoxShadow(blur_radius=40, spread_radius=-10, color=ft.Colors.with_opacity(0.25, "#0F172A")))
        self.control = ft.Container(
            ft.Column([tarjeta], horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                      alignment=ft.MainAxisAlignment.CENTER, scroll=ft.ScrollMode.AUTO),
            expand=True, alignment=ft.Alignment.CENTER,
            gradient=ft.LinearGradient(begin=ft.Alignment.TOP_LEFT, end=ft.Alignment.BOTTOM_RIGHT,
                                       colors=["#CCFBF1", "#F8FAFC", "#DBEAFE"]))
        self._pintar()

    # ── Pasos ──

    def _pintar(self):
        self.indicador.controls = []
        for i, (nombre, icono) in enumerate(PASOS):
            hecho, actual = i < self.paso, i == self.paso
            color = Marca.primario if (hecho or actual) else ft.Colors.OUTLINE
            self.indicador.controls.append(ft.Row([
                ft.Container(width=30, height=30, border_radius=15, alignment=ft.Alignment.CENTER,
                             bgcolor=Marca.boton if (hecho or actual) else ft.Colors.SURFACE_CONTAINER,
                             content=ft.Icon(ft.Icons.CHECK if hecho else icono, size=16,
                                             color="#FFFFFF" if (hecho or actual) else ft.Colors.ON_SURFACE_VARIANT)),
                ft.Text(nombre, size=13, weight=ft.FontWeight.W_600 if actual else None,
                        color=ft.Colors.ON_SURFACE if actual else ft.Colors.ON_SURFACE_VARIANT)], spacing=8))
            if i < len(PASOS) - 1:
                self.indicador.controls.append(ft.Container(height=2, width=48, bgcolor=color,
                                                            margin=ft.Margin.symmetric(horizontal=10)))
        self.cuerpo.content = [self._paso_rubro, self._paso_negocio, self._paso_impuestos,
                               self._paso_administrador][self.paso]()
        atras = boton("Atrás", on_click=accion(self._mover, -1), tipo="fantasma") if self.paso else ft.Container()
        ultimo = self.paso == len(PASOS) - 1
        self.botones.controls = [atras, boton("Empezar a usar" if ultimo else "Continuar",
                                              ft.Icons.CHECK if ultimo else ft.Icons.ARROW_FORWARD,
                                              accion(self._finalizar) if ultimo else accion(self._mover, 1),
                                              "primario")]
        self.error.visible = False
        actualizar(self.control)

    def _paso_rubro(self):
        self.rubros.controls = []
        for clave, datos in config.RUBROS.items():
            elegido = clave == self.rubro
            self.rubros.controls.append(ft.Container(ft.Column([
                ft.Row([estilo.icono_caja(getattr(ft.Icons, datos["icono"]), Marca.primario if elegido else estilo.GRIS,
                                          34),
                        ft.Text(datos["nombre"], size=13.5, weight=ft.FontWeight.W_700, expand=True),
                        ft.Icon(ft.Icons.CHECK_CIRCLE if elegido else ft.Icons.RADIO_BUTTON_UNCHECKED, size=18,
                                color=Marca.primario if elegido else ft.Colors.OUTLINE)], spacing=10),
                secundario(datos["descripcion"], 11.5, max_lines=3)], spacing=6),
                padding=12, border_radius=12, ink=True, on_click=accion(self._elegir_rubro, clave),
                bgcolor=estilo.suave(Marca.primario, 0.07) if elegido else None,
                border=ft.Border.all(1.5 if elegido else 1, Marca.primario if elegido else ft.Colors.OUTLINE_VARIANT)))
        return ft.Column([
            secundario("¿Qué tipo de negocio tienes? Prepararemos las categorías, las unidades de medida (unidad, "
                       "kilo, metro, caja…) y el control de lotes y vencimientos que necesitas.", 13),
            self.rubros,
            ft.Container(ft.Row([
                ft.Icon(ft.Icons.LAN_OUTLINED, color=Marca.acento_claro, size=20),
                ft.Text("¿Ya tienes InventaPro en otra PC del negocio?", size=13, weight=ft.FontWeight.W_600),
                ft.TextButton("Conectar esta PC a la principal", icon=ft.Icons.ARROW_FORWARD,
                              on_click=accion(self.app.mostrar_conexion))], spacing=8),
                padding=ft.Padding.symmetric(horizontal=12, vertical=6), border_radius=10,
                bgcolor=estilo.suave(Marca.primario, 0.06))], spacing=12, expand=True)

    def _elegir_rubro(self, clave):
        self.rubro = clave
        self._paso_rubro()
        actualizar(self.rubros)

    def _paso_negocio(self):
        self._vista_previa(actualizar_=False)
        return ft.Row([
            ft.Column([
                self.nombre, ft.Row([self.ruc, self.telefono], spacing=10), self.direccion,
                estilo.etiqueta("Logo"),
                ft.Row([self.logo_vista, ft.Column([
                    ft.Row([boton("Elegir imagen…", ft.Icons.UPLOAD_OUTLINED, tarea(self._elegir_logo)),
                            boton("Quitar", on_click=accion(self._quitar_logo), tipo="fantasma")], spacing=6),
                    secundario("PNG o JPG. Sale en los comprobantes, las etiquetas y los reportes.", 12)],
                    spacing=6, expand=True)], spacing=14),
                estilo.etiqueta("Color de la marca"), self.color.control,
            ], spacing=12, expand=True, scroll=ft.ScrollMode.AUTO, horizontal_alignment=ft.CrossAxisAlignment.STRETCH),
            ft.Column([estilo.etiqueta("Vista previa"), self.previa], spacing=8, width=260),
        ], spacing=24, vertical_alignment=ft.CrossAxisAlignment.START, expand=True)

    def _vista_previa(self, actualizar_=True):
        color = self.color.valor
        lateral = estilo.mezclar(color, "#0B1020", 0.86)
        logo = (ft.Image(src=self.logo, width=30, height=30, fit=ft.BoxFit.CONTAIN) if self.logo else
                ft.Icon(getattr(ft.Icons, config.RUBROS[self.rubro]["icono"]), color="#FFFFFF", size=20))
        nombre = (self.nombre.value or "").strip() or "Tu negocio"
        fila = lambda icono, texto_, activo=False: ft.Container(  # noqa: E731
            ft.Row([ft.Icon(icono, size=15, color="#FFFFFF" if activo else "#CBD5E1"),
                    ft.Text(texto_, size=11.5, color="#FFFFFF" if activo else "#CBD5E1")], spacing=8),
            bgcolor=ft.Colors.with_opacity(0.13, "#FFFFFF") if activo else None, border_radius=6,
            padding=ft.Padding.symmetric(horizontal=8, vertical=6))
        self.previa.content = ft.Container(ft.Column([
            ft.Row([ft.Container(logo, width=34, height=34, border_radius=8, alignment=ft.Alignment.CENTER,
                                 bgcolor="#FFFFFF" if self.logo else estilo.fondo_blanco(color)),
                    ft.Text(nombre, size=12.5, weight=ft.FontWeight.W_700, color="#F8FAFC", expand=True,
                            max_lines=2)], spacing=8),
            ft.Container(height=6),
            fila(ft.Icons.DASHBOARD, "Panel"), fila(ft.Icons.POINT_OF_SALE, "Vender", True),
            fila(ft.Icons.INVENTORY_2_OUTLINED, "Productos"), fila(ft.Icons.WAREHOUSE_OUTLINED, "Inventario"),
            fila(ft.Icons.ASSESSMENT_OUTLINED, "Reportes"),
            ft.Container(height=10),
            ft.Container(ft.Text("Nueva venta", size=11.5, weight=ft.FontWeight.W_600, color="#FFFFFF"),
                         bgcolor=estilo.fondo_blanco(color), border_radius=8, alignment=ft.Alignment.CENTER, height=32),
        ], spacing=4), bgcolor=lateral, border_radius=12, padding=14, height=330)
        if actualizar_:
            actualizar(self.previa)

    async def _elegir_logo(self):
        ruta = await self.app.elegir_archivo("Logo del negocio", ["png", "jpg", "jpeg", "webp", "bmp"])
        if not ruta:
            return
        try:
            self.logo = preparar_logo(ruta)
        except Exception as e:
            self._error(f"No se pudo leer la imagen: {e}")
            return
        self.logo_vista.content = ft.Image(src=self.logo, width=58, height=58, fit=ft.BoxFit.CONTAIN)
        actualizar(self.logo_vista)
        self._vista_previa()

    def _quitar_logo(self):
        self.logo = None
        self.logo_vista.content = ft.Icon(ft.Icons.IMAGE_OUTLINED, color=ft.Colors.ON_SURFACE_VARIANT)
        actualizar(self.logo_vista)
        self._vista_previa()

    def _paso_impuestos(self):
        self.regimen.content.controls = [
            ft.Container(ft.Row([ft.Radio(value=clave),
                                 ft.Column([ft.Text(titulo_, size=13.5, weight=ft.FontWeight.W_600),
                                            secundario(detalle, 12)], spacing=1, expand=True)], spacing=8),
                         border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT), border_radius=10,
                         padding=ft.Padding.symmetric(horizontal=8, vertical=8))
            for clave, titulo_, detalle in REGIMENES]
        self._regimen(actualizar_=False)
        return ft.Column([
            secundario("¿Cómo cobras los impuestos? Esto define cómo se calculan el total, la base imponible y el "
                       "impuesto en cada comprobante.", 13),
            self.regimen,
            ft.Row([self.impuesto_nombre, self.impuesto_pct, self.moneda], spacing=10),
        ], spacing=12, scroll=ft.ScrollMode.AUTO)

    def _regimen(self, actualizar_=True):
        clave = self.regimen.value
        if clave in ("igv", "igv_mas"):
            self.impuesto_nombre.value, self.impuesto_pct.value = "IGV", "18"
        elif clave == "exonerado":
            self.impuesto_pct.value = "0"
        editable = clave == "otro"
        self.impuesto_nombre.disabled = self.impuesto_pct.disabled = not editable
        if actualizar_:
            actualizar(self.impuesto_nombre, self.impuesto_pct)

    def _paso_administrador(self):
        return ft.Column(horizontal_alignment=ft.CrossAxisAlignment.STRETCH, controls=[
            secundario("Esta cuenta administra todo el sistema. Después podrás crear cuentas para cajeros, "
                       "supervisores y almaceneros, cada uno con lo que le corresponde.", 13),
            self.admin_nombre, self.admin_usuario,
            ft.Row([self.admin_clave, self.admin_repetir], spacing=10),
            estilo.aviso_caja("Al menos 8 caracteres, con letras y números. La contraseña se guarda cifrada (scrypt) "
                              "y la cuenta se bloquea tras 5 intentos fallidos.", Marca.primario,
                              ft.Icons.SHIELD_OUTLINED, 12),
            self.ejemplos,
        ], spacing=14)

    # ── Navegación ──

    def _error(self, texto_):
        self.error.value, self.error.visible = texto_, True
        actualizar(self.error)

    def _validar(self):
        if self.paso == 1:
            if len((self.nombre.value or "").strip()) < 2:
                return "Escribe el nombre del negocio"
            if self.ruc.value and not ruc_valido(self.ruc.value):
                return "El RUC no es válido (11 dígitos que empiezan con 10, 15, 17 o 20)"
        if self.paso == 2:
            pct = numero(self.impuesto_pct.value, None)
            if pct is None or not 0 <= pct <= 50:
                return "Escribe una tasa de impuesto entre 0 y 50 %"
            if not (self.moneda.value or "").strip():
                return "Escribe el símbolo de la moneda"
        if self.paso == 3:
            if len((self.admin_nombre.value or "").strip()) < 3:
                return "Escribe tu nombre"
            if len((self.admin_usuario.value or "").strip()) < 3:
                return "El usuario debe tener al menos 3 caracteres"
            problema = problema_contrasena(self.admin_clave.value or "", self.admin_usuario.value or "")
            if problema:
                return problema
            if self.admin_clave.value != self.admin_repetir.value:
                return "Las contraseñas no coinciden"
        return None

    def _mover(self, paso):
        if paso > 0 and (problema := self._validar()):
            self._error(problema)
            return
        self.paso += paso
        self._pintar()

    def _finalizar(self):
        if problema := self._validar():
            self._error(problema)
            return
        app, db = self.app, self.app.db
        pct = numero(self.impuesto_pct.value, 0)
        db.guardar_ajustes(
            empresa_nombre=self.nombre.value.strip(), empresa_ruc=(self.ruc.value or "").strip(),
            empresa_direccion=(self.direccion.value or "").strip(), empresa_telefono=(self.telefono.value or "").strip(),
            color_primario=self.color.valor, moneda=(self.moneda.value or "S/").strip(),
            impuesto_nombre=(self.impuesto_nombre.value or "IGV").strip(), impuesto_pct=pct,
            precios_incluyen_impuesto=self.regimen.value != "igv_mas", configurado=True)
        if self.logo:
            db.guardar_archivo("logo", self.logo, "image/png")
        usuario = self.admin_usuario.value.strip()
        try:
            db.crear_usuario(usuario, self.admin_nombre.value.strip(), "admin", self.admin_clave.value)
        except DatoDuplicado:
            pass   # un intento anterior ya lo creó: se reutiliza si la contraseña coincide
        cuenta, _ = db.autenticar(usuario, self.admin_clave.value)
        if not cuenta:
            self._error(f"El usuario «{usuario}» ya existe con otra contraseña. Usa otro nombre de usuario.")
            return
        creados = negocio.preparar(db, self.rubro, bool(self.ejemplos.value), cuenta["usuario"])
        app.recargar_ajustes()
        app.usuario = cuenta
        app.evento("configuracion.inicial", f"{self.nombre.value.strip()} · {config.RUBROS[self.rubro]['nombre']}")
        app.aplicar_marca()
        app.arrancar_ciclo()
        app.iniciar_sesion(cuenta)
        app.aviso(f"¡Listo! Se cargaron {creados} productos de ejemplo. Abre la caja y empieza a vender." if creados
                  else "¡Listo! Registra tus productos o impórtalos desde Excel.", tipo="ok", duracion=7000)
