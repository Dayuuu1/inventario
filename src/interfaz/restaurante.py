"""Restaurante: plano de mesas por ambiente, pedidos (mesa, para llevar y delivery), comandas, pantalla de cocina,
pre-cuenta y cobro (todo o por platos) con el mismo cobro del punto de venta (boleta/factura, SUNAT incluida)."""

import asyncio

import flet as ft

from nucleo import config, documentos, restaurante, sunat, ventas
from nucleo.basedatos import NoPermitido
from nucleo.utils import cantidad, coincide, numero, plural

from . import estilo
from .estilo import Marca, accion, actualizar, boton, campo, con_evento, secundario, tarea
from .vender import DialogoCobro, elegir_cliente, mostrar_venta_registrada

COLOR_MESA = {"libre": estilo.VERDE, "abierto": estilo.AMBAR, "cuenta": estilo.AZUL}
COLOR_ITEM = {"nuevo": estilo.GRIS, "enviado": estilo.AZUL, "preparando": estilo.AMBAR, "listo": estilo.VERDE,
              "servido": estilo.GRIS, "anulado": estilo.ROJO}
ICONO_TIPO = {"mesa": ft.Icons.TABLE_RESTAURANT_OUTLINED, "llevar": ft.Icons.TAKEOUT_DINING_OUTLINED,
              "delivery": ft.Icons.DELIVERY_DINING_OUTLINED}
LATIDO = 10      # segundos entre refrescos del plano y de la cocina (lo que cambia en la otra pantalla)


def _tiempo(minutos):
    return f"{minutos} min" if minutos < 60 else f"{minutos // 60} h {minutos % 60:02d}"


def _color_tiempo(minutos):
    return estilo.VERDE if minutos < 12 else estilo.AMBAR if minutos < 25 else estilo.ROJO


class _Latido:
    """Refresca la vista mientras está a la vista (cambios hechos en cocina o en otra pantalla)."""

    def latir(self, clave):
        if not getattr(self, "_latiendo", False):
            self._latiendo = True
            self.app.page.run_task(self._latido, clave)

    async def _latido(self, clave):
        try:
            while self.app.vista == "admin" and self.app.seccion == clave and self.app.secciones.get(clave) is self:
                await asyncio.sleep(LATIDO)
                if not self.app.hay_dialogo() and not self.app.guia.activa and self.app.seccion == clave:
                    self.refrescar(silencioso=True)
        finally:
            self._latiendo = False


# ── Mesas ──

class Mesas(_Latido):
    def __init__(self, app):
        self.app = app
        self.db = app.db
        self.ambiente = None
        self.pedido_vista = None
        self.subtitulo = secundario("", 13)
        self.ambientes = ft.Row(spacing=6, wrap=True)
        self.grilla = ft.GridView(max_extent=200, child_aspect_ratio=0.98, spacing=12, run_spacing=12, expand=True)
        self.otros = ft.Row(spacing=10, scroll=ft.ScrollMode.AUTO)
        self.kpis = {
            "libres": estilo.kpi("Mesas libres", "—", ft.Icons.EVENT_SEAT_OUTLINED, estilo.VERDE),
            "ocupadas": estilo.kpi("Ocupadas", "—", ft.Icons.TABLE_RESTAURANT_OUTLINED, estilo.AMBAR),
            "listos": estilo.kpi("Listos para servir", "—", ft.Icons.ROOM_SERVICE_OUTLINED, estilo.CIAN),
            "consumo": estilo.kpi("Consumo en mesas", "—", ft.Icons.PAYMENTS_OUTLINED, Marca.primario),
        }
        acciones = [boton("Para llevar", ft.Icons.TAKEOUT_DINING_OUTLINED, accion(self._nuevo_otro, "llevar")),
                    boton("Delivery", ft.Icons.DELIVERY_DINING_OUTLINED, accion(self._nuevo_otro, "delivery"))]
        if app.puede("ajustes"):
            acciones.insert(0, boton("Configurar", ft.Icons.SETTINGS_OUTLINED, accion(self._configurar), "fantasma"))
        self.zonas = {}

        def z(clave, control):
            return estilo.zona(self.zonas, clave, control)
        leyenda = ft.Row([estilo.punto(estilo.VERDE), secundario("Libre", 12), estilo.punto(estilo.AMBAR),
                          secundario("Ocupada", 12), estilo.punto(estilo.AZUL), secundario("Pidió la cuenta", 12),
                          ft.Icon(ft.Icons.NOTIFICATIONS_ACTIVE, size=14, color=estilo.CIAN),
                          secundario("Plato listo", 12)], spacing=6)
        self.plano = ft.Column([
            estilo.encabezado("Mesas", self.subtitulo, [z("acciones", ft.Row(acciones, spacing=8))]),
            z("kpis", ft.Row(list(self.kpis.values()), spacing=14)),
            z("ambientes", ft.Row([self.ambientes, ft.Container(expand=True), leyenda],
                                  vertical_alignment=ft.CrossAxisAlignment.CENTER)),
            z("plano", ft.Container(self.grilla, expand=True)),
            z("otros", ft.Container(self.otros, height=0)),
        ], spacing=14, expand=True)
        self.relleno = ft.Padding.symmetric(horizontal=28, vertical=24)
        self.control = ft.Container(self.plano, padding=self.relleno, expand=True)

    def al_mostrar(self):
        if not restaurante.ambientes(self.db):     # primera vez: un salón con 10 mesas para empezar ya
            restaurante.preparar(self.db)
            self.app.aviso("Creamos un salón con 10 mesas para empezar; ajústalas en Ajustes › Restaurante.",
                           tipo="info", duracion=6000)
        self.refrescar()
        self.latir("mesas")

    def refrescar(self, silencioso=False):
        if self.pedido_vista is not None and self.control.content is self.pedido_vista.control:
            self.pedido_vista.refrescar(silencioso)
            return
        self._pintar()

    def _pintar(self):
        app = self.app
        ambientes = restaurante.ambientes(self.db)
        if self.ambiente and self.ambiente not in {a["id"] for a in ambientes}:
            self.ambiente = None
        self.ambientes.controls = [estilo.chip("Todas", self.ambiente is None, accion(self._ambiente, None))] + [
            estilo.chip(f"{a['nombre']} · {a['mesas']}", self.ambiente == a["id"], accion(self._ambiente, a["id"]))
            for a in ambientes] if len(ambientes) > 1 else []
        mesas = restaurante.mesas(self.db, self.ambiente)
        self.grilla.controls = [self._tarjeta_mesa(m) for m in mesas]
        if not mesas:
            self.grilla.controls = [ft.Container(estilo.estado_vacio(
                ft.Icons.TABLE_RESTAURANT_OUTLINED, "Aún no hay mesas",
                "Crea tus ambientes y mesas en Ajustes › Restaurante.",
                [boton("Crear mesas", ft.Icons.ADD, accion(self._configurar), "primario")]
                if app.puede("ajustes") else None))]
        otros = restaurante.pedidos_abiertos(self.db)
        self.otros.controls = [self._tarjeta_otro(p) for p in otros]
        self.zonas["otros"].height = 96 if otros else 0
        r = restaurante.resumen(self.db)
        estilo.fijar_kpi(self.kpis["libres"], r["libres"], f"de {r['mesas']} mesas")
        estilo.fijar_kpi(self.kpis["ocupadas"], r["ocupadas"],
                         f"{r['personas']} personas · {r['cuenta']} pidieron la cuenta" if r["ocupadas"] else "—")
        estilo.fijar_kpi(self.kpis["listos"], r["listos"], "Platos esperando al mozo" if r["listos"] else "Al día")
        estilo.fijar_kpi(self.kpis["consumo"], app.dinero(r["en_mesas"]),
                         plural(r["para_llevar"], "pedido para llevar o delivery", "pedidos para llevar o delivery"))
        self.subtitulo.value = (f"{r['ocupadas']} de {r['mesas']} mesas ocupadas" +
                                (f" · {r['para_llevar']} para llevar o delivery" if r["para_llevar"] else ""))
        actualizar(self.control)

    def _ambiente(self, ambiente_id):
        self.ambiente = ambiente_id
        self._pintar()

    def _tarjeta_mesa(self, m):
        app = self.app
        estado = m["pedido_estado"] or "libre"
        color = COLOR_MESA.get(estado, estilo.GRIS)
        if m["pedido_id"]:
            detalle = [ft.Text(app.dinero(m["total"]), size=17, weight=ft.FontWeight.W_800),
                       ft.Row([ft.Icon(ft.Icons.TIMER_OUTLINED, size=13, color=_color_tiempo(m["minutos"])),
                               secundario(_tiempo(m["minutos"]), 11.5),
                               ft.Icon(ft.Icons.PEOPLE_ALT_OUTLINED, size=13, color=ft.Colors.ON_SURFACE_VARIANT),
                               secundario(str(m["personas"] or "—"), 11.5)], spacing=4)]
            if m["mozo"]:
                detalle.append(secundario(m["mozo"], 11, max_lines=1))
        else:
            detalle = [secundario(f"Libre · {m['capacidad']} sillas", 12)]
        avisos = []
        if m["listos"]:
            avisos.append(ft.Container(ft.Row([ft.Icon(ft.Icons.NOTIFICATIONS_ACTIVE, size=13, color="#FFFFFF"),
                                               ft.Text(str(m["listos"]), size=11, color="#FFFFFF",
                                                       weight=ft.FontWeight.W_700)], spacing=2, tight=True),
                                       bgcolor=estilo.CIAN, border_radius=10,
                                       padding=ft.Padding.symmetric(horizontal=6, vertical=2),
                                       tooltip="Platos listos para servir"))
        if m["por_enviar"]:
            avisos.append(ft.Container(ft.Text(f"{m['por_enviar']} sin enviar", size=10.5, color="#FFFFFF"),
                                       bgcolor=estilo.GRIS, border_radius=10,
                                       padding=ft.Padding.symmetric(horizontal=6, vertical=2)))
        etiqueta_estado = {"libre": "Libre", "abierto": "Ocupada", "cuenta": "Pidió la cuenta"}.get(estado, estado)
        return ft.Container(ft.Column([
            ft.Row([ft.Text(m["nombre"], size=16, weight=ft.FontWeight.W_800, expand=True),
                    ft.Icon(ft.Icons.TABLE_RESTAURANT if m["pedido_id"] else ft.Icons.TABLE_RESTAURANT_OUTLINED,
                            color=color, size=22)]),
            estilo.insignia(etiqueta_estado, color, tam=10.5),
            ft.Container(expand=True),
            *detalle,
            ft.Row(avisos, spacing=4) if avisos else ft.Container(),
        ], spacing=6), padding=14, border_radius=16, ink=True, on_click=accion(self._abrir_mesa, m),
            bgcolor=estilo.suave(color, 0.10 if m["pedido_id"] else 0.05),
            border=ft.Border.all(2 if m["pedido_id"] else 1, color if m["pedido_id"] else ft.Colors.OUTLINE_VARIANT),
            tooltip=f"{m['ambiente']} · {m['nombre']}")

    def _tarjeta_otro(self, p):
        app = self.app
        return ft.Container(ft.Row([
            estilo.icono_caja(ICONO_TIPO[p["tipo"]], estilo.VIOLETA, 38),
            ft.Column([ft.Text(p["titulo"], size=13, weight=ft.FontWeight.W_700, max_lines=1),
                       secundario(f"{app.dinero(p['total'])} · {_tiempo(p['minutos'])}"
                                  + (f" · {p['listos']} listos" if p["listos"] else ""), 11.5)],
                      spacing=1, tight=True)], spacing=10),
            width=260, padding=12, border_radius=14, ink=True, on_click=accion(self.abrir_pedido, p["id"]),
            bgcolor=ft.Colors.SURFACE, border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT))

    def _configurar(self):
        self.app.ir("ajustes")
        vista = self.app.secciones.get("ajustes")
        if vista:
            vista.mostrar("restaurante")

    # Abrir

    def _abrir_mesa(self, m):
        if m["pedido_id"]:
            self.abrir_pedido(m["pedido_id"])
            return
        app = self.app
        personas = {"valor": min(2, m["capacidad"])}
        fila_personas = ft.Row(spacing=6, wrap=True)
        mozos = restaurante.mozos(app.ajustes)
        mozo = estilo.desplegable("Mozo", [(n, n) for n in mozos], mozos[0] if mozos else None, expand=True) \
            if mozos else campo("Mozo (opcional)", app.usuario["nombre"].split()[0], expand=True, max_length=40)

        def pintar():
            fila_personas.controls = [estilo.chip(str(n), personas["valor"] == n, accion(elegir, n))
                                      for n in range(1, max(8, m["capacidad"]) + 1)]
            actualizar(fila_personas)

        def elegir(n):
            personas["valor"] = n
            pintar()

        async def abrir(_=None):
            try:
                pedido_id = restaurante.abrir_pedido(self.db, "mesa", m["id"], personas["valor"], mozo.value or "",
                                                     usuario=app.usuario["usuario"])
            except ValueError as e:
                app.aviso(str(e), tipo="aviso")
                return
            app.evento("restaurante.abrir", f"{m['nombre']} · {personas['valor']} personas")
            app.cerrar_dialogo()
            self.abrir_pedido(pedido_id)

        pintar()
        abrir_boton = boton("Abrir mesa", ft.Icons.CHECK, tarea(abrir), "primario")
        abrir_boton.autofocus = True
        app.dialogo(f"Abrir {m['nombre']}", ft.Column([
            secundario(f"{m['ambiente']} · {m['capacidad']} sillas", 12.5), estilo.etiqueta("Personas"),
            fila_personas, mozo], tight=True, spacing=12), [
            boton("Cancelar", on_click=accion(app.cerrar_dialogo), tipo="fantasma"), abrir_boton],
            ancho=420, icono=ft.Icons.TABLE_RESTAURANT_OUTLINED)

    def _nuevo_otro(self, tipo):
        app = self.app
        nombre = campo("Nombre del cliente *", expand=True, max_length=60, autofocus=True,
                       capitalization=ft.TextCapitalization.WORDS)
        telefono = campo("Teléfono", expand=True, max_length=20)
        direccion = campo("Dirección de entrega *", max_length=150, visible=tipo == "delivery")
        notas = campo("Notas (referencia, hora de recojo…)", max_length=150)

        async def crear(_=None):
            try:
                pedido_id = restaurante.abrir_pedido(self.db, tipo, nombre=nombre.value, telefono=telefono.value,
                                                     direccion=direccion.value, notas=notas.value,
                                                     usuario=app.usuario["usuario"], mozo=app.usuario["nombre"])
            except ValueError as e:
                app.aviso(str(e), tipo="aviso")
                return
            app.cerrar_dialogo()
            self.abrir_pedido(pedido_id)

        nombre.on_submit = tarea(crear)
        app.dialogo("Pedido para llevar" if tipo == "llevar" else "Pedido por delivery", ft.Column(
            [ft.Row([nombre, telefono], spacing=10), direccion, notas], tight=True, spacing=12), [
            boton("Cancelar", on_click=accion(app.cerrar_dialogo), tipo="fantasma"),
            boton("Crear pedido", ft.Icons.CHECK, tarea(crear), "primario")], ancho=520, icono=ICONO_TIPO[tipo])

    def abrir_pedido(self, pedido_id):
        self.pedido_vista = PedidoVista(self, pedido_id)
        self.control.content = self.pedido_vista.control
        self.control.padding = 0          # el pedido ocupa todo, como el punto de venta
        actualizar(self.control)
        self.pedido_vista.refrescar()

    def volver(self):
        self.pedido_vista = None
        self.control.content = self.plano
        self.control.padding = self.relleno
        self._pintar()


# ── Pedido de una mesa ──

class PedidoVista:
    def __init__(self, mesas, pedido_id):
        self.mesas = mesas
        self.app = mesas.app
        self.db = mesas.db
        self.pedido_id = pedido_id
        self.categoria = None
        self.p = restaurante.pedido(self.db, pedido_id)
        self.productos = [p for p in self.db.productos(activos=True) if p["precio"] > 0]
        self.buscar = campo(None, pista="Buscar en la carta", icono=ft.Icons.SEARCH, expand=True,
                            on_change=con_evento(lambda e: self._pintar_carta()))
        self.categorias = ft.Row(spacing=6, scroll=ft.ScrollMode.AUTO)
        self.carta = ft.GridView(max_extent=180, child_aspect_ratio=1.35, spacing=10, run_spacing=10, expand=True)
        self.titulo = ft.Text("", size=22, weight=ft.FontWeight.W_800)
        self.detalle = secundario("", 12.5)
        self.lista = ft.ListView(spacing=0, expand=True)
        self.total = ft.Text("", size=28, weight=ft.FontWeight.W_800)
        self.pagado = secundario("", 12)
        self.enviar = ft.Container(height=52, border_radius=12, bgcolor=Marca.boton, ink=True,
                                   on_click=accion(self.enviar_a_cocina))
        puede_cobrar = self.app.puede("vender")
        self.zonas = {}

        def z(clave, control):
            return estilo.zona(self.zonas, clave, control)
        mas = ft.PopupMenuButton(icon=ft.Icons.MORE_HORIZ, tooltip="Más opciones", items=[
            ft.PopupMenuItem(content="Editar personas, mozo y notas", icon=ft.Icons.EDIT_NOTE,
                             on_click=accion(self._editar)),
            ft.PopupMenuItem(content="Servir todo lo que está listo", icon=ft.Icons.DONE_ALL,
                             on_click=accion(self._servir_listos)),
            ft.PopupMenuItem(content="Mover a otra mesa", icon=ft.Icons.SWAP_HORIZ, on_click=accion(self._mover)),
            ft.PopupMenuItem(content="Unir con otra mesa", icon=ft.Icons.MERGE_TYPE, on_click=accion(self._unir)),
            ft.PopupMenuItem(),
            ft.PopupMenuItem(content="Anular el pedido", icon=ft.Icons.BLOCK, on_click=accion(self._anular_pedido)),
        ])
        izquierda = ft.Container(ft.Column([
            ft.Row([estilo.boton_icono(ft.Icons.ARROW_BACK, "Volver a las mesas", accion(self.mesas.volver), 22),
                    ft.Column([self.titulo, self.detalle], spacing=0, expand=True), mas], spacing=8),
            z("carta", ft.Column([ft.Row([self.buscar]), self.categorias, ft.Container(self.carta, expand=True)],
                                 spacing=10, expand=True)),
        ], spacing=14, expand=True), padding=ft.Padding.only(left=24, right=16, top=20, bottom=12), expand=True)
        derecha = ft.Container(ft.Column([
            ft.Text("Pedido", size=17, weight=ft.FontWeight.W_700),
            z("lista", ft.Container(self.lista, expand=True, border_radius=10, bgcolor=ft.Colors.SURFACE_CONTAINER_LOW,
                                    padding=ft.Padding.symmetric(horizontal=4, vertical=2))),
            ft.Row([ft.Column([ft.Text("TOTAL", size=15, weight=ft.FontWeight.W_700), self.pagado], spacing=0,
                              expand=True), self.total]),
            z("enviar", self.enviar),
            z("cuenta", ft.Row([
                boton("Pre-cuenta", ft.Icons.RECEIPT_OUTLINED, accion(self.precuenta), expand=True, alto=44),
                boton("Por platos", ft.Icons.CALL_SPLIT, accion(self.dividir), expand=True, alto=44,
                      tooltip="Cobrar solo algunos platos (cuenta dividida)", disabled=not puede_cobrar),
                boton("Cobrar", ft.Icons.PAYMENTS_OUTLINED, accion(self.cobrar), "primario", expand=True, alto=44,
                      disabled=not puede_cobrar),
            ], spacing=8)),
        ], spacing=10, expand=True), width=440, bgcolor=ft.Colors.SURFACE,
            padding=ft.Padding.only(left=18, right=18, top=20, bottom=14),
            border=ft.Border(left=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT)))
        self.control = ft.Row([izquierda, derecha], spacing=0, expand=True,
                              vertical_alignment=ft.CrossAxisAlignment.STRETCH)
        self._pintar_categorias()
        self._pintar_carta()

    # Carta

    def _pintar_categorias(self):
        usadas = {}
        for p in self.productos:
            if p["categoria_id"]:
                usadas[p["categoria_id"]] = (p["categoria"], p["color"])
        self.categorias.controls = [estilo.chip("Todo", self.categoria is None, accion(self._categoria, None))] + [
            estilo.chip(n, self.categoria == k, accion(self._categoria, k), c or None) for k, (n, c) in usadas.items()]
        actualizar(self.categorias)

    def _categoria(self, categoria_id):
        self.categoria = categoria_id
        self._pintar_categorias()
        self._pintar_carta()

    def _pintar_carta(self):
        texto_ = self.buscar.value or ""
        tarjetas = []
        for p in self.productos:
            if self.categoria and p["categoria_id"] != self.categoria:
                continue
            if texto_ and not coincide(texto_, p["nombre"], p["codigo"], p["categoria"]):
                continue
            agotado = p["tipo"] == "producto" and p["stock"] <= 0 and not p.get("insumos")
            color = p["color"] or Marca.primario
            tarjetas.append(ft.Container(ft.Column([
                ft.Text(p["nombre"], size=13.5, weight=ft.FontWeight.W_600, max_lines=2,
                        overflow=ft.TextOverflow.ELLIPSIS),
                ft.Container(expand=True),
                ft.Row([ft.Text(self.app.dinero(p["precio"]), size=14, weight=ft.FontWeight.W_800, color=color,
                                expand=True),
                        ft.Icon({"cocina": ft.Icons.SOUP_KITCHEN_OUTLINED, "bar": ft.Icons.LOCAL_BAR_OUTLINED}.get(
                            p.get("area") or "", ft.Icons.ROOM_SERVICE_OUTLINED), size=15,
                            color=ft.Colors.ON_SURFACE_VARIANT)]),
            ], spacing=4), padding=12, border_radius=12, bgcolor=ft.Colors.SURFACE, ink=True,
                opacity=0.5 if agotado else 1, on_click=accion(self.agregar, p),
                border=ft.Border(top=ft.BorderSide(3, color), left=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT),
                                 right=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT),
                                 bottom=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT)),
                tooltip="Agotado" if agotado else None))
            if len(tarjetas) >= 80:
                break
        self.carta.controls = tarjetas or [secundario("Nada coincide con la búsqueda.", 12.5)]
        actualizar(self.carta)

    # Pedido

    def refrescar(self, silencioso=False):
        p = restaurante.pedido(self.db, self.pedido_id)
        if p is None or p["estado"] not in restaurante.ABIERTOS:
            if not silencioso:
                self.app.aviso("El pedido ya está cerrado", tipo="info")
            self.mesas.volver()
            return
        self.p = p
        app = self.app
        self.titulo.value = p["titulo"]
        partes = [f"Pedido #{p['numero']}", _tiempo(p["minutos"])]
        if p["personas"]:
            partes.append(plural(p["personas"], "persona"))
        if p["mozo"]:
            partes.append(f"Mozo: {p['mozo']}")
        if p["tipo"] == "delivery" and p["direccion"]:
            partes.append(p["direccion"])
        if p["estado"] == "cuenta":
            partes.append("Pidió la cuenta")
        self.detalle.value = " · ".join(partes)
        filas = []
        for item in p["items"]:
            filas.append(self._fila(item))
        if not filas:
            filas = [ft.Container(ft.Column([
                ft.Icon(ft.Icons.RESTAURANT_MENU, size=40, color=ft.Colors.OUTLINE),
                ft.Text("Aún no hay pedidos", size=14, weight=ft.FontWeight.W_600),
                secundario("Toca un plato de la carta para agregarlo.", 12, text_align=ft.TextAlign.CENTER)],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=6), padding=ft.Padding.only(top=70),
                alignment=ft.Alignment.CENTER)]
        self.lista.controls = filas
        self.total.value = app.dinero(p["total"])
        self.pagado.value = (f"Cobrado {app.dinero(p['pagado'])} · falta {app.dinero(p['por_cobrar'])}"
                             if p["pagado"] else "")
        n = p["por_enviar"]
        self.enviar.content = ft.Row([ft.Icon(ft.Icons.SEND, color="#FFFFFF", size=20),
                                      ft.Text(f"Enviar a cocina ({n})" if n else "Nada nuevo por enviar", size=16,
                                              weight=ft.FontWeight.W_700, color="#FFFFFF")],
                                     alignment=ft.MainAxisAlignment.CENTER, spacing=10)
        self.enviar.opacity = 1 if n else 0.45
        actualizar(self.titulo, self.detalle, self.lista, self.total, self.pagado, self.enviar)

    def _fila(self, item):
        app = self.app
        anulado = item["estado"] == "anulado"
        cobrado = bool(item["venta_id"])
        estado = "Cobrado" if cobrado else restaurante.ESTADOS_ITEM[item["estado"]]
        color = estilo.VIOLETA if cobrado else COLOR_ITEM[item["estado"]]
        textos = [ft.Text(item["descripcion"], size=13, weight=ft.FontWeight.W_600, max_lines=2,
                          style=ft.TextStyle(decoration=ft.TextDecoration.LINE_THROUGH) if anulado else None)]
        if item["notas"]:
            textos.append(ft.Text(f"» {item['notas']}", size=11.5, color=estilo.AMBAR, italic=True))
        if anulado and item["motivo"]:
            textos.append(secundario(f"Anulado: {item['motivo']}", 11))
        return ft.Container(ft.Row([
            ft.Container(ft.Text(cantidad(item["cantidad"]), size=15, weight=ft.FontWeight.W_800), width=34,
                         alignment=ft.Alignment.CENTER),
            ft.Column(textos, spacing=1, expand=True, tight=True),
            estilo.insignia(estado, color, tam=10),
            ft.Container(ft.Text(f"{item['cantidad'] * item['precio']:,.2f}", size=13.5, weight=ft.FontWeight.W_700),
                         width=70, alignment=ft.Alignment.CENTER_RIGHT),
        ], spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            padding=ft.Padding.only(left=6, right=8, top=8, bottom=8), on_click=accion(self._editar_item, item),
            border=ft.Border(bottom=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT)), ink=True,
            opacity=0.55 if anulado or cobrado else 1, tooltip=app.dinero(item["precio"]) + " c/u")

    def agregar(self, producto, cantidad_=1.0, notas=""):
        app = self.app
        if producto["tipo"] == "producto" and not producto.get("insumos")                 and not app.ajustes.get("permitir_stock_negativo"):
            pedidos_ = sum(i["cantidad"] for i in self.p["items"] if i["producto_id"] == producto["id"]
                           and i["estado"] != "anulado" and not i["venta_id"])
            if pedidos_ + cantidad_ > producto["stock"] + 1e-9:
                app.aviso(f"No hay stock suficiente de {producto['nombre']} (quedan {cantidad(producto['stock'])})",
                          tipo="aviso")
                return
        try:
            restaurante.agregar(self.db, self.pedido_id, producto, cantidad_, notas, self.app.usuario["usuario"])
        except ValueError as e:
            self.app.aviso(str(e), tipo="aviso")
            return
        self.refrescar()

    def _editar_item(self, item):
        app = self.app
        if item["venta_id"] or item["estado"] == "anulado":
            return
        if item["estado"] != "nuevo":
            self._item_enviado(item)
            return
        cant = {"valor": item["cantidad"]}
        texto_cantidad = ft.Text(cantidad(item["cantidad"]), size=26, weight=ft.FontWeight.W_800, width=70,
                                 text_align=ft.TextAlign.CENTER)
        notas = campo("Notas para cocina", item["notas"], max_length=120, autofocus=True)
        rapidas = ft.Row(wrap=True, spacing=6, run_spacing=6)

        def sumar(delta):
            cant["valor"] = max(0, cant["valor"] + delta)
            texto_cantidad.value = cantidad(cant["valor"])
            actualizar(texto_cantidad)

        def nota(texto_):
            actual = [n.strip() for n in (notas.value or "").split(",") if n.strip()]
            if texto_ in actual:
                actual.remove(texto_)
            else:
                actual.append(texto_)
            notas.value = ", ".join(actual)
            actualizar(notas)

        rapidas.controls = [estilo.chip(n, False, accion(nota, n)) for n in config.NOTAS_RAPIDAS]

        async def guardar(_=None):
            try:
                restaurante.cambiar(self.db, item["id"], cantidad=cant["valor"], notas=notas.value or "")
            except ValueError as e:
                app.aviso(str(e), tipo="aviso")
                return
            app.cerrar_dialogo()
            self.refrescar()

        async def quitar(_=None):
            restaurante.cambiar(self.db, item["id"], cantidad=0)
            app.cerrar_dialogo()
            self.refrescar()

        notas.on_submit = tarea(guardar)
        app.dialogo(item["descripcion"], ft.Column([
            ft.Row([estilo.boton_icono(ft.Icons.REMOVE, "Uno menos", accion(sumar, -1), 26), texto_cantidad,
                    estilo.boton_icono(ft.Icons.ADD, "Uno más", accion(sumar, 1), 26)],
                   alignment=ft.MainAxisAlignment.CENTER),
            notas, rapidas], tight=True, spacing=12), [
            boton("Quitar", ft.Icons.DELETE_OUTLINE, tarea(quitar), "fantasma"),
            boton("Guardar", ft.Icons.CHECK, tarea(guardar), "primario")], ancho=480, icono=ft.Icons.EDIT_NOTE)

    def _item_enviado(self, item):
        app = self.app
        acciones = [boton("Cerrar", on_click=accion(app.cerrar_dialogo), tipo="fantasma")]
        if item["estado"] == "listo":
            acciones.insert(0, boton("Servido", ft.Icons.DONE_ALL, accion(self._servir, item), "primario"))
        acciones.insert(0, boton("Anular", ft.Icons.BLOCK, accion(self._anular_item, item), "peligro"))
        app.dialogo(item["descripcion"], ft.Column([
            ft.Row([estilo.insignia(restaurante.ESTADOS_ITEM[item["estado"]], COLOR_ITEM[item["estado"]]),
                    secundario(f"Comanda {item['comanda']}" if item["comanda"] else "Sin comanda", 12)], spacing=10),
            secundario(f"{cantidad(item['cantidad'])} × {app.dinero(item['precio'])}"
                       + (f" · {item['notas']}" if item["notas"] else ""), 13),
            secundario("Ya se envió a cocina: para quitarlo hay que anularlo (cocina recibe el aviso).", 12),
        ], tight=True, spacing=10), acciones, ancho=460, icono=ft.Icons.ROOM_SERVICE_OUTLINED)

    def _servir(self, item):
        restaurante.avanzar(self.db, item["id"], "servido")
        self.app.cerrar_dialogo()
        self.refrescar()

    def _anular_item(self, item):
        app = self.app
        app.cerrar_dialogo()

        def anular(motivo):
            try:
                restaurante.anular_item(self.db, item["id"], motivo, app.usuario["usuario"])
            except ValueError as e:
                app.aviso(str(e), tipo="aviso")
                return
            app.evento("restaurante.anular_item", f"{item['descripcion']} · {motivo}")
            if app.ajustes.get("restaurante_imprimir_comandas") and item["area"]:
                datos = documentos.comanda(self.p, item["area"], item["comanda"], [], app.ajustes,
                                           anulados=[item])
                app.abrir_pdf(datos, f"Comanda-{item['comanda']}-anulacion")
            self.refrescar()
        app.pedir_motivo(f"Anular {item['descripcion']}", "Cocina recibirá el aviso de la anulación.", anular,
                         "Anular", minimo=3)

    def _servir_listos(self):
        restaurante.servir_listos(self.db, self.pedido_id)
        self.refrescar()

    def enviar_a_cocina(self):
        app = self.app
        try:
            comandas = restaurante.enviar_a_cocina(self.db, self.pedido_id)
        except NoPermitido as e:
            app.aviso(str(e), tipo="aviso")
            return
        if not comandas and not self.p["por_enviar"]:
            app.aviso("No hay nada nuevo por enviar", tipo="info")
            return
        if app.ajustes.get("restaurante_imprimir_comandas"):
            for area, datos in comandas.items():
                pdf = documentos.comanda(self.p, area, datos["comanda"], datos["items"], app.ajustes)
                app.abrir_pdf(pdf, f"Comanda-{datos['comanda']}-{area}")
        app.evento("restaurante.enviar", f"{self.p['titulo']} · " + ", ".join(
            f"{config.AREAS_PREPARACION.get(a, a)} #{d['comanda']}" for a, d in comandas.items()))
        app.aviso("Pedido enviado a " + (" y ".join(config.AREAS_PREPARACION[a].lower() for a in comandas) or
                                         "la mesa (se sirve directo)"), tipo="ok", duracion=2500)
        app.invalidar("cocina")
        self.refrescar()

    def precuenta(self):
        app = self.app
        restaurante.pedir_cuenta(self.db, self.pedido_id)
        p = restaurante.pedido(self.db, self.pedido_id)
        ancho = int(app.ajustes.get("ticket_ancho") or 80)
        datos = documentos.precuenta(p, app.ajustes, app.logo(), ancho if ancho in (58, 80) else 80,
                                     float(app.ajustes.get("restaurante_propina_pct") or 0))
        app.abrir_pdf(datos, f"Precuenta-{p['numero']}")
        app.evento("restaurante.precuenta", f"{p['titulo']} · {p['por_cobrar']:.2f}")
        self.refrescar()

    # Cobro

    def cobrar(self, seleccion=None):
        app = self.app
        if self.p["por_enviar"]:
            app.aviso("Hay platos sin enviar a cocina: envíalos o quítalos antes de cobrar", tipo="aviso")
            return
        lineas = restaurante.por_cobrar(self.db, self.pedido_id, seleccion)
        if not lineas:
            app.aviso("No hay nada por cobrar", tipo="info")
            return
        caja = app.caja()
        if app.ajustes.get("exigir_caja_abierta") and not caja:
            from .caja import dialogo_abrir_caja
            app.aviso("Abre la caja antes de cobrar", tipo="aviso")
            dialogo_abrir_caja(app, app.actualizar_estado)
            return
        CuentaMesa(self, lineas, caja).elegir_comprobante()

    def dividir(self):
        app = self.app
        pendientes = [i for i in self.p["items"] if i["estado"] != "anulado" and not i["venta_id"]]
        if not pendientes:
            app.aviso("No hay nada por cobrar", tipo="info")
            return
        cantidades = {i["id"]: 0.0 for i in pendientes}
        total = ft.Text("", size=18, weight=ft.FontWeight.W_800)
        filas = ft.Column(spacing=4, scroll=ft.ScrollMode.AUTO, height=min(360, 52 * len(pendientes) + 10))

        def pintar():
            filas.controls = []
            for i in pendientes:
                elegido = cantidades[i["id"]]
                filas.controls.append(ft.Container(ft.Row([
                    ft.Checkbox(value=elegido > 0, on_change=con_evento(lambda e, i=i: marcar(i, e.control.value))),
                    ft.Text(i["descripcion"], size=13, expand=True),
                    estilo.boton_icono(ft.Icons.REMOVE, "Uno menos", accion(sumar, i, -1), 16),
                    ft.Text(f"{cantidad(elegido)}/{cantidad(i['cantidad'])}", size=13, width=50,
                            text_align=ft.TextAlign.CENTER),
                    estilo.boton_icono(ft.Icons.ADD, "Uno más", accion(sumar, i, 1), 16),
                    ft.Text(app.dinero(elegido * i["precio"]), size=13, weight=ft.FontWeight.W_700, width=86,
                            text_align=ft.TextAlign.RIGHT)], spacing=6), padding=ft.Padding.symmetric(vertical=2)))
            total.value = "Seleccionado: " + app.dinero(sum(cantidades[i["id"]] * i["precio"] for i in pendientes))
            actualizar(filas, total)

        def marcar(i, valor):
            cantidades[i["id"]] = i["cantidad"] if valor else 0.0
            pintar()

        def sumar(i, delta):
            cantidades[i["id"]] = min(i["cantidad"], max(0.0, cantidades[i["id"]] + delta))
            pintar()

        async def cobrar_seleccion(_=None):
            seleccion = {k: v for k, v in cantidades.items() if v > 0}
            if not seleccion:
                app.aviso("Elige qué platos se cobran", tipo="aviso")
                return
            app.cerrar_dialogo()
            self.cobrar(seleccion)

        pintar()
        app.dialogo("Cobrar por platos", ft.Column([
            secundario("Elige lo que paga esta persona. El resto queda en la mesa para cobrarlo después.", 12.5),
            filas, total], tight=True, spacing=10), [
            boton("Cancelar", on_click=accion(app.cerrar_dialogo), tipo="fantasma"),
            boton("Cobrar selección", ft.Icons.PAYMENTS_OUTLINED, tarea(cobrar_seleccion), "primario")],
            ancho=600, icono=ft.Icons.CALL_SPLIT)

    # Más opciones

    def _editar(self):
        app, p = self.app, self.p
        personas = estilo.campo_numero("Personas", p["personas"] or "", 0, ancho=120)
        mozos = restaurante.mozos(app.ajustes)
        mozo = estilo.desplegable("Mozo", [(n, n) for n in sorted(set(mozos + ([p["mozo"]] if p["mozo"] else [])))],
                                  p["mozo"] or None, expand=True) if mozos else \
            campo("Mozo", p["mozo"], expand=True, max_length=40)
        notas = campo("Notas del pedido", p["notas"], max_length=150)

        async def guardar(_=None):
            restaurante.editar_pedido(self.db, self.pedido_id, personas=int(numero(personas.value, 0) or 0),
                                      mozo=mozo.value or "", notas=notas.value or "")
            app.cerrar_dialogo()
            self.refrescar()
        app.dialogo(f"Editar {p['titulo']}", ft.Column([ft.Row([personas, mozo], spacing=10), notas], tight=True,
                                                       spacing=12), [
            boton("Cancelar", on_click=accion(app.cerrar_dialogo), tipo="fantasma"),
            boton("Guardar", ft.Icons.CHECK, tarea(guardar), "primario")], ancho=480, icono=ft.Icons.EDIT_NOTE)

    def _elegir_mesa(self, titulo_, ocupadas, al_elegir):
        app = self.app
        mesas = [m for m in restaurante.mesas(self.db) if bool(m["pedido_id"]) == ocupadas
                 and m["pedido_id"] != self.pedido_id]
        if not mesas:
            app.aviso("No hay mesas " + ("ocupadas para unir" if ocupadas else "libres"), tipo="info")
            return

        def elegido(m):
            app.cerrar_dialogo()
            al_elegir(m)
        app.dialogo(titulo_, ft.Row([estilo.chip(f"{m['nombre']} · {m['ambiente']}", False, accion(elegido, m))
                                     for m in mesas], wrap=True, spacing=8, run_spacing=8), [
            boton("Cancelar", on_click=accion(app.cerrar_dialogo), tipo="fantasma")], ancho=560,
            icono=ft.Icons.TABLE_RESTAURANT_OUTLINED)

    def _mover(self):
        def mover(m):
            try:
                restaurante.mover(self.db, self.pedido_id, m["id"])
            except ValueError as e:
                self.app.aviso(str(e), tipo="aviso")
                return
            self.app.aviso(f"El pedido pasó a {m['nombre']}", tipo="ok")
            self.refrescar()
        if self.p["tipo"] != "mesa":
            self.app.aviso("Solo se mueven los pedidos de mesa", tipo="info")
            return
        self._elegir_mesa("Mover a otra mesa", False, mover)

    def _unir(self):
        def unir(m):
            try:
                restaurante.unir(self.db, self.pedido_id, m["pedido_id"])
            except ValueError as e:
                self.app.aviso(str(e), tipo="aviso")
                return
            self.app.aviso(f"Mesas unidas: todo quedó en {m['nombre']}", tipo="ok")
            self.mesas.abrir_pedido(m["pedido_id"])
        self._elegir_mesa("Unir con otra mesa", True, unir)

    def _anular_pedido(self):
        app = self.app

        def anular(motivo):
            try:
                restaurante.anular_pedido(self.db, self.pedido_id, motivo, app.usuario["usuario"])
            except ValueError as e:
                app.aviso(str(e), tipo="aviso")
                return
            app.evento("restaurante.anular", f"{self.p['titulo']} · {motivo}")
            app.aviso("Pedido anulado", tipo="ok")
            self.mesas.volver()
        app.pedir_motivo(f"Anular {self.p['titulo']}", "Se anula todo el pedido y la mesa queda libre.", anular,
                         "Anular pedido", minimo=3)


class CuentaMesa:
    """Hace de «carrito» para el cobro del punto de venta (DialogoCobro) con lo que se cobra de la mesa."""

    def __init__(self, vista, lineas, caja):
        self.vista = vista
        self.app = vista.app
        self.db = vista.db
        self.carrito = lineas
        self.caja = caja
        self.descuento = 0.0
        self.cliente = self.db.cliente(config.CLIENTE_VARIOS)
        self.tipo = self.app.ajustes.get("comprobante_defecto") or "nota"
        self.almacen_id = self.db.almacen_de_venta()
        pct = float(self.app.ajustes.get("restaurante_propina_pct") or 0)
        self.propina_sugerida = round(self.totales_actuales()["total"] * pct / 100, 2) if pct else 0.0

    def totales_actuales(self):
        monto = self.app.ajustes.get("icbper_monto")
        items = [dict(l, icbper=ventas.icbper_linea(l["cantidad"], 1, l["producto"].get("icbper"), monto))
                 for l in self.carrito]
        return ventas.calcular(items, 0, ventas.tasa_venta(self.app.ajustes),
                               self.app.ajustes.get("precios_incluyen_impuesto"))

    def elegir_comprobante(self):
        app = self.app
        tipos = [(k, v) for k, v in config.COMPROBANTES.items()
                 if not (k == "factura" and app.ajustes.get("sunat_activo") and app.ajustes.get("sunat_regimen") == "nrus")]
        if self.tipo not in dict(tipos):
            self.tipo = "boleta"
        selector = estilo.segmentos(tipos, self.tipo, None)
        cliente_texto = ft.Text(self.cliente["nombre"], size=13.5, weight=ft.FontWeight.W_600, expand=True)

        async def cambiar_tipo(e):
            self.tipo = e.control.selected[0]
        selector.on_change = estilo.seguro(cambiar_tipo)

        def elegido(cliente_id):
            self.cliente = self.db.cliente(cliente_id)
            self.elegir_comprobante()

        def buscar():
            app.cerrar_dialogo()
            elegir_cliente(app, elegido)

        async def seguir(_=None):
            if self.tipo == "factura" and (self.cliente["tipo_doc"] != "RUC" or len(self.cliente["num_doc"] or "") != 11):
                app.aviso("La factura necesita un cliente con RUC", tipo="aviso")
                return
            if sunat.es_electronico(self.tipo, app.ajustes):
                try:
                    sunat.validar_venta(self.tipo, self.cliente, self.totales_actuales()["total"], 0, None,
                                        app.ajustes)
                except ValueError as e:
                    app.aviso(str(e), tipo="aviso", duracion=7000)
                    return
            app.cerrar_dialogo()
            DialogoCobro(self, self.caja).abrir()

        total = self.totales_actuales()["total"]
        app.dialogo(f"Cobrar {self.vista.p['titulo']}", ft.Column([
            ft.Container(ft.Column([secundario("A cobrar", 13),
                                    ft.Text(app.dinero(total), size=32, weight=ft.FontWeight.W_800),
                                    secundario(plural(len(self.carrito), "plato", "platos"), 12)],
                                   horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=2),
                         padding=14, border_radius=12, bgcolor=estilo.suave(Marca.primario, 0.08)),
            estilo.etiqueta("Comprobante"), selector,
            estilo.etiqueta("Cliente"),
            ft.Row([estilo.avatar(self.cliente["nombre"], tam=34), cliente_texto,
                    boton("Cambiar", ft.Icons.PERSON_SEARCH, accion(buscar), "fantasma")], spacing=10),
        ], tight=True, spacing=10), [
            boton("Cancelar", on_click=accion(app.cerrar_dialogo), tipo="fantasma"),
            boton("Continuar", ft.Icons.ARROW_FORWARD, tarea(seguir), "primario")], ancho=480,
            icono=ft.Icons.PAYMENTS_OUTLINED)

    def _buscar_cliente(self):
        app = self.app

        def elegido(cliente_id):
            self.cliente = self.db.cliente(cliente_id)
            DialogoCobro(self, self.caja).abrir()
        elegir_cliente(app, elegido)

    def venta_registrada(self, venta_id, propina=0.0):
        cerrado = restaurante.registrar_cobro(self.db, self.vista.pedido_id, venta_id, self.carrito)
        mesas = self.vista.mesas
        if cerrado:
            mesas.volver()
            al_cerrar, texto_ = (lambda: self.app.cerrar_dialogo()), "Volver a las mesas"
        else:
            self.vista.refrescar()
            al_cerrar, texto_ = (lambda: self.app.cerrar_dialogo()), "Seguir con la mesa"
        mostrar_venta_registrada(self.app, venta_id, al_cerrar, texto_, propina)


# ── Cocina ──

class Cocina(_Latido):
    def __init__(self, app):
        self.app = app
        self.db = app.db
        self.area = None
        self.subtitulo = secundario("", 13)
        self.filtro = estilo.segmentos([("todas", "Todo"), ("cocina", "Cocina"), ("bar", "Bar")], "todas",
                                       lambda e: self._filtrar(e))
        self.tablero = ft.GridView(max_extent=360, child_aspect_ratio=0.78, spacing=14, run_spacing=14, expand=True)
        self.zonas = {}
        self.control = ft.Container(ft.Column([
            estilo.encabezado("Cocina", self.subtitulo, [estilo.zona(self.zonas, "filtro", self.filtro)]),
            estilo.zona(self.zonas, "tablero", ft.Container(self.tablero, expand=True)),
        ], spacing=16, expand=True), padding=ft.Padding.symmetric(horizontal=28, vertical=24), expand=True)

    def al_mostrar(self):
        self.refrescar()
        self.latir("cocina")

    def _filtrar(self, e):
        valor = e.control.selected[0]
        self.area = None if valor == "todas" else valor
        self.refrescar()

    def refrescar(self, silencioso=False):
        grupos = restaurante.cocina(self.db, self.area)
        self.tablero.controls = [self._comanda(g) for g in grupos] or [ft.Container(estilo.estado_vacio(
            ft.Icons.SOUP_KITCHEN_OUTLINED, "Sin pedidos en preparación",
            "Cuando un mozo envíe un pedido aparecerá aquí, el más antiguo primero."))]
        pendientes = sum(1 for g in grupos for i in g["items"] if i["estado"] != "listo")
        self.subtitulo.value = (plural(len(grupos), "comanda") + f" · {pendientes} por preparar"
                                if grupos else "Todo despachado")
        actualizar(self.tablero, self.subtitulo)

    def _comanda(self, g):
        color = _color_tiempo(g["minutos"])
        todos_listos = all(i["estado"] == "listo" for i in g["items"])
        filas = []
        for i in g["items"]:
            listo = i["estado"] == "listo"
            filas.append(ft.Container(ft.Row([
                ft.Text(cantidad(i["cantidad"]), size=20, weight=ft.FontWeight.W_800, width=34),
                ft.Column([ft.Text(i["descripcion"], size=14.5, weight=ft.FontWeight.W_600,
                                   style=ft.TextStyle(decoration=ft.TextDecoration.LINE_THROUGH) if listo else None),
                           *([ft.Text(f"» {i['notas']}", size=12.5, color=estilo.AMBAR, weight=ft.FontWeight.W_600)]
                             if i["notas"] else [])], spacing=1, expand=True, tight=True),
                estilo.insignia(restaurante.ESTADOS_ITEM[i["estado"]], COLOR_ITEM[i["estado"]], tam=10)],
                spacing=8), padding=ft.Padding.symmetric(horizontal=8, vertical=7), border_radius=8, ink=True,
                bgcolor=estilo.suave(estilo.VERDE, 0.10) if listo else None, on_click=accion(self._avanzar, i),
                tooltip="Toca para pasar al siguiente estado"))
        botones = [boton("Despachar", ft.Icons.DONE_ALL, accion(self._despachar, g), "primario", expand=True)] \
            if todos_listos else [
            boton("Empezar", ft.Icons.LOCAL_FIRE_DEPARTMENT_OUTLINED, accion(self._todos, g, "preparando"),
                  expand=True),
            boton("Todo listo", ft.Icons.CHECK, accion(self._todos, g, "listo"), "primario", expand=True)]
        destino = g["destino"] + (f" · {g['cliente']}" if g["tipo"] != "mesa" and g["cliente"] else "")
        return ft.Container(ft.Column([
            ft.Container(ft.Row([
                ft.Column([ft.Text(destino, size=17, weight=ft.FontWeight.W_800, color="#FFFFFF", max_lines=1),
                           ft.Text(f"Comanda {g['comanda']} · {config.AREAS_PREPARACION.get(g['area'], g['area'])}"
                                   + (f" · {g['mozo']}" if g["mozo"] else ""), size=11.5,
                                   color=ft.Colors.with_opacity(0.85, "#FFFFFF"))], spacing=0, expand=True),
                ft.Column([ft.Icon(ft.Icons.TIMER_OUTLINED, color="#FFFFFF", size=16),
                           ft.Text(_tiempo(g["minutos"]), size=12, weight=ft.FontWeight.W_700, color="#FFFFFF")],
                          spacing=0, horizontal_alignment=ft.CrossAxisAlignment.CENTER)]),
                bgcolor=estilo.VERDE if todos_listos else color, padding=12,
                border_radius=ft.BorderRadius.only(top_left=14, top_right=14)),
            ft.Container(ft.Column(filas, spacing=2, scroll=ft.ScrollMode.AUTO), expand=True,
                         padding=ft.Padding.symmetric(horizontal=6)),
            ft.Container(ft.Row(botones, spacing=8), padding=ft.Padding.only(left=10, right=10, bottom=10)),
        ], spacing=6), bgcolor=ft.Colors.SURFACE, border_radius=14,
            border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
            shadow=ft.BoxShadow(blur_radius=14, spread_radius=-6, color=ft.Colors.with_opacity(0.18, "#0F172A")))

    def _avanzar(self, item):
        try:
            restaurante.avanzar(self.db, item["id"])
        except ValueError as e:
            self.app.aviso(str(e), tipo="aviso")
            return
        self.app.invalidar("mesas")
        self.refrescar()

    def _todos(self, grupo, estado):
        for i in grupo["items"]:
            if estado == "preparando" and i["estado"] == "enviado" or estado == "listo" and i["estado"] != "listo":
                restaurante.avanzar(self.db, i["id"], estado)
        self.app.invalidar("mesas")
        self.refrescar()

    def _despachar(self, grupo):
        for i in grupo["items"]:
            restaurante.avanzar(self.db, i["id"], "servido")
        self.app.invalidar("mesas")
        self.refrescar()
