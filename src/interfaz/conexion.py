"""Conectar esta PC a la PC principal (modo terminal) y el apartado «Red y terminales» de Ajustes."""

import flet as ft

from nucleo import config, red
from nucleo.utils import numero

from . import estilo
from .estilo import Marca, accion, actualizar, boton, campo, fila_ajuste, grupo, secundario, tarea, tarjeta


class PantallaConexion:
    """Pantalla completa: buscar la PC principal en la red (o escribir su IP) y la clave de conexión."""

    def __init__(self, app, error=None):
        self.app = app
        datos = red.leer_conexion()
        self.ip = campo("IP de la PC principal *", datos.get("servidor") or "", expand=True, max_length=60,
                        pista="192.168.1.10", icono=ft.Icons.COMPUTER, autofocus=True)
        self.clave = campo("Clave de conexión *", datos.get("clave") or "", expand=True, max_length=20,
                           pista="XXXX-XXXX", icono=ft.Icons.KEY_OUTLINED,
                           capitalization=ft.TextCapitalization.CHARACTERS)
        self.puerto = estilo.campo_numero("Puerto", datos.get("puerto") or red.PUERTO, 0, ancho=120)
        self.encontrados = ft.Row(wrap=True, spacing=8, run_spacing=8)
        self.estado = ft.Container(visible=bool(error), content=estilo.aviso_caja(error or "", estilo.ROJO,
                                                                                 ft.Icons.WIFI_OFF, 12.5))
        self.buscando = estilo.girando(16)
        self.buscando.visible = False
        self.boton = boton("Conectar", ft.Icons.LINK, tarea(self._conectar), "primario", alto=46, expand=True)
        self.clave.on_submit = tarea(self._conectar)
        tarjeta_ = ft.Container(ft.Column([
            ft.Row([estilo.icono_caja(ft.Icons.LAN_OUTLINED, Marca.primario, 48),
                    ft.Column([ft.Text("Conectar con la PC principal", size=22, weight=ft.FontWeight.W_800),
                               secundario("Esta PC trabajará con los datos, usuarios y ventas de la principal.", 13)],
                              spacing=2, expand=True)], spacing=14),
            self.estado,
            ft.Row([boton("Buscar en la red", ft.Icons.TRAVEL_EXPLORE, tarea(self._buscar)), self.buscando],
                   spacing=10),
            self.encontrados,
            ft.Row([self.ip, self.puerto], spacing=10),
            self.clave,
            secundario("La IP y la clave aparecen en la PC principal, en Ajustes › Red y terminales.", 12),
            ft.Row([self.boton]),
            ft.Row([ft.TextButton("Usar esta PC sola, con sus propios datos", icon=ft.Icons.COMPUTER_OUTLINED,
                                  on_click=accion(self._local))], alignment=ft.MainAxisAlignment.CENTER),
        ], spacing=14, tight=True), width=520, padding=36, bgcolor=ft.Colors.SURFACE, border_radius=22,
            shadow=ft.BoxShadow(blur_radius=50, spread_radius=-10, color=ft.Colors.with_opacity(0.4, "#000000")))
        self.control = ft.Container(tarjeta_, expand=True, alignment=ft.Alignment.CENTER,
                                    gradient=ft.LinearGradient(begin=ft.Alignment.TOP_LEFT,
                                                               end=ft.Alignment.BOTTOM_RIGHT,
                                                               colors=[Marca.lateral,
                                                                       estilo.mezclar(Marca.primario, "#0B1020", 0.6),
                                                                       Marca.lateral]))

    async def _buscar(self, _=None):
        self.buscando.visible = True
        self.encontrados.controls = []
        actualizar(self.buscando, self.encontrados)

        def listo(servidores):
            self.buscando.visible = False
            self.encontrados.controls = [estilo.chip(f"{s['nombre']} · {s['ip']}", False, accion(self._elegir, s))
                                         for s in servidores] or [secundario(
                "No se encontró ninguna PC principal. Revisa que tenga InventaPro abierto con «Compartir los datos» "
                "activado, o escribe su IP.", 12)]
            actualizar(self.buscando, self.encontrados)
        self.app.en_segundo_plano(red.buscar_servidores, listo)

    def _elegir(self, servidor):
        self.ip.value = servidor["ip"]
        self.puerto.value = str(servidor["puerto"])
        actualizar(self.ip, self.puerto)

    async def _conectar(self, _=None):
        ip, clave = (self.ip.value or "").strip(), (self.clave.value or "").strip().upper()
        if not ip or not clave:
            self._error("Escribe la IP de la PC principal y la clave de conexión")
            return
        puerto = int(numero(self.puerto.value, red.PUERTO) or red.PUERTO)
        self.boton.disabled = True
        actualizar(self.boton)

        def fallo(e):
            self.boton.disabled = False
            actualizar(self.boton)
            self._error(str(e))
        self.app.en_segundo_plano(lambda: red.probar(ip, clave, puerto),
                                  lambda _info: self.app.conectar(ip, clave, puerto), fallo)

    def _error(self, texto_):
        self.estado.content = estilo.aviso_caja(texto_, estilo.ROJO, ft.Icons.WIFI_OFF, 12.5)
        self.estado.visible = True
        actualizar(self.estado)

    def _local(self):
        self.app.usar_local()


def apartado_red(vista):
    """Ajustes › Red y terminales (en la PC principal o en una terminal)."""
    app = vista.app
    if app.db.remota:
        datos = red.leer_conexion()
        info = getattr(app.db._con, "info", {}) or {}

        def dejar():
            app.usar_local()
        return ft.Column([
            tarjeta(ft.Row([
                estilo.icono_caja(ft.Icons.LAN_OUTLINED, estilo.VERDE, 46),
                ft.Column([ft.Text("Esta PC es una terminal", size=16, weight=ft.FontWeight.W_700),
                           secundario(f"Conectada a {info.get('nombre', '')} ({datos.get('servidor')}:"
                                      f"{datos.get('puerto')}). Los productos, ventas, caja y usuarios se guardan en "
                                      "la PC principal.", 12.5)], spacing=3, expand=True),
                estilo.insignia("Conectada", estilo.VERDE, ft.Icons.CHECK_CIRCLE)], spacing=16)),
            estilo.aviso_caja("Esta PC conserva su propia impresora de tickets (formato del comprobante) y el almacén "
                              "desde el que vende. Los respaldos se hacen en la PC principal.", estilo.AZUL,
                              ft.Icons.INFO_OUTLINE, 12.5),
            ft.Row([boton("Cambiar de PC principal", ft.Icons.SWAP_HORIZ, accion(app.mostrar_conexion)),
                    boton("Dejar de usar la red", ft.Icons.LINK_OFF, accion(
                        app.confirmar, "¿Usar esta PC sola?", "Esta PC dejará de conectarse a la principal y "
                        "trabajará con sus propios datos (los de la principal no se tocan).", "Usar sola", dejar),
                        "fantasma")], spacing=8),
        ], spacing=14)

    datos = red.leer_conexion()
    servidor = red.servidor_activo()
    compartir = ft.Switch(value=servidor is not None)
    terminales = ft.Column(spacing=6)

    def pintar_terminales():
        actual = red.servidor_activo()
        filas = actual.terminales() if actual else []
        terminales.controls = [ft.Row([
            ft.Icon(ft.Icons.COMPUTER, size=18, color=estilo.VERDE if t["segundos"] < 120 else estilo.GRIS),
            ft.Text(t["terminal"], size=13, weight=ft.FontWeight.W_600, expand=True),
            secundario(t["usuario"] or "sin sesión", 12),
            secundario(f"hace {t['segundos']} s" if t["segundos"] < 120 else f"hace {t['segundos'] // 60} min", 12)],
            spacing=10) for t in filas] or [secundario("Ninguna terminal conectada en este momento.", 12)]
        actualizar(terminales)

    async def cambiar(e):
        if e.control.value:
            clave = datos.get("clave_servidor") or red.nueva_clave()
            try:
                red.encender_servidor(app.db.ruta, clave, int(datos.get("puerto_servidor") or red.PUERTO),
                                      app.ajustes.get("empresa_nombre") or config.TERMINAL)
            except OSError as ex:
                e.control.value = False
                actualizar(e.control)
                app.aviso(f"No se pudo abrir el puerto {red.PUERTO}: {ex}", tipo="error", duracion=8000)
                return
            red.guardar_conexion(compartir=True, clave_servidor=clave)
            app.evento("red.servidor", "Compartir los datos: activado")
        else:
            red.apagar_servidor()
            red.guardar_conexion(compartir=False)
            app.evento("red.servidor", "Compartir los datos: desactivado")
        app.actualizar_estado()
        vista.mostrar("red")

    def nueva_clave():
        def cambiar_clave():
            clave = red.nueva_clave()
            red.guardar_conexion(clave_servidor=clave)
            if red.servidor_activo():
                red.apagar_servidor()
                red.encender_servidor(app.db.ruta, clave, int(datos.get("puerto_servidor") or red.PUERTO),
                                      app.ajustes.get("empresa_nombre") or config.TERMINAL)
            app.evento("red.clave", "Nueva clave de conexión")
            vista.mostrar("red")
        app.confirmar("¿Cambiar la clave de conexión?", "Las terminales conectadas tendrán que escribir la clave nueva.",
                      "Cambiar", cambiar_clave, icono=ft.Icons.KEY_OUTLINED)

    compartir.on_change = estilo.seguro(cambiar)
    controles = [tarjeta(ft.Row([
        estilo.icono_caja(ft.Icons.LAN_OUTLINED, Marca.primario, 46),
        ft.Column([ft.Text("Compartir los datos con otras PCs", size=16, weight=ft.FontWeight.W_700),
                   secundario("Esta será la PC principal: las demás cajas (o la PC de la cocina) se conectan a ella "
                              "por la red del local y trabajan con los mismos productos, ventas, caja y usuarios.",
                              12.5)], spacing=3, expand=True),
        compartir], spacing=16, vertical_alignment=ft.CrossAxisAlignment.CENTER))]
    if servidor is not None:
        ips = red.ips_locales() or ["(sin red)"]
        dato = lambda etiqueta, valor, tam=20: ft.Column([  # noqa: E731
            estilo.etiqueta(etiqueta), ft.Text(valor, size=tam, weight=ft.FontWeight.W_800, selectable=True,
                                               font_family="Consolas")], spacing=4)
        controles += [
            tarjeta(ft.Column([
                ft.Text("Datos para conectar las terminales", size=15, weight=ft.FontWeight.W_700),
                ft.Row([dato("IP de esta PC", " · ".join(ips)), dato("Puerto", str(servidor.puerto)),
                        dato("Clave de conexión", datos.get("clave_servidor") or "")], spacing=40, wrap=True),
                secundario("En la otra PC instala InventaPro y, al abrirlo, elige «Conectar a la PC principal» (o "
                           "en Ajustes › Red y terminales). Puede buscar esta PC en la red o escribir la IP.", 12.5),
                ft.Row([boton("Nueva clave", ft.Icons.KEY_OUTLINED, accion(nueva_clave), "fantasma")]),
            ], spacing=12)),
            tarjeta(ft.Column([
                ft.Row([ft.Text("Terminales conectadas", size=15, weight=ft.FontWeight.W_700, expand=True),
                        estilo.boton_icono(ft.Icons.REFRESH, "Actualizar", accion(pintar_terminales), 18)]),
                terminales], spacing=10)),
            estilo.aviso_caja("La primera vez, Windows puede preguntar si permite que InventaPro use la red: elige "
                              "«Redes privadas» y pulsa «Permitir». Esta PC debe quedar encendida con InventaPro "
                              "abierto (puede estar minimizado) mientras trabajen las demás.", estilo.AMBAR,
                              ft.Icons.SHIELD_OUTLINED, 12),
        ]
        pintar_terminales()
    controles.append(grupo([fila_ajuste(ft.Icons.PEOPLE_OUTLINE, "Usuarios compartidos",
                                        "Los usuarios y sus roles se crean en «Usuarios y roles» y sirven en todas las "
                                        "PCs conectadas.", boton("Ver usuarios", ft.Icons.ARROW_FORWARD,
                                                                 accion(vista.mostrar, "usuarios"), "fantasma"))]))
    return ft.Column(controles, spacing=14)
