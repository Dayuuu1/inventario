"""Pantalla de inicio de sesión (animada y personalizable) y cambio de contraseña.

- Fondo (Ajustes › Inicio de sesión): «aurora» (luces con los colores de la marca que se desplazan despacio),
  «imagen» (una foto propia con un velo oscuro y un acercamiento lento) o «solido» (degradado de la marca).
- A la izquierda, la marca: logo, nombre, una frase de bienvenida y un reloj; a la derecha, la tarjeta de acceso.
- Entrada escalonada (la tarjeta se desliza y aparece; los textos de la marca, detrás), sacudida si los datos son
  incorrectos y una salida suave al entrar. Con las animaciones apagadas todo aparece quieto.
- Recuerda el último usuario de este equipo para que solo haga falta escribir la contraseña.
"""

import asyncio
import random

import flet as ft

from nucleo import config
from nucleo.seguridad import problema_contrasena
from nucleo.utils import ahora, fecha_larga, saludo

from . import estilo
from .estilo import Marca, accion, actualizar, boton, campo, secundario, tarea

ENTRADA = ft.Animation(750, ft.AnimationCurve.EASE_OUT_CUBIC)
BLANCO_70 = ft.Colors.with_opacity(0.72, "#FFFFFF")
BLANCO_50 = ft.Colors.with_opacity(0.5, "#FFFFFF")


def _colores_aurora():
    base = Marca.primario
    return [base, estilo.mezclar(base, "#22D3EE", 0.5), estilo.mezclar(base, "#A855F7", 0.55),
            estilo.mezclar(base, "#F59E0B", 0.4)]


def _mancha(color, tam, izquierda, arriba, duracion=7000, opacidad=0.55):
    """Una luz difusa de la aurora (círculo con degradado radial hacia transparente)."""
    return ft.Container(width=tam, height=tam, left=izquierda, top=arriba, border_radius=tam / 2,
                        gradient=ft.RadialGradient(colors=[ft.Colors.with_opacity(opacidad, color),
                                                           ft.Colors.with_opacity(0, color)]),
                        animate_position=ft.Animation(duracion, ft.AnimationCurve.EASE_IN_OUT))


def _base():
    return ft.Container(left=0, top=0, right=0, bottom=0, gradient=ft.LinearGradient(
        begin=ft.Alignment.TOP_LEFT, end=ft.Alignment.BOTTOM_RIGHT,
        colors=[estilo.mezclar(Marca.primario, "#050816", 0.86), estilo.mezclar(Marca.primario, "#0B1020", 0.72),
                estilo.mezclar(Marca.primario, "#050816", 0.9)]))


def _velo(oscurecer):
    """Oscurece la imagen y, más a la izquierda, para que los textos blancos se lean siempre."""
    return ft.Container(left=0, top=0, right=0, bottom=0, gradient=ft.LinearGradient(
        begin=ft.Alignment.CENTER_LEFT, end=ft.Alignment.CENTER_RIGHT,
        colors=[ft.Colors.with_opacity(min(0.92, oscurecer + 0.25), "#05070D"),
                ft.Colors.with_opacity(oscurecer, "#05070D"),
                ft.Colors.with_opacity(max(0.0, oscurecer - 0.1), "#05070D")]))


def _vineta():
    return ft.Container(left=0, top=0, right=0, bottom=0, gradient=ft.RadialGradient(
        colors=[ft.Colors.with_opacity(0, "#000000"), ft.Colors.with_opacity(0.45, "#000000")], radius=1.1))


def construir_fondo(app, fondo, oscurecer, ancho, alto):
    """(control, manchas, imagen): el fondo elegido; manchas e imagen son lo que la animación mueve."""
    manchas, imagen = [], None
    capas = [_base()]
    if fondo == "imagen" and app.db.archivo("fondo_login"):
        imagen = ft.Container(ft.Image(src=app.db.archivo("fondo_login"), fit=ft.BoxFit.COVER, width=ancho,
                                       height=alto), left=0, top=0, right=0, bottom=0, scale=1.0,
                              animate_scale=ft.Animation(22000, ft.AnimationCurve.EASE_IN_OUT))
        capas += [imagen, _velo(oscurecer)]
    elif fondo == "aurora":
        tam = max(ancho, alto) * 0.62
        for n, color in enumerate(_colores_aurora()):
            x = ancho * (0.05 + 0.3 * n) - tam / 2
            y = alto * (0.25 if n % 2 else 0.7) - tam / 2
            manchas.append(_mancha(color, tam, x, y, 7000 + 900 * n, 0.62 if n else 0.78))
        capas += manchas + [_vineta()]
    else:
        capas.append(ft.Container(left=0, top=0, right=0, bottom=0, gradient=ft.LinearGradient(
            begin=ft.Alignment.TOP_LEFT, end=ft.Alignment.BOTTOM_RIGHT,
            colors=[Marca.lateral, estilo.mezclar(Marca.primario, "#0B1020", 0.45), Marca.lateral])))
    return ft.Stack(capas, expand=True), manchas, imagen


def vista_previa_fondo(app, fondo, oscurecer):
    """Miniatura para Ajustes › Inicio de sesión: el fondo con la marca y una tarjeta de muestra."""
    capa, _, _ = construir_fondo(app, fondo, oscurecer, 760, 230)
    from .shell import logo_marca
    marca = ft.Container(ft.Column([
        ft.Row([logo_marca(app, 30), ft.Text(app.ajustes.get("empresa_nombre") or config.APP_NOMBRE, size=13,
                                             weight=ft.FontWeight.W_700, color="#FFFFFF")], spacing=8),
        ft.Text(app.ajustes.get("login_mensaje") or app.ajustes.get("empresa_lema") or "Tu negocio, en orden.",
                size=20, weight=ft.FontWeight.W_800, color="#FFFFFF", max_lines=2, width=330),
    ], spacing=14, alignment=ft.MainAxisAlignment.CENTER), left=26, top=0, bottom=0)
    barra = lambda ancho_, alto_=9, color=ft.Colors.SURFACE_CONTAINER_HIGHEST: ft.Container(  # noqa: E731
        width=ancho_, height=alto_, border_radius=5, bgcolor=color)
    tarjeta = ft.Container(ft.Column([barra(90, 12, ft.Colors.ON_SURFACE_VARIANT), barra(150), barra(150),
                                      barra(150, 22, Marca.boton)], spacing=10), right=34, top=40, width=190,
                           height=150, padding=18, bgcolor=ft.Colors.SURFACE, border_radius=14,
                           shadow=ft.BoxShadow(blur_radius=30, color=ft.Colors.with_opacity(0.4, "#000000")))
    return ft.Stack([capa, marca, tarjeta], expand=True)


class PantallaAcceso:
    def __init__(self, app):
        self.app = app
        from .shell import logo_marca
        ajustes = app.ajustes
        self.animar = bool(ajustes.get("login_animaciones", True))
        ultimo = ajustes.get("login_ultimo_usuario") or ""
        self.usuario = campo("Usuario", ultimo, icono=ft.Icons.PERSON_OUTLINE, autofocus=not ultimo,
                             on_submit=tarea(self._entrar), text_size=14.5,
                             content_padding=ft.Padding.symmetric(horizontal=14, vertical=15))
        self.contrasena = campo("Contraseña", icono=ft.Icons.LOCK_OUTLINE, contrasena=True, autofocus=bool(ultimo),
                                on_submit=tarea(self._entrar), text_size=14.5,
                                content_padding=ft.Padding.symmetric(horizontal=14, vertical=15))
        self.error_texto = ft.Text("", size=12.5, color=estilo.ROJO, expand=True)
        self.error = ft.Container(ft.Row([ft.Icon(ft.Icons.ERROR_OUTLINE, color=estilo.ROJO, size=18),
                                          self.error_texto], spacing=8),
                                  bgcolor=estilo.suave(estilo.ROJO, 0.08), border_radius=10, padding=10,
                                  visible=False)
        self.entrar_texto = ft.Row([ft.Text("Entrar", size=15, weight=ft.FontWeight.W_700, color="#FFFFFF"),
                                    ft.Icon(ft.Icons.ARROW_FORWARD, color="#FFFFFF", size=19)], spacing=8,
                                   alignment=ft.MainAxisAlignment.CENTER)
        self.entrar_girando = ft.Row([ft.ProgressRing(width=20, height=20, stroke_width=2.5, color="#FFFFFF")],
                                     alignment=ft.MainAxisAlignment.CENTER, visible=False)
        self.boton = ft.Container(ft.Stack([self.entrar_texto, self.entrar_girando]), height=50, border_radius=12,
                                  gradient=ft.LinearGradient(colors=[Marca.boton, estilo.mezclar(Marca.boton, "#000000",
                                                                                               0.18)]),
                                  alignment=ft.Alignment.CENTER, ink=True, on_click=tarea(self._entrar),
                                  shadow=ft.BoxShadow(blur_radius=18, spread_radius=-6, offset=ft.Offset(0, 8),
                                                      color=ft.Colors.with_opacity(0.55, Marca.boton)),
                                  animate_scale=ft.Animation(160, ft.AnimationCurve.EASE_OUT), scale=1.0)

        async def presionar(e):
            self.boton.scale = 1.02 if e.data in (True, "true") else 1.0
            actualizar(self.boton)
        self.boton.on_hover = presionar

        hora = ahora()
        self.saludo = ft.Text(f"{saludo(hora)}", size=14, color=ft.Colors.ON_SURFACE_VARIANT)
        self.tarjeta = ft.Container(ft.Column([
            self.saludo,
            ft.Text("Inicia sesión", size=28, weight=ft.FontWeight.W_800),
            secundario("Ingresa con tu usuario y contraseña para continuar.", 13.5),
            ft.Container(height=6),
            self.usuario, self.contrasena, self.error,
            ft.Container(height=2),
            self.boton,
            ft.Container(height=4),
            ft.Row([ft.Icon(ft.Icons.HELP_OUTLINE, size=15, color=ft.Colors.ON_SURFACE_VARIANT),
                    secundario("¿Olvidaste tu contraseña? Un administrador puede restablecerla en Ajustes › "
                               "Usuarios.", 11.5, expand=True)], spacing=8,
                   vertical_alignment=ft.CrossAxisAlignment.START),
        ], spacing=14, tight=True, horizontal_alignment=ft.CrossAxisAlignment.STRETCH),
            width=420, padding=ft.Padding.symmetric(horizontal=38, vertical=40),
            bgcolor=ft.Colors.with_opacity(0.97, ft.Colors.SURFACE), border_radius=24,
            border=ft.Border.all(1, ft.Colors.with_opacity(0.18, "#FFFFFF")),
            shadow=ft.BoxShadow(blur_radius=60, spread_radius=-8, offset=ft.Offset(0, 24),
                                color=ft.Colors.with_opacity(0.5, "#000000")),
            opacity=0 if self.animar else 1, offset=ft.Offset(0.08, 0) if self.animar else ft.Offset(0, 0),
            scale=0.97 if self.animar else 1, animate_opacity=ENTRADA, animate_offset=ENTRADA,
            animate_scale=ENTRADA)

        # Panel de la marca
        rubro = (config.RUBROS.get(ajustes.get("rubro")) or {}).get("nombre", "")
        mensaje = ajustes.get("login_mensaje") or ajustes.get("empresa_lema") or "Tu negocio, en orden."
        self.reloj = ft.Text("", size=40, weight=ft.FontWeight.W_300, color="#FFFFFF")
        self.fecha = ft.Text("", size=13.5, color=BLANCO_70)
        self._pintar_reloj()
        chips = [("Punto de venta", ft.Icons.POINT_OF_SALE_OUTLINED),
                 ("Inventario y kardex", ft.Icons.INVENTORY_2_OUTLINED),
                 ("Facturación electrónica" if ajustes.get("sunat_activo") else "Reportes al instante",
                  ft.Icons.CLOUD_DONE_OUTLINED if ajustes.get("sunat_activo") else ft.Icons.INSIGHTS)]
        self.escalonados = [
            ft.Row([logo_marca(app, 54), ft.Column([
                ft.Text(ajustes.get("empresa_nombre") or config.APP_NOMBRE, size=20, weight=ft.FontWeight.W_700,
                        color="#FFFFFF", max_lines=2, overflow=ft.TextOverflow.ELLIPSIS),
                ft.Text(rubro or config.APP_DESCRIPCION, size=13, color=BLANCO_70)], spacing=1, tight=True,
                expand=True)], spacing=16),
            ft.Text("BIENVENIDO", size=12, weight=ft.FontWeight.W_700, color=estilo.mezclar(Marca.acento_oscuro,
                                                                                           "#FFFFFF", 0.3),
                    style=ft.TextStyle(letter_spacing=3)),
            ft.Text(mensaje, size=46, weight=ft.FontWeight.W_800, color="#FFFFFF", max_lines=3,
                    style=ft.TextStyle(height=1.1)),
            ft.Text("Ventas, inventario y caja de tu negocio en un solo lugar.", size=16, color=BLANCO_70),
            ft.Row([ft.Container(ft.Row([ft.Icon(i, size=16, color="#FFFFFF"), ft.Text(t, size=12.5, color="#FFFFFF")],
                                        spacing=7, tight=True),
                                 padding=ft.Padding.symmetric(horizontal=12, vertical=7), border_radius=20,
                                 bgcolor=ft.Colors.with_opacity(0.12, "#FFFFFF"),
                                 border=ft.Border.all(1, ft.Colors.with_opacity(0.18, "#FFFFFF")))
                    for t, i in chips], spacing=8, wrap=True),
            ft.Column([self.reloj, self.fecha], spacing=0),
        ]
        for control in self.escalonados:
            control.opacity = 0 if self.animar else 1
            control.offset = ft.Offset(0, 0.25) if self.animar else ft.Offset(0, 0)
            control.animate_opacity = ENTRADA
            control.animate_offset = ENTRADA
        logo_fila, etiqueta, titulo, subtitulo, chips_fila, reloj = self.escalonados
        self.panel_marca = ft.Container(ft.Column([
            logo_fila,
            ft.Container(expand=True),
            etiqueta, ft.Container(ft.Column([titulo], tight=True), width=600), subtitulo,
            ft.Container(height=8), chips_fila,
            ft.Container(expand=True),
            ft.Row([reloj, ft.Container(expand=True),
                    ft.Text(f"{config.APP_NOMBRE} {config.APP_VERSION} · Equipo {config.TERMINAL}"
                            + (f" · conectada a {app.db._con.info.get('nombre', '')}" if app.db.remota else ""),
                            size=11.5, color=BLANCO_50)], vertical_alignment=ft.CrossAxisAlignment.END),
        ], spacing=10), padding=ft.Padding.only(left=64, right=40, top=52, bottom=44), expand=True,
            animate_opacity=ft.Animation(300, ft.AnimationCurve.EASE_IN))

        ancho = float(getattr(app.page, "width", None) or 1366)
        alto = float(getattr(app.page, "height", None) or 768)
        fondo, self.manchas, self.imagen = construir_fondo(app, ajustes.get("login_fondo") or "aurora",
                                                          float(ajustes.get("login_oscurecer") or 0.45), ancho, alto)
        self.control = ft.Stack([
            fondo,
            ft.Row([self.panel_marca,
                    ft.Container(self.tarjeta, width=560, alignment=ft.Alignment.CENTER,
                                 padding=ft.Padding.only(right=40))], expand=True, spacing=0),
        ], expand=True)
        app.page.run_task(self._animar)

    # ── Animaciones ──

    def _visible(self):
        return self.app.vista == "acceso" and self.app.raiz.content is self.control

    def _pintar_reloj(self):
        momento = ahora()
        self.reloj.value = f"{momento:%H:%M}"
        self.fecha.value = fecha_larga(momento.date()).capitalize()

    def _mover_aurora(self):
        ancho = float(getattr(self.app.page, "width", None) or 1366)
        alto = float(getattr(self.app.page, "height", None) or 768)
        for mancha in self.manchas:
            mancha.left = random.uniform(-0.25, 0.85) * ancho
            mancha.top = random.uniform(-0.35, 0.75) * alto

    async def _animar(self):
        await asyncio.sleep(0.08)
        if not self._visible():
            return
        if self.animar:
            self.tarjeta.opacity, self.tarjeta.offset, self.tarjeta.scale = 1, ft.Offset(0, 0), 1
            actualizar(self.tarjeta)
            for control in self.escalonados:
                await asyncio.sleep(0.11)
                control.opacity, control.offset = 1, ft.Offset(0, 0)
                actualizar(control)
        vuelta, cerca = 0, False
        while self._visible():
            if self.animar and vuelta % 13 == 0:      # cada ~6,5 s
                self._mover_aurora()
                actualizar(*self.manchas)
            if self.animar and self.imagen is not None and vuelta % 44 == 0:   # acercamiento lento (22 s)
                cerca = not cerca
                self.imagen.scale = 1.08 if cerca else 1.0
                actualizar(self.imagen)
            if vuelta % 20 == 0:
                self._pintar_reloj()
                actualizar(self.reloj, self.fecha)
            vuelta += 1
            await asyncio.sleep(0.5)

    async def _sacudir(self):
        if not self.animar:
            return
        self.tarjeta.animate_offset = ft.Animation(70, ft.AnimationCurve.EASE_IN_OUT)
        for dx in (0.025, -0.025, 0.018, -0.018, 0.008, 0):
            self.tarjeta.offset = ft.Offset(dx, 0)
            actualizar(self.tarjeta)
            await asyncio.sleep(0.07)
        self.tarjeta.animate_offset = ENTRADA

    def _ocupado(self, si):
        self.entrar_texto.visible = not si
        self.entrar_girando.visible = si
        self.boton.disabled = si
        actualizar(self.boton)

    async def _error(self, texto_):
        self.error_texto.value = texto_
        self.error.visible = True
        actualizar(self.error)
        await self._sacudir()

    async def _entrar(self, _=None):
        app = self.app
        nombre, clave = (self.usuario.value or "").strip(), self.contrasena.value or ""
        if not nombre or not clave:
            await self._error("Escribe tu usuario y tu contraseña")
            return
        self._ocupado(True)
        ajustes = app.ajustes
        cuenta, motivo = app.db.autenticar(nombre, clave, int(ajustes.get("intentos_maximos") or 5),
                                           int(ajustes.get("bloqueo_minutos") or 5))
        if not cuenta:
            app.db.evento(None, "sesion.fallida", f"Usuario: {nombre[:40]}")
            self._ocupado(False)
            self.contrasena.value = ""
            actualizar(self.contrasena)
            await self._error(motivo)
            try:
                await self.contrasena.focus()
            except Exception:
                pass
            return
        app.db.guardar_ajustes(login_ultimo_usuario=cuenta["usuario"])
        app.ajustes["login_ultimo_usuario"] = cuenta["usuario"]
        if self.animar:   # salida suave antes de mostrar el sistema
            self.tarjeta.opacity, self.tarjeta.scale = 0, 0.94
            self.panel_marca.opacity = 0
            actualizar(self.tarjeta, self.panel_marca)
            await asyncio.sleep(0.32)
        app.iniciar_sesion(cuenta)


def dialogo_cambiar_contrasena(app, cuenta, propia=True):
    """Cambia la contraseña: la propia pide la actual; un administrador puede restablecer la de otro."""
    actual = campo("Contraseña actual", contrasena=True, autofocus=True) if propia else None
    nueva = campo("Nueva contraseña", contrasena=True, autofocus=not propia)
    repetir = campo("Repite la nueva contraseña", contrasena=True)
    error = ft.Text("", size=12.5, color=estilo.ROJO, visible=False)

    async def guardar(_=None):
        if propia and not app.db.verificar_contrasena_usuario(cuenta["id"], actual.value or ""):
            error.value, error.visible = "La contraseña actual no es correcta", True
        elif (problema := problema_contrasena(nueva.value or "", cuenta["usuario"])):
            error.value, error.visible = problema, True
        elif nueva.value != repetir.value:
            error.value, error.visible = "Las contraseñas no coinciden", True
        else:
            app.db.cambiar_contrasena(cuenta["id"], nueva.value)
            app.evento("usuario.contrasena", f"Cuenta: {cuenta['usuario']}")
            app.cerrar_dialogo()
            app.aviso("Contraseña actualizada", tipo="ok")
            return
        actualizar(error)

    campos = [c for c in (actual, nueva, repetir) if c]
    app.dialogo("Cambiar contraseña" if propia else f"Nueva contraseña para {cuenta['usuario']}", ft.Column([
        secundario("Al menos 8 caracteres, con letras y números.", 12.5), *campos, error], tight=True, spacing=14), [
        boton("Cancelar", on_click=accion(app.cerrar_dialogo), tipo="fantasma"),
        boton("Guardar", ft.Icons.CHECK, on_click=tarea(guardar), tipo="primario"),
    ], ancho=380, icono=ft.Icons.PASSWORD, color_icono=Marca.primario)
