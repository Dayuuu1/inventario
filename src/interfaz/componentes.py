"""Componentes compartidos por varias secciones: filtro de período y buscador de productos."""

import flet as ft

from nucleo.reportes import rango_rapido
from nucleo.utils import cantidad, coincide

from . import estilo
from .estilo import SelectorFecha, accion, actualizar, campo, con_evento, secundario, tarea


class FiltroPeriodo:
    """Atajos (hoy, 7 días, este mes…) y las fechas desde/hasta. Llama a `al_cambiar()` cuando cambian."""

    ATAJOS = [("hoy", "Hoy"), ("7dias", "7 días"), ("mes", "Este mes"), ("mes_pasado", "Mes pasado"),
              ("anio", "Este año")]

    def __init__(self, app, al_cambiar, inicial="hoy"):
        self.app = app
        self.al_cambiar = al_cambiar
        self.atajo = inicial
        desde, hasta = rango_rapido(inicial, app.hoy())
        self.desde = SelectorFecha(lambda: app.page, desde, self._manual, "Desde", ancho=140)
        self.hasta = SelectorFecha(lambda: app.page, hasta, self._manual, "Hasta", ancho=140)
        self.chips = ft.Row(spacing=6)
        self.control = ft.Row([self.chips, self.desde.control, self.hasta.control], spacing=8,
                              vertical_alignment=ft.CrossAxisAlignment.CENTER)
        self._pintar()

    def _pintar(self):
        self.chips.controls = [estilo.chip(t, k == self.atajo, accion(self.elegir, k)) for k, t in self.ATAJOS]
        actualizar(self.chips)

    def elegir(self, clave):
        self.atajo = clave
        desde, hasta = rango_rapido(clave, self.app.hoy())
        self.desde.fijar(desde, avisar=False)
        self.hasta.fijar(hasta, avisar=False)
        self._pintar()
        self.al_cambiar()

    def _manual(self, _):
        self.atajo = None
        if self.hasta.valor and self.desde.valor and self.hasta.valor < self.desde.valor:
            self.hasta.fijar(self.desde.valor, avisar=False)
        self._pintar()
        self.al_cambiar()

    @property
    def rango(self):
        return self.desde.valor, self.hasta.valor


class SelectorProducto:
    """Campo de búsqueda con la lista de coincidencias debajo. Enter elige el código exacto o el único resultado."""

    def __init__(self, app, al_elegir, almacen_id=None, solo_stock=False, pista=None, autofocus=False,
                 incluir_servicios=False, expand=True, reenfocar=True):
        self.app = app
        self.al_elegir = al_elegir
        self.almacen_id = almacen_id
        self.solo_stock = solo_stock
        self.incluir_servicios = incluir_servicios
        self.reenfocar = reenfocar
        self.productos = []
        self.campo = campo(None, pista=pista or "Buscar producto por nombre, código o código de barras",
                           icono=ft.Icons.SEARCH, autofocus=autofocus, expand=True,
                           on_change=con_evento(lambda e: self._pintar()), on_submit=tarea(self._enter))
        self.resultados = ft.Column(spacing=0, scroll=ft.ScrollMode.AUTO)
        self.caja = ft.Container(self.resultados, visible=False, border_radius=10, bgcolor=ft.Colors.SURFACE,
                                 border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT), padding=4,
                                 shadow=ft.BoxShadow(blur_radius=14, spread_radius=-6,
                                                     color=ft.Colors.with_opacity(0.18, "#0F172A")))
        self.control = ft.Column([ft.Row([self.campo]), self.caja], spacing=4, tight=True, expand=expand)
        self.recargar()

    def recargar(self, almacen_id=None):
        if almacen_id is not None:
            self.almacen_id = almacen_id
        self.productos = [p for p in self.app.db.productos(activos=True, almacen_id=self.almacen_id)
                          if self.incluir_servicios or p["tipo"] == "producto"]

    def _coincidencias(self):
        texto_ = (self.campo.value or "").strip()
        if not texto_:
            return []
        return [p for p in self.productos if (not self.solo_stock or p["stock"] > 0)
                and coincide(texto_, p["nombre"], p["codigo"], p["barras"], p["marca"])][:8]

    def _pintar(self):
        moneda = self.app.moneda
        filas = []
        for p in self._coincidencias():
            filas.append(ft.Container(ft.Row([
                estilo.celda_producto(p, tam=30), secundario(f"Stock {cantidad(p['stock'])} {p['unidad']}", 11.5),
                ft.Text(f"{moneda} {p['precio']:,.2f}", size=12.5, weight=ft.FontWeight.W_600, width=86,
                        text_align=ft.TextAlign.RIGHT)], spacing=10),
                padding=ft.Padding.symmetric(horizontal=8, vertical=5), border_radius=8, ink=True,
                on_click=accion(self._elegir, p)))
        self.resultados.controls = filas
        self.caja.visible = bool(filas) or bool((self.campo.value or "").strip())
        if not filas and self.caja.visible:
            self.resultados.controls = [ft.Container(secundario("Sin coincidencias", 12), padding=8)]
        actualizar(self.caja)

    async def _enter(self, _=None):
        texto_ = (self.campo.value or "").strip()
        producto, _presentacion = self.app.db.producto_por_codigo(texto_, self.almacen_id)
        if producto and (self.incluir_servicios or producto["tipo"] == "producto"):
            self._elegir(producto)
        else:
            coincidencias = self._coincidencias()
            if len(coincidencias) == 1:
                self._elegir(coincidencias[0])
                if not self.reenfocar:
                    return
        if producto and not self.reenfocar:
            return
        await self.enfocar()

    async def enfocar(self):
        try:
            await self.campo.focus()
        except Exception:
            pass

    def _elegir(self, producto):
        self.campo.value = ""
        self.caja.visible = False
        actualizar(self.campo, self.caja)
        self.al_elegir(producto)
