"""Garantías (módulo de series e IMEI): buscar un equipo vendido por su serie, el cliente o el comprobante."""

import flet as ft

from nucleo import rubros
from nucleo.utils import fecha_corta, fh_corta, plural

from . import estilo
from .estilo import Tabla, campo, celda_texto, con_evento, secundario


class Garantias:
    def __init__(self, app):
        self.app = app
        self.db = app.db
        self.subtitulo = secundario("", 13)
        self.buscar = campo(None, pista="Serie o IMEI (se puede escanear), cliente, producto o comprobante",
                            icono=ft.Icons.QR_CODE_SCANNER, expand=True, autofocus=True,
                            on_change=con_evento(lambda e: self.pintar()))
        self.tabla = Tabla([("Serie / IMEI", 190), ("Producto", None), ("Comprobante", 140), ("Vendido", 130),
                            ("Cliente", 200), ("Garantía hasta", 120), ("Estado", 120, "centro")],
                           al_tocar=self._ver_venta, alto_fila=50,
                           vacio=estilo.estado_vacio(ft.Icons.VERIFIED_USER_OUTLINED, "Sin equipos vendidos con serie",
                                                     "Cuando vendas un producto que pide número de serie o IMEI, "
                                                     "aparecerá aquí con su garantía."))
        self.zonas = {}
        self.control = ft.Container(ft.Column([
            estilo.encabezado("Garantías", self.subtitulo),
            estilo.zona(self.zonas, "buscar", ft.Row([self.buscar])),
            estilo.zona(self.zonas, "tabla", self.tabla.control),
        ], spacing=16, expand=True), padding=ft.Padding.symmetric(horizontal=28, vertical=24), expand=True)

    def al_mostrar(self):
        self.pintar()

    def pintar(self):
        encontrados = rubros.garantias(self.db, (self.buscar.value or "").strip())
        filas = []
        for g in encontrados:
            if g["anulada"]:
                estado = estilo.insignia("Venta anulada", estilo.ROJO, tam=10.5)
            elif not g["meses"]:
                estado = estilo.insignia("Sin garantía", estilo.GRIS, tam=10.5)
            elif g["vigente"]:
                estado = estilo.insignia("Vigente", estilo.VERDE, ft.Icons.VERIFIED_USER_OUTLINED, tam=10.5)
            else:
                estado = estilo.insignia("Vencida", estilo.AMBAR, tam=10.5)
            filas.append((g, [
                ft.Text(g["serie"], size=13, weight=ft.FontWeight.W_700, font_family="Consolas", selectable=True),
                celda_texto(g["producto"]), celda_texto(g["documento"]), celda_texto(fh_corta(g["fecha"]),
                                                                                     secundario_=True),
                celda_texto(g["cliente"]),
                celda_texto(fecha_corta(g["vence"]) if g["vence"] else "—"), estado]))
        vigentes = sum(1 for g in encontrados if g["vigente"])
        self.subtitulo.value = (plural(len(encontrados), "equipo vendido", "equipos vendidos") +
                                f" con serie · {vigentes} en garantía")
        estilo.actualizar(self.subtitulo)
        self.tabla.filas(filas)

    def _ver_venta(self, garantia):
        from .ventas import DetalleVenta
        DetalleVenta(self.app, garantia["venta_id"], self.pintar).abrir()
