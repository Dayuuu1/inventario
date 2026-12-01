"""Aplicación: arranque, sesión, navegación entre secciones y servicios comunes (diálogos, avisos, archivos).

- Primer arranque: asistente de configuración (rubro, negocio, impuestos y la cuenta de administrador).
- Luego: pantalla de inicio de sesión; cada rol ve solo las secciones que le corresponden (config.PERMISOS).
- La sesión se cierra sola tras el tiempo de inactividad configurado, salvo que haya una venta a medio hacer.
- Guías de uso (guia.py): la primera vez, un recorrido por el programa y luego la guía de cada vista al abrirla.
- Una vez al día se guarda una copia local de la base y, si se configuró, otra en una unidad externa.
"""

import asyncio
import logging
import os
import threading
import time
from logging.handlers import RotatingFileHandler

import flet as ft

from nucleo import config, respaldo, ventas
from nucleo.basedatos import BaseDatos
from nucleo.utils import abrir_con_sistema, ahora, dinero, escribir_atomico, fh_texto, hoy, nombre_archivo

from . import estilo
from .estilo import Marca, accion, actualizar, boton, secundario
from .guia import Guia

log = logging.getLogger("inventapro")

# (clave, texto, icono, icono activo, grupo)
SECCIONES = [
    ("panel", "Panel", ft.Icons.DASHBOARD_OUTLINED, ft.Icons.DASHBOARD, ""),
    ("vender", "Vender", ft.Icons.POINT_OF_SALE_OUTLINED, ft.Icons.POINT_OF_SALE, "Ventas"),
    ("ventas", "Ventas", ft.Icons.RECEIPT_LONG_OUTLINED, ft.Icons.RECEIPT_LONG, "Ventas"),
    ("caja", "Caja", ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED, ft.Icons.ACCOUNT_BALANCE_WALLET, "Ventas"),
    ("clientes", "Clientes", ft.Icons.PEOPLE_OUTLINE, ft.Icons.PEOPLE, "Ventas"),
    ("productos", "Productos", ft.Icons.INVENTORY_2_OUTLINED, ft.Icons.INVENTORY_2, "Inventario"),
    ("inventario", "Inventario", ft.Icons.WAREHOUSE_OUTLINED, ft.Icons.WAREHOUSE, "Inventario"),
    ("compras", "Compras", ft.Icons.SHOPPING_CART_OUTLINED, ft.Icons.SHOPPING_CART, "Inventario"),
    ("proveedores", "Proveedores", ft.Icons.LOCAL_SHIPPING_OUTLINED, ft.Icons.LOCAL_SHIPPING, "Inventario"),
    ("reportes", "Reportes", ft.Icons.ASSESSMENT_OUTLINED, ft.Icons.ASSESSMENT, "Gestión"),
    ("ajustes", "Ajustes", ft.Icons.SETTINGS_OUTLINED, ft.Icons.SETTINGS, "Gestión"),
]
ANCHO_LATERAL = 236


def _registro_de_eventos():
    os.makedirs(config.DATOS_DIR, exist_ok=True)
    raiz = logging.getLogger("inventapro")
    if not raiz.handlers:
        manejador = RotatingFileHandler(config.REGISTRO_PATH, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
        manejador.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
        raiz.addHandler(manejador)
        raiz.setLevel(logging.INFO)


class App:
    def __init__(self, page: ft.Page):
        _registro_de_eventos()
        self.page = page
        self.db = BaseDatos()
        self.ajustes = self.db.ajustes()
        self.usuario = None
        self.vista = None               # "bienvenida" | "acceso" | "admin"
        self.seccion = "panel"
        self.secciones = {}
        self.shell = None
        self._ultimo_uso = time.monotonic()
        self._cerrando = False
        self._ciclo_activo = False
        self._dia = hoy()

        estilo.al_actividad = self._actividad
        estilo.al_error = self._error_inesperado
        self._pila = []                 # diálogos abiertos por la app (los avisos van aparte)
        self.selector = ft.FilePicker()
        self.guia = Guia(self)
        Marca.fijar(self.ajustes["color_primario"])
        page.title = self.titulo_ventana()
        page.padding = 0
        page.spacing = 0
        page.theme = estilo.tema(Marca.primario)
        page.dark_theme = estilo.tema(Marca.primario, oscuro=True)
        page.theme_mode = ft.ThemeMode.DARK if self.ajustes.get("tema") == "dark" else ft.ThemeMode.LIGHT
        page.bgcolor = ft.Colors.SURFACE_CONTAINER_LOW
        try:
            page.locale_configuration = ft.LocaleConfiguration(
                supported_locales=[ft.Locale("es", "PE"), ft.Locale("es"), ft.Locale("en", "US")],
                current_locale=ft.Locale("es", "PE"))
        except (AttributeError, TypeError):
            pass
        page.on_keyboard_event = self._tecla
        page.on_disconnect = self._desconectado
        if not page.web:
            page.window.prevent_close = True
            page.window.on_event = self._evento_ventana
        self.raiz = ft.Container(expand=True)
        page.add(self.raiz)

    # ── Arranque ──

    async def iniciar(self):
        if not self.db.hay_usuarios():
            from .bienvenida import Bienvenida
            self.vista = "bienvenida"
            self.raiz.content = Bienvenida(self).control
            self.page.update()
            return
        self.mostrar_acceso()
        self.arrancar_ciclo()

    def arrancar_ciclo(self):
        if not self._ciclo_activo:
            self._ciclo_activo = True
            self.page.run_task(self._ciclo)

    def titulo_ventana(self):
        negocio = self.ajustes.get("empresa_nombre") or ""
        return f"{negocio} · {config.APP_NOMBRE}" if negocio else config.APP_NOMBRE

    def recargar_ajustes(self):
        self.ajustes = self.db.ajustes()
        return self.ajustes

    def aplicar_marca(self):
        """Cambió el color, el tema o los datos del negocio: se vuelve a pintar todo."""
        self.recargar_ajustes()
        Marca.fijar(self.ajustes["color_primario"])
        self.page.theme = estilo.tema(Marca.primario)
        self.page.dark_theme = estilo.tema(Marca.primario, oscuro=True)
        self.page.theme_mode = ft.ThemeMode.DARK if self.ajustes.get("tema") == "dark" else ft.ThemeMode.LIGHT
        self.page.title = self.titulo_ventana()
        vender = self.secciones.get("vender")
        self.secciones = {"vender": vender} if vender and vender.hay_venta() else {}
        if self.vista == "admin":
            self.mostrar_admin(self.seccion)
        elif self.vista == "acceso":
            self.mostrar_acceso()
        self.page.update()

    # ── Vistas ──

    def mostrar_acceso(self):
        from .acceso import PantallaAcceso
        self.guia.cerrar(marcar=False)
        self.vista = "acceso"
        self.shell = None
        self.raiz.content = PantallaAcceso(self).control
        self.page.update()

    def mostrar_admin(self, seccion=None):
        if not self.usuario:
            self.mostrar_acceso()
            return
        from .shell import Shell
        self.guia.cerrar(marcar=False)
        self.vista = "admin"
        self.shell = Shell(self)
        self.raiz.content = self.shell.control
        self.ir(seccion or self.seccion or self.inicio())

    def inicio(self):
        """La primera sección del rol: el cajero empieza vendiendo; los demás en el panel."""
        if self.usuario and self.usuario["rol"] == "cajero":
            return "vender"
        return "panel"

    def puede(self, permiso):
        return bool(self.usuario) and permiso in config.PERMISOS.get(self.usuario["rol"], set())

    def ir(self, seccion):
        if not self.puede(seccion):
            seccion = "panel" if self.puede("panel") else self.inicio()
        self.seccion = seccion
        if seccion not in self.secciones:
            self.secciones[seccion] = self._crear_seccion(seccion)
        vista = self.secciones[seccion]
        self.shell.mostrar(seccion, vista.control)
        self.page.update()
        if hasattr(vista, "al_mostrar"):
            vista.al_mostrar()
        self.guia.al_entrar(seccion)

    def _crear_seccion(self, clave):
        # Importaciones explícitas (nada de importación dinámica): PyInstaller solo empaqueta lo que ve importado.
        if clave == "panel":
            from .panel import Panel
            return Panel(self)
        if clave == "vender":
            from .vender import Vender
            return Vender(self)
        if clave == "ventas":
            from .ventas import Ventas
            return Ventas(self)
        if clave == "caja":
            from .caja import Caja
            return Caja(self)
        if clave == "clientes":
            from .contactos import Clientes
            return Clientes(self)
        if clave == "proveedores":
            from .contactos import Proveedores
            return Proveedores(self)
        if clave == "productos":
            from .productos import Productos
            return Productos(self)
        if clave == "inventario":
            from .inventario import Inventario
            return Inventario(self)
        if clave == "compras":
            from .compras import Compras
            return Compras(self)
        if clave == "reportes":
            from .reportes import Reportes
            return Reportes(self)
        if clave == "ajustes":
            from .ajustes import Ajustes
            return Ajustes(self)
        raise ValueError(f"Sección desconocida: {clave}")

    def seccion_viva(self, clave):
        """La sección si está a la vista (para refrescarla tras un cambio hecho en otra)."""
        if self.vista == "admin" and self.seccion == clave:
            return self.secciones.get(clave)
        return None

    def invalidar(self, *claves):
        """Las secciones indicadas se vuelven a cargar la próxima vez que se muestren."""
        for clave in claves:
            vista = self.secciones.get(clave)
            if vista is not None and hasattr(vista, "pendiente"):
                vista.pendiente = True

    # ── Sesión ──

    def iniciar_sesion(self, usuario):
        self.usuario = usuario
        self._ultimo_uso = time.monotonic()
        self.evento("sesion.inicio", f"Rol: {config.ROLES[usuario['rol']][0]}")
        self.mostrar_admin(self.inicio())
        self.guia.al_iniciar_sesion()

    def cerrar_sesion(self, motivo=""):
        if self.usuario:
            self.evento("sesion.fin", motivo)
        self.guia.cerrar(marcar=False)
        self.usuario = None
        self.secciones = {}
        self.cerrar_dialogos()
        self.mostrar_acceso()

    def evento(self, accion_, detalle=""):
        try:
            self.db.evento(self.usuario["usuario"] if self.usuario else None, accion_, detalle)
        except Exception:
            log.exception("Bitácora")

    def _actividad(self):
        self._ultimo_uso = time.monotonic()

    # ── Caja y negocio ──

    def caja(self):
        return ventas.caja_abierta(self.db)

    def actualizar_estado(self):
        if self.shell:
            self.shell.actualizar_estado()

    @property
    def moneda(self):
        return self.ajustes.get("moneda") or "S/"

    def dinero(self, valor):
        return dinero(valor, self.moneda)

    def reabrir_datos(self, paquete):
        """Restaura un respaldo sin cerrar el programa: reemplaza la base y vuelve a empezar."""
        self.db.cerrar()
        try:
            respaldo.restaurar(paquete)
        finally:
            self.db = BaseDatos()
        self.db.evento(None, "respaldo.restaurado", f"Desde {paquete['manifiesto'].get('terminal')}")
        self.usuario = None
        self.secciones = {}
        self.cerrar_dialogos()
        self.aplicar_marca()
        self.mostrar_acceso()

    # ── Ciclo de fondo ──

    async def _ciclo(self):
        """Cada 20 s: cierre por inactividad, cambio de día y respaldos automáticos."""
        threading.Thread(target=self._respaldos_automaticos, daemon=True).start()
        while not self._cerrando:
            await asyncio.sleep(20)
            try:
                minutos = int(self.ajustes.get("bloqueo_inactividad_min") or 0)
                vender = self.secciones.get("vender")
                ocupado = vender is not None and vender.hay_venta()
                if self.usuario and minutos and not ocupado and time.monotonic() - self._ultimo_uso > minutos * 60:
                    self.cerrar_sesion("Cierre automático por inactividad")
                    self.aviso("La sesión se cerró por inactividad", tipo="info")
                if hoy() != self._dia:
                    self._dia = hoy()
                    threading.Thread(target=self._respaldos_automaticos, daemon=True).start()
            except Exception:
                log.exception("Ciclo de fondo")

    def _respaldos_automaticos(self):
        ajustes = self.db.ajustes()
        if ajustes.get("respaldo_local", True):
            try:
                if respaldo.copia_local(self.db):
                    self.db.guardar_ajustes(respaldo_ultimo=fh_texto(ahora()))
            except Exception:
                log.exception("Copia local")
        carpeta = ajustes.get("respaldo_carpeta")
        if carpeta and not str(ajustes.get("respaldo_externo_ultimo") or "").startswith(str(hoy())):
            try:
                respaldo.copia_externa(self.db, carpeta, ajustes.get("empresa_nombre"))
                self.db.guardar_ajustes(respaldo_externo_ultimo=fh_texto(ahora()))
                self.db.evento(None, "respaldo.automatico", carpeta)
            except Exception as e:
                log.warning("Respaldo externo: %s", e)

    # ── Ventana y teclado ──

    async def _evento_ventana(self, e):
        if e.type != ft.WindowEventType.CLOSE:
            return
        vender = self.secciones.get("vender")
        if vender is not None and vender.hay_venta():
            self.confirmar("¿Salir con una venta sin terminar?",
                           "Hay productos en la venta actual que todavía no se cobraron. Si sales, se perderán.",
                           "Salir", lambda: self.page.run_task(self.salir), icono=ft.Icons.LOGOUT)
            return
        await self.salir()

    async def _desconectado(self, _=None):
        self._cerrando = True

    async def salir(self):
        self._cerrando = True
        try:
            if self.usuario:
                self.evento("sesion.fin", "Programa cerrado")
            self.db.cerrar()
        except Exception:
            log.exception("Cerrar")
        await self.page.window.destroy()

    async def _tecla(self, e: ft.KeyboardEvent):
        self._actividad()
        if self.vista != "admin":
            return
        if self.guia.activa:                # la guía en pantalla se maneja con ← → y Esc
            await self.guia.tecla(e)
            return
        if e.key == "F11":
            self.page.window.full_screen = not self.page.window.full_screen
            self.page.update()
            return
        if e.ctrl and e.key == "L":
            self.cerrar_sesion("Bloqueo manual")
            return
        if e.key == "F1" and self.puede("vender") and not self._pila:
            self.ir("vender")
            return
        vista = self.secciones.get(self.seccion)
        if vista and hasattr(vista, "tecla"):
            resultado = vista.tecla(e)
            if asyncio.iscoroutine(resultado):
                await resultado

    # ── Diálogos y avisos ──

    def dialogo(self, titulo, contenido, acciones, ancho=460, icono=None, color_icono=None, modal=True,
                alto_maximo=None):
        color = color_icono if isinstance(color_icono, str) and color_icono.startswith("#") else Marca.primario
        cabecera = ft.Row([estilo.icono_caja(icono, color, 34),
                           ft.Text(titulo, size=17, weight=ft.FontWeight.W_700, expand=True)],
                          spacing=12) if icono else ft.Text(titulo, size=17, weight=ft.FontWeight.W_700)
        if isinstance(contenido, ft.Column) and contenido.horizontal_alignment in (None,
                                                                              ft.CrossAxisAlignment.START):
            contenido.horizontal_alignment = ft.CrossAxisAlignment.STRETCH  # los campos ocupan todo el ancho
        cuerpo = ft.Container(contenido, width=ancho, height=alto_maximo)
        dialogo = ft.AlertDialog(
            modal=modal, title=cabecera, content=cuerpo, actions=acciones,
            shape=ft.RoundedRectangleBorder(radius=14), bgcolor=ft.Colors.SURFACE,
            title_padding=ft.Padding.only(left=24, right=24, top=22, bottom=4),
            content_padding=ft.Padding.only(left=24, right=24, top=12, bottom=6),
            actions_padding=ft.Padding.only(left=24, right=24, top=10, bottom=20))
        self.page.show_dialog(dialogo)
        self._pila.append(dialogo)
        return dialogo

    def cerrar_dialogo(self):
        """Cierra el último diálogo de la app (no usa page.pop_dialog(), que podría cerrar un aviso)."""
        while self._pila:
            dialogo = self._pila.pop()
            if dialogo.open:
                dialogo.open = False
                actualizar(dialogo)
                return

    def cerrar_dialogos(self):
        while self._pila:
            self.cerrar_dialogo()

    def hay_dialogo(self):
        return any(d.open for d in self._pila)

    def _error_inesperado(self, error):
        if isinstance(error, ValueError):   # validaciones del motor: el mensaje ya es para el usuario
            self.aviso(str(error), tipo="aviso", duracion=6000)
            return
        self.aviso(f"Ocurrió un error inesperado ({type(error).__name__}). Se guardó el detalle en el registro de "
                   "eventos; puedes seguir trabajando.", tipo="error", duracion=7000)

    def confirmar(self, titulo, texto_, texto_boton, al_si, peligro=True, icono=ft.Icons.HELP_OUTLINE):
        async def si(_=None):
            self.cerrar_dialogo()
            al_si()
        self.dialogo(titulo, ft.Text(texto_, size=13.5), [
            boton("Cancelar", on_click=accion(self.cerrar_dialogo), tipo="fantasma"),
            boton(texto_boton, on_click=si, tipo="peligro" if peligro else "primario"),
        ], icono=icono, color_icono=estilo.ROJO if peligro else Marca.primario)

    def pedir_motivo(self, titulo, texto_, al_aceptar, boton_texto="Aceptar", minimo=5, peligro=True):
        """Diálogo que exige escribir un motivo (anulaciones y ajustes quedan justificados)."""
        campo_motivo = estilo.campo("Motivo", multiline=True, min_lines=2, max_lines=4, max_length=300,
                                    autofocus=True)

        async def aceptar(_=None):
            motivo = (campo_motivo.value or "").strip()
            if len(motivo) < minimo:
                campo_motivo.error = f"Escribe un motivo (al menos {minimo} caracteres)"
                actualizar(campo_motivo)
                return
            self.cerrar_dialogo()
            al_aceptar(motivo)

        self.dialogo(titulo, ft.Column([ft.Text(texto_, size=13), campo_motivo], tight=True, spacing=12), [
            boton("Cancelar", on_click=accion(self.cerrar_dialogo), tipo="fantasma"),
            boton(boton_texto, on_click=aceptar, tipo="peligro" if peligro else "primario")],
            icono=ft.Icons.EDIT_NOTE, color_icono=estilo.ROJO if peligro else None)

    def aviso(self, texto_, tipo="info", accion_texto=None, al_accion=None, duracion=4000):
        colores = {"ok": estilo.VERDE, "error": estilo.ROJO, "aviso": estilo.AMBAR, "info": Marca.acento_oscuro}
        iconos = {"ok": ft.Icons.CHECK_CIRCLE, "error": ft.Icons.ERROR, "aviso": ft.Icons.WARNING_AMBER_ROUNDED,
                  "info": ft.Icons.INFO}
        snack = ft.SnackBar(
            content=ft.Row([ft.Icon(iconos[tipo], color=colores[tipo], size=20),
                            ft.Text(texto_, size=13.5, color="#F8FAFC", expand=True)], spacing=10),
            duration=duracion, behavior=ft.SnackBarBehavior.FLOATING, width=560, bgcolor="#1E293B",
            shape=ft.RoundedRectangleBorder(radius=10), show_close_icon=accion_texto is None,
            close_icon_color="#CBD5E1")
        if accion_texto:
            snack.action = accion_texto

            async def ejecutar(_=None):
                al_accion()
            snack.on_action = ejecutar
        try:
            self.page.show_dialog(snack)
        except Exception:
            log.exception("Aviso")

    def despachar(self, funcion, *args):
        """Ejecuta `funcion` en el bucle de Flet (los hilos de trabajo llaman aquí)."""
        def envolver():
            try:
                funcion(*args)
            except Exception:
                log.exception("Tarea de interfaz")
        try:
            self.page.loop.call_soon_threadsafe(envolver)
        except (RuntimeError, AttributeError):
            pass  # la sesión ya terminó (ventana cerrada)

    def en_segundo_plano(self, trabajo, al_terminar=None, al_fallar=None):
        """Corre `trabajo()` en un hilo y entrega el resultado (o el error) en el bucle de la interfaz."""
        def correr():
            try:
                resultado = trabajo()
            except Exception as e:
                log.exception("Trabajo en segundo plano")
                if al_fallar:
                    self.despachar(al_fallar, e)
                else:
                    self.despachar(self.aviso, f"Error: {e}", "error")
                return
            if al_terminar:
                self.despachar(al_terminar, resultado)
        threading.Thread(target=correr, daemon=True).start()

    # ── Archivos ──

    async def elegir_archivo(self, titulo, extensiones):
        try:
            archivos = await self.selector.pick_files(dialog_title=titulo, file_type=ft.FilePickerFileType.CUSTOM,
                                                      allowed_extensions=list(extensiones), allow_multiple=False)
        except Exception as e:
            self.aviso(f"No se pudo abrir el selector: {e}", tipo="error")
            return None
        return archivos[0].path if archivos and archivos[0].path else None

    async def guardar_como(self, titulo, nombre, extensiones):
        os.makedirs(config.DOCUMENTOS_DIR, exist_ok=True)
        try:
            ruta = await self.selector.save_file(dialog_title=titulo, file_name=nombre,
                                                 initial_directory=config.DOCUMENTOS_DIR,
                                                 file_type=ft.FilePickerFileType.CUSTOM,
                                                 allowed_extensions=list(extensiones))
        except Exception as e:
            self.aviso(f"No se pudo abrir el selector: {e}", tipo="error")
            return None
        if ruta and not os.path.splitext(ruta)[1]:
            ruta += "." + extensiones[0]
        return ruta

    async def elegir_carpeta(self, titulo):
        try:
            return await self.selector.get_directory_path(dialog_title=titulo)
        except Exception as e:
            self.aviso(f"No se pudo abrir el selector: {e}", tipo="error")
            return None

    def abrir_pdf(self, datos, nombre, carpeta=None, abrir=True):
        """Guarda un PDF generado (comprobante, etiquetas, cierre…) y lo abre con el visor del sistema."""
        carpeta = carpeta or config.COMPROBANTES_DIR
        ruta = os.path.join(carpeta, nombre_archivo(nombre, "documento") + ".pdf")
        escribir_atomico(ruta, datos)
        if abrir and not self.page.web and not abrir_con_sistema(ruta):
            self.aviso(f"Se guardó en {ruta}", tipo="info", duracion=7000)
        return ruta

    def logo(self):
        return self.db.archivo("logo")

    def hoy(self):
        return hoy()

    def secundario(self, texto_):
        return secundario(texto_)
