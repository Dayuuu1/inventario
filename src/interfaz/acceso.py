"""Pantalla de inicio de sesión y cambio de contraseña."""

import flet as ft

from nucleo import config
from nucleo.seguridad import problema_contrasena

from . import estilo
from .estilo import Marca, accion, actualizar, boton, campo, secundario, tarea


class PantallaAcceso:
    def __init__(self, app):
        self.app = app
        from .shell import logo_marca
        ajustes = app.ajustes
        self.usuario = campo("Usuario", icono=ft.Icons.PERSON_OUTLINE, autofocus=True,
                             on_submit=tarea(self._entrar))
        self.contrasena = campo("Contraseña", icono=ft.Icons.LOCK_OUTLINE, contrasena=True,
                                on_submit=tarea(self._entrar))
        self.error = ft.Text("", size=12.5, color=estilo.ROJO, visible=False)
        rubro = (config.RUBROS.get(ajustes.get("rubro")) or {}).get("nombre", "")
        tarjeta = ft.Container(ft.Column([
            ft.Row([logo_marca(app, 64)], alignment=ft.MainAxisAlignment.CENTER),
            ft.Text(ajustes.get("empresa_nombre") or config.APP_NOMBRE, size=21, weight=ft.FontWeight.W_700,
                    text_align=ft.TextAlign.CENTER),
            secundario(ajustes.get("empresa_lema") or rubro, 13, text_align=ft.TextAlign.CENTER),
            ft.Container(height=10),
            self.usuario, self.contrasena, self.error,
            boton("Entrar", ft.Icons.LOGIN, tarea(self._entrar), "primario", alto=44),
            ft.Container(height=2),
            secundario("¿Olvidaste tu contraseña? Un administrador puede restablecerla en Ajustes › Usuarios.",
                       11.5, text_align=ft.TextAlign.CENTER),
        ], spacing=12, horizontal_alignment=ft.CrossAxisAlignment.STRETCH, tight=True),
            width=400, padding=ft.Padding.symmetric(horizontal=34, vertical=32), bgcolor=ft.Colors.SURFACE,
            border_radius=18, shadow=ft.BoxShadow(blur_radius=40, spread_radius=-10,
                                                  color=ft.Colors.with_opacity(0.30, "#0F172A")))
        pie = ft.Text(f"{config.APP_NOMBRE} {config.APP_VERSION} · {config.APP_DESCRIPCION} · Equipo {config.TERMINAL}",
                      size=11.5, color=ft.Colors.with_opacity(0.75, "#FFFFFF"))
        self.control = ft.Container(
            ft.Column([ft.Container(expand=True), tarjeta, ft.Container(expand=True), pie, ft.Container(height=14)],
                      horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=0),
            expand=True, alignment=ft.Alignment.CENTER,
            gradient=ft.LinearGradient(begin=ft.Alignment.TOP_LEFT, end=ft.Alignment.BOTTOM_RIGHT,
                                       colors=[Marca.lateral, estilo.mezclar(Marca.primario, "#0B1020", 0.55),
                                               Marca.lateral]))

    async def _entrar(self, _=None):
        app = self.app
        nombre, clave = (self.usuario.value or "").strip(), self.contrasena.value or ""
        if not nombre or not clave:
            self.error.value, self.error.visible = "Escribe tu usuario y tu contraseña", True
            actualizar(self.error)
            return
        ajustes = app.ajustes
        cuenta, motivo = app.db.autenticar(nombre, clave, int(ajustes.get("intentos_maximos") or 5),
                                           int(ajustes.get("bloqueo_minutos") or 5))
        if not cuenta:
            app.db.evento(None, "sesion.fallida", f"Usuario: {nombre[:40]}")
            self.error.value, self.error.visible = motivo, True
            self.contrasena.value = ""
            actualizar(self.error, self.contrasena)
            return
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
