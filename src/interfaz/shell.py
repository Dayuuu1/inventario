"""Marco de la administración: barra lateral (marca, secciones por grupo, usuario) y barra de estado."""

import flet as ft

from nucleo import config, red, sunat
from nucleo.utils import fecha_corta, fh_desde, iniciales

from . import estilo
from .app import ANCHO_LATERAL, SECCIONES
from .estilo import Marca, accion, actualizar, suave


def logo_marca(app, tam=38, fondo_claro=True):
    logo = app.logo()
    if logo:
        return ft.Container(width=tam, height=tam, border_radius=tam * 0.26, bgcolor="#FFFFFF" if fondo_claro else None,
                            padding=3, alignment=ft.Alignment.CENTER,
                            content=ft.Image(src=logo, fit=ft.BoxFit.CONTAIN, width=tam - 6, height=tam - 6))
    icono = getattr(ft.Icons, (config.RUBROS.get(app.ajustes.get("rubro")) or {}).get("icono", ""),
                    ft.Icons.STOREFRONT_OUTLINED)
    return ft.Container(width=tam, height=tam, border_radius=tam * 0.26, bgcolor=Marca.boton,
                        alignment=ft.Alignment.CENTER, content=ft.Icon(icono, size=tam * 0.56, color="#FFFFFF"))


class Shell:
    def __init__(self, app):
        self.app = app
        self.items = {}
        self.zonas = {}                 # componentes que explica el recorrido general (guia.py)
        self.y_menu = {}                # altura aproximada de cada ítem del menú (para ubicar la tarjeta de la guía)
        # Cada vista entra con un fundido suave (las vistas llevan una clave propia para que se note el cambio).
        self.transicion = ft.AnimatedSwitcher(ft.Container(), transition=ft.AnimatedSwitcherTransition.FADE,
                                              duration=240, reverse_duration=120,
                                              switch_in_curve=ft.AnimationCurve.EASE_OUT_CUBIC,
                                              switch_out_curve=ft.AnimationCurve.EASE_IN, expand=True)
        self.area = ft.Container(self.transicion, expand=True, bgcolor=ft.Colors.SURFACE_CONTAINER_LOW)
        self.caja_punto = estilo.punto(estilo.GRIS)
        self.caja_texto = ft.Text("", size=11.5, color=ft.Colors.ON_SURFACE_VARIANT)
        self.sunat_icono = ft.Icon(ft.Icons.CLOUD_DONE_OUTLINED, size=14)
        self.sunat_texto = ft.Text("", size=11.5, weight=ft.FontWeight.W_600)
        self.red_texto = ft.Text("", size=11.5, color=ft.Colors.ON_SURFACE_VARIANT)
        self.red_chip = ft.Container(ft.Row([ft.Icon(ft.Icons.LAN_OUTLINED, size=13, color=estilo.VERDE),
                                             self.red_texto], spacing=5, tight=True), visible=False,
                                     on_click=accion(self._ver_red), ink=True, border_radius=6,
                                     padding=ft.Padding.symmetric(horizontal=6, vertical=2))
        self.sunat_chip = ft.Container(ft.Row([self.sunat_icono, self.sunat_texto], spacing=5, tight=True),
                                       padding=ft.Padding.symmetric(horizontal=8, vertical=2), border_radius=6,
                                       on_click=accion(app.ir, "electronicos"), visible=False, ink=True,
                                       tooltip="Comprobantes electrónicos: ver la cola de envío a SUNAT")
        almacen = app.db.almacen(app.db.almacen_de_venta())
        barra_estado = ft.Container(
            height=28, bgcolor=ft.Colors.SURFACE, padding=ft.Padding.only(left=6, right=16),
            border=ft.Border(top=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT)),
            content=ft.Row([
                estilo.zona(self.zonas, "ayuda", self._menu_ayuda()),
                ft.Container(width=1, height=12, bgcolor=ft.Colors.OUTLINE_VARIANT),
                self.caja_punto, self.caja_texto,
                ft.Container(width=1, height=12, bgcolor=ft.Colors.OUTLINE_VARIANT),
                self.sunat_chip, ft.Container(expand=True),
                ft.Icon(ft.Icons.WAREHOUSE_OUTLINED, size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                estilo.secundario(f"Vende desde: {almacen['nombre'] if almacen else '—'}", 11.5),
                ft.Container(width=1, height=12, bgcolor=ft.Colors.OUTLINE_VARIANT),
                self.red_chip,
                estilo.secundario(f"Equipo: {config.TERMINAL}", 11.5),
                ft.Container(width=1, height=12, bgcolor=ft.Colors.OUTLINE_VARIANT),
                estilo.secundario(f"{config.APP_NOMBRE} {config.APP_VERSION}", 11.5),
            ], spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER))
        self.zonas["estado"] = barra_estado
        self.lateral = ft.Container(width=ANCHO_LATERAL, bgcolor=Marca.lateral, content=self._lateral())
        self.control = ft.Row([
            self.lateral,
            ft.Column([self.area, barra_estado], expand=True, spacing=0),
        ], expand=True, spacing=0, vertical_alignment=ft.CrossAxisAlignment.STRETCH)
        self.actualizar_estado()

    def _lateral(self):
        app = self.app
        ajustes = app.ajustes
        claro = "#F8FAFC"
        rubro = (config.RUBROS.get(ajustes.get("rubro")) or {}).get("nombre", config.APP_DESCRIPCION)
        cabecera = ft.Container(ft.Row([
            logo_marca(app, 40),
            ft.Column([
                ft.Text(ajustes.get("empresa_nombre") or config.APP_NOMBRE, size=14.5, weight=ft.FontWeight.W_700,
                        color=claro, max_lines=2, overflow=ft.TextOverflow.ELLIPSIS),
                ft.Text(rubro, size=11.5, color=Marca.lateral_texto, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
            ], spacing=1, expand=True, tight=True),
        ], spacing=12), padding=ft.Padding.only(left=18, right=12, top=20, bottom=12))

        items, grupo_actual = [], None
        # Alturas aproximadas (cabecera de 72 px u 88 si el nombre ocupa dos líneas; títulos de grupo de 30 px e
        # ítems de 40, separados por 2): solo sirven para poner la tarjeta de la guía junto al ítem que explica.
        y = 88 if len(ajustes.get("empresa_nombre") or config.APP_NOMBRE) > 18 else 72
        con_sunat = bool(ajustes.get("sunat_activo")) or bool(app.db._valor("SELECT 1 FROM cpe LIMIT 1"))
        for clave, texto_, icono, icono_activo, grupo in SECCIONES:
            if not app.disponible(clave) or clave == "electronicos" and not con_sunat:
                continue
            if grupo != grupo_actual and grupo:
                y += 30
                items.append(ft.Container(
                    ft.Text(grupo.upper(), size=10, weight=ft.FontWeight.W_600,
                            color=ft.Colors.with_opacity(0.45, "#FFFFFF"), style=ft.TextStyle(letter_spacing=1)),
                    padding=ft.Padding.only(left=22, top=12, bottom=4)))
            grupo_actual = grupo
            items.append(self._item(clave, texto_, icono, icono_activo))
            self.zonas[f"menu:{clave}"] = items[-1]
            self.y_menu[f"menu:{clave}"] = y + 20
            y += 42

        vender = ft.Container(
            ft.Row([ft.Icon(ft.Icons.ADD_SHOPPING_CART, size=19, color="#FFFFFF"),
                    ft.Text("Nueva venta", size=13.5, weight=ft.FontWeight.W_600, color="#FFFFFF"),
                    ft.Text("F1", size=11, color=ft.Colors.with_opacity(0.7, "#FFFFFF"))], spacing=10,
                   alignment=ft.MainAxisAlignment.CENTER),
            bgcolor=Marca.boton, border_radius=10, height=42, on_click=accion(app.ir, "vender"), ink=True,
            tooltip="Ir al punto de venta (F1)", margin=ft.Margin.symmetric(horizontal=14),
            visible=app.disponible("vender"))
        self.zonas["nueva_venta"] = vender

        usuario = app.usuario
        rol = config.ROLES[usuario["rol"]][0]
        menu = ft.PopupMenuButton(
            icon=ft.Icons.MORE_VERT, icon_color=Marca.lateral_texto, tooltip="Opciones de la cuenta",
            items=[
                ft.PopupMenuItem(content="Cambiar mi contraseña", icon=ft.Icons.PASSWORD,
                                 on_click=accion(self._cambiar_contrasena)),
                ft.PopupMenuItem(content="Bloquear (Ctrl+L)", icon=ft.Icons.LOCK_OUTLINE,
                                 on_click=accion(app.cerrar_sesion, "Bloqueo manual")),
                ft.PopupMenuItem(content="Cerrar sesión", icon=ft.Icons.LOGOUT,
                                 on_click=accion(app.cerrar_sesion, "Cierre manual")),
            ])
        tarjeta_usuario = ft.Container(ft.Row([
            ft.Container(width=34, height=34, border_radius=17, bgcolor=suave(Marca.primario, 0.35),
                         alignment=ft.Alignment.CENTER,
                         content=ft.Text(iniciales(usuario["nombre"]), size=12.5, weight=ft.FontWeight.W_700,
                                         color=claro)),
            ft.Column([ft.Text(usuario["nombre"], size=13, weight=ft.FontWeight.W_600, color=claro, max_lines=1,
                               overflow=ft.TextOverflow.ELLIPSIS),
                       ft.Text(rol, size=11, color=Marca.lateral_texto)], spacing=0, expand=True, tight=True),
            menu,
        ], spacing=10), padding=ft.Padding.only(left=16, right=6, top=10, bottom=12),
            border=ft.Border(top=ft.BorderSide(1, ft.Colors.with_opacity(0.08, "#FFFFFF"))))
        self.zonas["usuario"] = tarjeta_usuario

        return ft.Column([
            cabecera,
            ft.Column(items, spacing=2, scroll=ft.ScrollMode.AUTO, expand=True),
            ft.Container(height=8),
            vender,
            ft.Container(height=12),
            tarjeta_usuario,
        ], spacing=0, expand=True)

    def _menu_ayuda(self):
        app = self.app
        self.item_automaticas = ft.PopupMenuItem(content="Mostrar la guía al entrar a cada vista por primera vez",
                                                 checked=app.guia.automaticas(),
                                                 on_click=accion(self._alternar_automaticas))
        return ft.PopupMenuButton(
            content=ft.Container(ft.Row([ft.Icon(ft.Icons.HELP_OUTLINE, size=15, color=Marca.acento_claro),
                                         ft.Text("Ayuda", size=11.5, weight=ft.FontWeight.W_600,
                                                 color=Marca.acento_claro)], spacing=5, tight=True),
                                 padding=ft.Padding.symmetric(horizontal=8, vertical=3), border_radius=6),
            tooltip="Guías de uso y atajos de teclado", menu_position=ft.PopupMenuPosition.OVER,
            items=[
                ft.PopupMenuItem(content="Guía de esta vista", icon=ft.Icons.TOUR_OUTLINED,
                                 on_click=accion(self._guia_de_esta_vista)),
                ft.PopupMenuItem(content="Recorrido por el programa", icon=ft.Icons.EXPLORE_OUTLINED,
                                 on_click=accion(app.guia.iniciar, "general")),
                ft.PopupMenuItem(content="Atajos de teclado", icon=ft.Icons.KEYBOARD_OUTLINED,
                                 on_click=accion(self._atajos)),
                ft.PopupMenuItem(),
                self.item_automaticas,
                ft.PopupMenuItem(content="Volver a mostrar todas las guías", icon=ft.Icons.RESTART_ALT,
                                 on_click=accion(self._reiniciar_guias)),
            ])

    def _guia_de_esta_vista(self):
        if not self.app.guia.iniciar(self.app.seccion):
            self.app.aviso("Esta vista no tiene una guía.", tipo="info")

    def _atajos(self):
        from .guia import dialogo_atajos
        dialogo_atajos(self.app)

    def _alternar_automaticas(self):
        valor = not self.app.guia.automaticas()
        self.app.guia.fijar_automaticas(valor)
        self.item_automaticas.checked = valor
        self.app.aviso("Las guías se mostrarán al entrar por primera vez a cada vista." if valor else
                       "Las guías ya no se mostrarán solas; las tienes aquí, en «Ayuda».", tipo="info")

    def _reiniciar_guias(self):
        self.app.guia.reiniciar()
        self.item_automaticas.checked = True
        self.app.guia.iniciar("general", automatica=True)

    def _item(self, clave, texto_, icono, icono_activo):
        indicador = ft.Container(width=3, height=20, border_radius=2, bgcolor=None)
        icono_c = ft.Icon(icono, size=20, color=Marca.lateral_texto)
        texto_c = ft.Text(texto_, size=13.5, color=Marca.lateral_texto, weight=ft.FontWeight.W_500)
        fila = ft.Container(
            ft.Row([indicador, icono_c, texto_c], spacing=12),
            height=40, border_radius=9, padding=ft.Padding.only(left=4, right=12),
            margin=ft.Margin.symmetric(horizontal=12), on_click=accion(self.app.ir, clave), ink=True)

        async def hover(e):
            if self.app.seccion != clave:
                fila.bgcolor = ft.Colors.with_opacity(0.06, "#FFFFFF") if e.data in (True, "true") else None
                actualizar(fila)
        fila.on_hover = hover
        self.items[clave] = (fila, indicador, icono_c, texto_c, icono, icono_activo)
        return fila

    def mostrar(self, clave, contenido):
        for k, (fila, indicador, icono_c, texto_c, icono, icono_activo) in self.items.items():
            activo = k == clave
            fila.bgcolor = ft.Colors.with_opacity(0.13, "#FFFFFF") if activo else None
            indicador.bgcolor = Marca.acento_oscuro if activo else None
            icono_c.name = icono_activo if activo else icono
            icono_c.color = "#FFFFFF" if activo else Marca.lateral_texto
            texto_c.color = "#FFFFFF" if activo else Marca.lateral_texto
            texto_c.weight = ft.FontWeight.W_600 if activo else ft.FontWeight.W_500
        self.transicion.content = contenido

    def actualizar_estado(self):
        caja = self.app.caja()
        if caja:
            self.caja_punto.bgcolor = estilo.VERDE
            self.caja_texto.value = (f"Caja abierta por {caja['usuario']} desde las "
                                     f"{fh_desde(caja['abierta']):%H:%M del %d/%m}")
        else:
            self.caja_punto.bgcolor = estilo.GRIS
            self.caja_texto.value = "Caja cerrada"
        self._estado_sunat()
        self._estado_red()
        actualizar(self.caja_punto, self.caja_texto, self.sunat_chip, self.red_chip)

    def _estado_red(self):
        db = self.app.db
        servidor = red.servidor_activo()
        if db.remota:
            self.red_texto.value = f"Conectada a {db._con.info.get('nombre', '') or db._con.servidor}"
        elif servidor is not None:
            n = len(servidor.terminales())
            self.red_texto.value = "PC principal · " + (f"{n} terminal{'es' if n != 1 else ''} conectada"
                                                         f"{'s' if n != 1 else ''}" if n else "sin terminales")
        self.red_chip.visible = db.remota or servidor is not None

    def _ver_red(self):
        if self.app.puede("ajustes"):
            self.app.ir("ajustes")
            vista = self.app.secciones.get("ajustes")
            if vista:
                vista.mostrar("red")

    def _estado_sunat(self):
        ajustes = self.app.ajustes
        self.sunat_chip.visible = sunat.activo(ajustes) and self.app.puede("electronicos")
        if not self.sunat_chip.visible:
            return
        r = sunat.contar(self.app.db)
        if r["con_problemas"]:
            color, icono = estilo.ROJO, ft.Icons.ERROR_OUTLINE
            texto_ = f"SUNAT: {r['con_problemas']} con problemas"
        elif r["por_enviar"]:
            color, icono = estilo.AMBAR, ft.Icons.CLOUD_UPLOAD_OUTLINED
            texto_ = f"SUNAT: {r['por_enviar']} por enviar" + (
                f" (hasta el {fecha_corta(r['primer_vencimiento'])})" if r["primer_vencimiento"] else "")
        else:
            color, icono = estilo.VERDE, ft.Icons.CLOUD_DONE_OUTLINED
            texto_ = "SUNAT al día"
        if ajustes.get("sunat_proveedor") == "prueba":
            texto_ += " · modo de prueba"
        self.sunat_icono.name, self.sunat_icono.color = icono, color
        self.sunat_texto.value, self.sunat_texto.color = texto_, color

    def _cambiar_contrasena(self):
        from .acceso import dialogo_cambiar_contrasena
        dialogo_cambiar_contrasena(self.app, self.app.usuario)
