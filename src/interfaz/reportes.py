"""Reportes: elegir el tipo, el período y los filtros, ver la vista previa y exportar a Excel, PDF o CSV."""

import flet as ft

from nucleo import exportar, reportes
from nucleo.reportes import RANGOS, formatear, rango_rapido
from nucleo.utils import abrir_con_sistema, nombre_archivo

from . import estilo
from .estilo import Marca, SelectorFecha, Tabla, accion, actualizar, boton, secundario, tarea, tarjeta

MAX_FILAS_VISTA = 400


class Reportes:
    def __init__(self, app):
        self.app = app
        self.db = app.db
        self.tipos_permitidos = [k for k, v in reportes.TIPOS.items() if not v[2] or app.puede("ver_costos")]
        self.tipo = self.tipos_permitidos[0]
        self.reporte = None
        hoy_ = app.hoy()
        desde, hasta = rango_rapido("mes", hoy_)
        self.desde = SelectorFecha(lambda: app.page, desde, etiqueta_="Desde", ancho=150)
        self.hasta = SelectorFecha(lambda: app.page, hasta, etiqueta_="Hasta", ancho=150)
        self.tipos = ft.Column(spacing=4)
        self.almacen = estilo.desplegable("Almacén", [], "", expand=True)
        self.categoria = estilo.desplegable("Categoría", [], "", expand=True)
        self.dias = estilo.desplegable("Vencen en", [(30, "30 días"), (60, "60 días"), (90, "90 días"),
                                                     (180, "6 meses"), (3650, "Todos")], 30, expand=True)
        self.periodo = ft.Column(spacing=10)
        self.titulo = ft.Text("Vista previa", size=16, weight=ft.FontWeight.W_700)
        self.detalle = secundario("Elige el tipo de reporte y el período, y pulsa «Generar».", 12.5)
        self.cargando = estilo.girando(18)
        self.cargando.visible = False
        self.botones_exportar = [
            boton("Excel", ft.Icons.TABLE_VIEW_OUTLINED, tarea(self._exportar, "xlsx"), disabled=True),
            boton("PDF", ft.Icons.PICTURE_AS_PDF_OUTLINED, tarea(self._exportar, "pdf"), disabled=True),
            boton("CSV", ft.Icons.DESCRIPTION_OUTLINED, tarea(self._exportar, "csv"), disabled=True),
        ]
        self.vista = ft.Container(expand=True, content=estilo.estado_vacio(
            ft.Icons.ASSESSMENT_OUTLINED, "Sin reporte", "La vista previa aparecerá aquí."))
        rapidos = ft.Row(wrap=True, spacing=6, run_spacing=6, controls=[
            ft.Container(ft.Text(t, size=12), padding=ft.Padding.symmetric(horizontal=10, vertical=5), border_radius=14,
                         border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT), ink=True,
                         on_click=accion(self._fijar_rango, k)) for k, t in RANGOS])
        self.bloque_periodo = ft.Column([estilo.etiqueta("Período"), rapidos,
                                         ft.Row([self.desde.control, self.hasta.control], spacing=8)], spacing=10)
        self.zonas = {}
        configuracion = tarjeta(ft.Column([
            estilo.etiqueta("Tipo de reporte"), self.tipos,
            ft.Container(height=4), self.bloque_periodo,
            ft.Container(height=4), estilo.etiqueta("Filtros"), self.almacen, self.categoria, self.dias,
            ft.Container(height=6),
            boton("Generar reporte", ft.Icons.PLAY_ARROW, accion(self.generar), "primario", expand=True, alto=42),
        ], spacing=10, scroll=ft.ScrollMode.AUTO), width=360)
        resultado = tarjeta(ft.Column([
            ft.Row([ft.Column([self.titulo, self.detalle], spacing=2, expand=True), self.cargando,
                    estilo.zona(self.zonas, "exportar", ft.Row(self.botones_exportar, spacing=8))], spacing=8),
            self.vista,
        ], spacing=14, expand=True), expand=True)
        self.control = ft.Container(ft.Column([
            estilo.encabezado("Reportes", "Ventas, utilidad, inventario valorizado, kardex, compras y cuentas, listos "
                                          "para imprimir o enviar"),
            ft.Row([estilo.zona(self.zonas, "configuracion", configuracion),
                    estilo.zona(self.zonas, "resultado", resultado)], spacing=16, expand=True,
                   vertical_alignment=ft.CrossAxisAlignment.STRETCH),
        ], spacing=16, expand=True), padding=ft.Padding.symmetric(horizontal=28, vertical=24), expand=True)
        self._pintar_tipos()

    def _fijar_rango(self, clave):
        desde, hasta = rango_rapido(clave, self.app.hoy())
        self.desde.fijar(desde, avisar=False)
        self.hasta.fijar(hasta, avisar=False)

    def al_mostrar(self):
        self.almacen.options = [ft.DropdownOption(key="", text="Todos los almacenes")] + [
            ft.DropdownOption(key=str(a["id"]), text=a["nombre"]) for a in self.db.almacenes()]
        self.categoria.options = [ft.DropdownOption(key="", text="Todas las categorías")] + [
            ft.DropdownOption(key=str(c["id"]), text=c["nombre"]) for c in self.db.categorias()]
        self.dias.value = str(int(self.app.ajustes.get("dias_alerta_vencimiento") or 30)) \
            if str(int(self.app.ajustes.get("dias_alerta_vencimiento") or 30)) in {o.key for o in self.dias.options} \
            else "30"
        self._pintar_tipos()

    def _pintar_tipos(self):
        filas = []
        for clave in self.tipos_permitidos:
            titulo_, descripcion, _, _ = reportes.TIPOS[clave]
            elegido = clave == self.tipo
            filas.append(ft.Container(ft.Row([
                ft.Icon(ft.Icons.RADIO_BUTTON_CHECKED if elegido else ft.Icons.RADIO_BUTTON_UNCHECKED, size=18,
                        color=Marca.primario if elegido else ft.Colors.ON_SURFACE_VARIANT),
                ft.Column([ft.Text(titulo_, size=13, weight=ft.FontWeight.W_600)] +
                          ([secundario(descripcion, 11.5)] if elegido else []), spacing=1, expand=True)], spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.START),
                padding=ft.Padding.symmetric(horizontal=10, vertical=7), border_radius=10,
                on_click=accion(self._elegir, clave), ink=True,
                bgcolor=estilo.suave(Marca.primario, 0.08) if elegido else None,
                border=ft.Border.all(1, Marca.primario if elegido else ft.Colors.OUTLINE_VARIANT)))
        self.tipos.controls = filas
        usa_periodo = reportes.TIPOS[self.tipo][3]
        self.bloque_periodo.visible = usa_periodo
        self.almacen.visible = self.tipo in ("inventario", "stock_bajo", "vencimientos", "kardex", "sin_movimiento") \
            and len(self.db.almacenes()) > 1
        self.categoria.visible = self.tipo in ("inventario", "ventas_productos", "sin_movimiento")
        self.dias.visible = self.tipo == "vencimientos"
        actualizar(self.tipos, self.bloque_periodo, self.almacen, self.categoria, self.dias)

    def _elegir(self, clave):
        self.tipo = clave
        self._pintar_tipos()

    # ── Generar ──

    def generar(self):
        desde, hasta = self.desde.valor, self.hasta.valor
        if hasta < desde:
            self.app.aviso("La fecha final es anterior a la inicial", tipo="aviso")
            return
        almacen = int(self.almacen.value) if self.almacen.value and self.almacen.visible else None
        categoria = int(self.categoria.value) if self.categoria.value and self.categoria.visible else None
        dias = int(self.dias.value or 30)
        self.cargando.visible = True
        for b in self.botones_exportar:
            b.disabled = True
        actualizar(self.cargando, *self.botones_exportar)
        tipo = self.tipo
        self.app.en_segundo_plano(lambda: reportes.generar(self.db, tipo, desde, hasta, almacen, categoria, dias),
                                  self._listo, self._fallo)

    def _fallo(self, error):
        self.cargando.visible = False
        actualizar(self.cargando)
        self.app.aviso(f"No se pudo generar el reporte: {error}", tipo="error")

    def _listo(self, reporte):
        self.reporte = reporte
        self.cargando.visible = False
        self.titulo.value = reporte.titulo
        n = len(reporte.filas)
        self.detalle.value = f"{reporte.periodo} · {n} fila{'s' if n != 1 else ''}" + (
            f" (vista previa de las primeras {MAX_FILAS_VISTA})" if n > MAX_FILAS_VISTA else "")
        for b in self.botones_exportar:
            b.disabled = not reporte.columnas
        columnas = reporte.columnas
        especificacion = [(c.titulo, max(56, c.ancho * 9), {"der": "der", "centro": "centro"}.get(c.alineacion, "izq"))
                          for c in columnas]
        tabla = Tabla(especificacion, alto_fila=40, vacio=estilo.estado_vacio(
            ft.Icons.INBOX_OUTLINED, "Sin datos", "No hay registros para el período y los filtros elegidos."))
        filas = []
        for f in reporte.filas[:MAX_FILAS_VISTA]:
            celdas = []
            for c in columnas:
                valor = formatear(f.get(c.clave), c.tipo)
                if c.tipo == "estado" and f.get("_color"):
                    celdas.append(estilo.insignia(valor, f["_color"], tam=11))
                else:
                    celdas.append(ft.Text(valor, size=12, max_lines=2, overflow=ft.TextOverflow.ELLIPSIS,
                                          tooltip=valor if len(valor) > 30 else None))
            filas.append((f, celdas))
        if reporte.totales and filas:
            celdas = []
            for i, c in enumerate(columnas):
                valor = formatear(reporte.totales[c.clave], c.tipo) if c.clave in reporte.totales else \
                    ("Total" if i == 0 else "")
                celdas.append(ft.Text(valor, size=12, weight=ft.FontWeight.W_700))
            filas.append((None, celdas))
        tabla.filas(filas)
        tabla.control.expand = False
        tabla.control.width = sum(e[1] for e in especificacion) + 12 * len(especificacion) + 32
        self.vista.content = ft.Row([tabla.control], scroll=ft.ScrollMode.AUTO, expand=True,
                                    vertical_alignment=ft.CrossAxisAlignment.STRETCH)
        actualizar(self.titulo, self.detalle, self.cargando, self.vista, *self.botones_exportar)

    # ── Exportar ──

    async def _exportar(self, formato):
        reporte = self.reporte
        if not reporte:
            return
        sufijo = f" {self.desde.valor:%Y%m%d}-{self.hasta.valor:%Y%m%d}" if reportes.TIPOS[reporte.tipo][3] else \
            f" {self.app.hoy():%Y%m%d}"
        ruta = await self.app.guardar_como(f"Guardar como {formato.upper()}",
                                           f"{nombre_archivo(reporte.titulo + sufijo)}.{formato}", [formato])
        if not ruta:
            return
        empresa, logo, usuario = self.app.ajustes, self.app.logo(), self.app.usuario["usuario"]
        self.cargando.visible = True
        actualizar(self.cargando)

        def listo(_):
            self.cargando.visible = False
            actualizar(self.cargando)
            self.app.evento("reporte.exportar", f"{reporte.titulo} ({reporte.periodo}) → {formato.upper()}")
            self.app.aviso("Reporte guardado", tipo="ok", accion_texto="Abrir", al_accion=lambda: abrir_con_sistema(ruta),
                           duracion=7000)
        self.app.en_segundo_plano(lambda: exportar.exportar(reporte, formato, ruta, empresa, logo, usuario), listo,
                                  self._fallo)
