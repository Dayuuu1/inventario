"""Exporta los reportes a Excel (.xlsx), PDF y CSV con los datos y el logo del negocio."""

import csv
import io
import os
from datetime import date, datetime

from . import config
from .documentos import _color, _preparar
from .reportes import formatear
from .utils import ahora, escribir_atomico, fecha_desde, fh_desde


def _empresa_linea(empresa):
    partes = [empresa.get("empresa_ruc") and f"RUC {empresa['empresa_ruc']}", empresa.get("empresa_direccion")]
    return " · ".join(p for p in partes if p)


# ── CSV ──

def a_csv(reporte, ruta):
    """CSV en UTF-8 con BOM y punto y coma: Excel en español lo abre con tildes y columnas correctas."""
    salida = io.StringIO()
    escritor = csv.writer(salida, delimiter=";", quoting=csv.QUOTE_MINIMAL)
    escritor.writerow([c.titulo for c in reporte.columnas])
    for fila in reporte.filas:
        escritor.writerow([formatear(fila.get(c.clave), c.tipo) for c in reporte.columnas])
    escribir_atomico(ruta, ("﻿" + salida.getvalue()).encode("utf-8"))


# ── Excel ──

def a_excel(reporte, ruta, empresa, logo=None):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    color = "%02X%02X%02X" % _color(empresa.get("color_primario"))
    libro = Workbook()
    hoja = libro.active
    hoja.title = reporte.titulo[:31]
    columnas = reporte.columnas
    n = max(1, len(columnas))
    columna_texto = 1
    if logo:
        try:
            from openpyxl.drawing.image import Image as ImagenXL
            from PIL import Image
            imagen = Image.open(io.BytesIO(logo))
            imagen.thumbnail((240, 64))
            buffer = io.BytesIO()
            imagen.save(buffer, "PNG")
            buffer.seek(0)
            hoja.add_image(ImagenXL(buffer), "A1")
            columna_texto = 3
        except Exception:
            pass
    hoja.cell(1, columna_texto, empresa.get("empresa_nombre", "")).font = Font(size=15, bold=True)
    hoja.cell(2, columna_texto, _empresa_linea(empresa)).font = Font(size=10, color="555555")
    hoja.cell(3, columna_texto, reporte.titulo).font = Font(size=13, bold=True, color=color)
    hoja.cell(4, columna_texto, f"{reporte.periodo} · Generado el {ahora():%d/%m/%Y %H:%M}").font = \
        Font(size=10, color="555555")
    for f in range(1, 5):
        hoja.row_dimensions[f].height = 18
    inicio = 6
    borde = Side(style="thin", color="D9D9D9")
    caja = Border(left=borde, right=borde, top=borde, bottom=borde)
    for i, c in enumerate(columnas, 1):
        celda = hoja.cell(inicio, i, c.titulo)
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor=color)
        celda.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        celda.border = caja
        hoja.column_dimensions[get_column_letter(i)].width = max(8, c.ancho * 1.25)
    hoja.row_dimensions[inicio].height = 30
    alinear = {"izq": "left", "der": "right", "centro": "center"}
    franja = PatternFill("solid", fgColor="F5F7FA")
    for numero, fila in enumerate(reporte.filas):
        for i, c in enumerate(columnas, 1):
            celda = hoja.cell(inicio + 1 + numero, i)
            _valor_excel(celda, fila.get(c.clave), c.tipo)
            celda.alignment = Alignment(horizontal=alinear[c.alineacion], vertical="center", wrap_text=c.ancho >= 24)
            celda.border = caja
            if numero % 2:
                celda.fill = franja
            if c.tipo == "estado" and fila.get("_color"):
                celda.font = Font(bold=True, color=fila["_color"].lstrip("#").upper())
    ultima = inicio + len(reporte.filas)
    if reporte.totales:
        ultima += 1
        for i, c in enumerate(columnas, 1):
            celda = hoja.cell(ultima, i)
            if c.clave in reporte.totales:
                _valor_excel(celda, reporte.totales[c.clave], c.tipo)
            elif i == 1:
                celda.value = "Total"
            celda.font = Font(bold=True)
            celda.fill = PatternFill("solid", fgColor="E8EDF5")
            celda.border = caja
            celda.alignment = Alignment(horizontal=alinear[c.alineacion])
    hoja.freeze_panes = hoja.cell(inicio + 1, 1)
    if reporte.filas:
        hoja.auto_filter.ref = f"A{inicio}:{get_column_letter(n)}{inicio + len(reporte.filas)}"
    for nota in reporte.notas:
        ultima += 2
        hoja.cell(ultima, 1, nota).font = Font(italic=True, size=9, color="555555")
    hoja.page_setup.orientation = "landscape" if reporte.horizontal else "portrait"
    hoja.page_setup.fitToWidth = 1
    hoja.sheet_properties.pageSetUpPr.fitToPage = True
    hoja.print_title_rows = f"{inicio}:{inicio}"
    libro.properties.creator = config.APP_NOMBRE
    libro.properties.title = reporte.titulo
    buffer = io.BytesIO()
    libro.save(buffer)
    escribir_atomico(ruta, buffer.getvalue())


def _valor_excel(celda, valor, tipo):
    if valor is None or valor == "":
        celda.value = None
    elif tipo == "fecha":
        celda.value = fecha_desde(valor) if not isinstance(valor, date) else valor
        celda.number_format = "DD/MM/YYYY"
    elif tipo == "fechahora":
        celda.value = fh_desde(valor) if not isinstance(valor, datetime) else valor
        celda.number_format = "DD/MM/YYYY HH:MM"
    elif tipo == "porcentaje":
        celda.value = float(valor) / 100
        celda.number_format = "0.0%"
    elif tipo == "moneda":
        celda.value = round(float(valor), 2)
        celda.number_format = "#,##0.00"
    elif tipo == "cantidad":
        celda.value = float(valor)
        celda.number_format = "#,##0.###"
    elif tipo == "entero":
        celda.value = int(valor)
        celda.number_format = "#,##0"
    else:
        celda.value = valor


# ── PDF ──

def a_pdf(reporte, ruta, empresa, logo=None, usuario=""):
    from fpdf import FPDF
    from fpdf.fonts import FontFace

    color = _color(empresa.get("color_primario"))
    generado = ahora()

    class Documento(FPDF):
        def header(self):
            y = 9
            x_texto = self.l_margin
            if logo:
                try:
                    info = self.image(io.BytesIO(logo), x=self.l_margin, y=y, h=14)
                    x_texto = self.l_margin + min(60, float(getattr(info, "rendered_width", 26) or 26)) + 4
                except Exception:
                    pass
            self.set_xy(x_texto, y)
            self.set_font(fuente, "B", 13)
            self.set_text_color(25, 25, 30)
            self.cell(0, 6, limpio(empresa.get("empresa_nombre", "")), new_x="LMARGIN", new_y="NEXT")
            self.set_x(x_texto)
            self.set_font(fuente, "", 8.5)
            self.set_text_color(90, 90, 100)
            self.cell(0, 4.5, limpio(_empresa_linea(empresa)), new_x="LMARGIN", new_y="NEXT")
            self.set_xy(self.l_margin, y)
            self.set_font(fuente, "B", 12)
            self.set_text_color(*color)
            self.cell(0, 6, limpio(reporte.titulo), align="R", new_x="LMARGIN", new_y="NEXT")
            self.set_font(fuente, "", 8.5)
            self.set_text_color(90, 90, 100)
            self.cell(0, 4.5, limpio(reporte.periodo), align="R", new_x="LMARGIN", new_y="NEXT")
            self.set_draw_color(*color)
            self.set_line_width(0.6)
            self.line(self.l_margin, 26, self.w - self.r_margin, 26)
            self.set_y(30)
            self.set_text_color(25, 25, 30)

        def footer(self):
            self.set_y(-11)
            self.set_font(fuente, "", 7.5)
            self.set_text_color(120, 120, 130)
            pie = f"Generado con {config.APP_NOMBRE} el {generado:%d/%m/%Y %H:%M}"
            if usuario:
                pie += f" por {usuario}"
            self.cell(0, 5, limpio(pie), align="L")
            self.set_x(self.l_margin)
            self.cell(0, 5, f"Página {self.page_no()} de {{nb}}", align="R")

    pdf = Documento(orientation="L" if reporte.horizontal else "P", unit="mm", format="A4")
    fuente, limpio = _preparar(pdf)
    pdf.set_title(limpio(reporte.titulo))
    pdf.set_author(limpio(empresa.get("empresa_nombre", "")))
    pdf.set_creator(config.APP_NOMBRE)
    pdf.set_auto_page_break(True, margin=15)
    pdf.set_margins(10, 10, 10)
    pdf.add_page()
    columnas = reporte.columnas
    if reporte.filas:
        encabezados = FontFace(emphasis="BOLD", color=(255, 255, 255), fill_color=color, size_pt=7.5)
        alinear = {"izq": "LEFT", "der": "RIGHT", "centro": "CENTER"}
        pdf.set_font(fuente, "", 7.5)
        with pdf.table(col_widths=[c.ancho for c in columnas], text_align=[alinear[c.alineacion] for c in columnas],
                       headings_style=encabezados, line_height=4.2, cell_fill_color=(245, 247, 250),
                       cell_fill_mode="ROWS", borders_layout="HORIZONTAL_LINES", padding=(1.2, 1.2),
                       repeat_headings=1, v_align="MIDDLE") as tabla:
            fila_t = tabla.row()
            for c in columnas:
                fila_t.cell(limpio(c.titulo))
            for f in reporte.filas:
                fila_t = tabla.row()
                for c in columnas:
                    estilo = None
                    if c.tipo == "estado" and f.get("_color"):
                        rgb = tuple(int(f["_color"].lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
                        estilo = FontFace(emphasis="BOLD", color=rgb)
                    fila_t.cell(limpio(formatear(f.get(c.clave), c.tipo)), style=estilo)
            if reporte.totales:
                fila_t = tabla.row()
                negrita = FontFace(emphasis="BOLD", fill_color=(232, 237, 245))
                for i, c in enumerate(columnas):
                    valor = formatear(reporte.totales[c.clave], c.tipo) if c.clave in reporte.totales else \
                        ("Total" if i == 0 else "")
                    fila_t.cell(limpio(valor), style=negrita)
    else:
        pdf.set_font(fuente, "", 10)
        pdf.cell(0, 10, "No hay datos para el período y los filtros elegidos.", align="C")
    if reporte.notas:
        pdf.ln(4)
        pdf.set_font(fuente, "", 7.5)
        pdf.set_text_color(90, 90, 100)
        for nota in reporte.notas:
            pdf.multi_cell(0, 4, limpio(nota), new_x="LMARGIN", new_y="NEXT")
    escribir_atomico(ruta, bytes(pdf.output()))


def exportar(reporte, formato, ruta, empresa, logo=None, usuario=""):
    if formato == "xlsx":
        a_excel(reporte, ruta, empresa, logo)
    elif formato == "pdf":
        a_pdf(reporte, ruta, empresa, logo, usuario)
    elif formato == "csv":
        a_csv(reporte, ruta)
    else:
        raise ValueError(f"Formato no soportado: {formato}")
    return ruta


def guardar_pdf(datos: bytes, carpeta, nombre):
    """Guarda un PDF generado (comprobante, etiquetas…) en la carpeta indicada y devuelve la ruta."""
    ruta = os.path.join(carpeta, nombre)
    escribir_atomico(ruta, datos)
    return ruta
