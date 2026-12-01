"""Importa el catálogo de productos desde Excel (.xlsx) o CSV, y exporta la plantilla y el catálogo actual.

Las columnas se reconocen por su título (sin importar tildes ni mayúsculas). Un producto con un código que ya
existe se actualiza (datos y precios; el stock solo se carga en productos nuevos: para corregir el stock de uno
existente se usa un ajuste o una toma de inventario).
"""

import csv
import io

from . import inventario
from .basedatos import DatoDuplicado
from .utils import escribir_atomico, numero, para_buscar

COLUMNAS = [
    ("codigo", "Código", ["codigo", "sku", "cod", "codigo interno"]),
    ("barras", "Código de barras", ["codigo de barras", "barras", "ean", "upc"]),
    ("nombre", "Nombre", ["nombre", "producto", "descripcion", "articulo"]),
    ("categoria", "Categoría", ["categoria", "familia", "rubro", "linea"]),
    ("marca", "Marca", ["marca"]),
    ("unidad", "Unidad", ["unidad", "um", "unidad de medida"]),
    ("costo", "Costo", ["costo", "precio de compra", "costo unitario"]),
    ("precio", "Precio de venta", ["precio de venta", "precio", "pvp", "precio venta"]),
    ("precio_mayor", "Precio por mayor", ["precio por mayor", "precio mayor", "mayorista"]),
    ("cantidad_mayor", "Desde (cantidad)", ["desde (cantidad)", "cantidad mayor", "desde"]),
    ("stock", "Stock inicial", ["stock inicial", "stock", "cantidad", "existencia"]),
    ("stock_min", "Stock mínimo", ["stock minimo", "minimo"]),
    ("stock_max", "Stock máximo", ["stock maximo", "maximo"]),
    ("ubicacion", "Ubicación", ["ubicacion", "estante", "anaquel"]),
    ("impuesto", "Impuesto", ["impuesto", "igv", "afectacion"]),
]
EJEMPLOS = [
    ["P0001", "7751234567895", "Martillo de uña 16 oz", "Herramientas manuales", "Stanley", "UND", 18, 28, 25, 6, 12,
     3, 20, "A-01", "Gravado"],
    ["P0002", "", "Cable eléctrico N.° 14 (metro)", "Electricidad", "Indeco", "M", 1.3, 2.2, "", "", 300, 50, 500,
     "B-03", "Gravado"],
]


def _clave(titulo):
    titulo = para_buscar(str(titulo or "")).replace(".", "").replace("°", "").strip()
    for clave, _, alias in COLUMNAS:
        if titulo in alias:
            return clave
    return None


def leer(ruta):
    """Filas del archivo como diccionarios (con la clave de cada columna reconocida) y su número de fila."""
    if ruta.lower().endswith(".csv"):
        with open(ruta, "rb") as f:
            crudo = f.read()
        texto = crudo.decode("utf-8-sig", errors="replace")
        separador = ";" if texto.count(";") >= texto.count(",") else ","
        filas = list(csv.reader(io.StringIO(texto), delimiter=separador))
    else:
        from openpyxl import load_workbook
        libro = load_workbook(ruta, read_only=True, data_only=True)
        hoja = libro.active
        filas = [list(f) for f in hoja.iter_rows(values_only=True)]
        libro.close()
    # La cabecera es la primera fila que tenga una columna «nombre».
    for i, fila in enumerate(filas[:15]):
        claves = [_clave(c) for c in fila]
        if "nombre" in claves:
            datos = []
            for n, f in enumerate(filas[i + 1:], i + 2):
                registro = {c: v for c, v in zip(claves, f) if c}
                if any(v not in (None, "") for v in registro.values()):
                    datos.append((n, registro))
            return datos
    raise ValueError("No se encontró la fila de títulos (debe tener al menos la columna «Nombre»)")


def importar(db, filas, usuario=None, almacen_id=1):
    """Crea o actualiza los productos. Devuelve (creados, actualizados, [(fila, problema)])."""
    creados, actualizados, errores = 0, 0, []
    unidades = {u["codigo"].upper() for u in db.unidades()}
    existentes = {p["codigo"].lower(): p for p in db.productos()}
    for n, r in filas:
        try:
            nombre = " ".join(str(r.get("nombre") or "").split())
            if len(nombre) < 2:
                raise ValueError("Falta el nombre")
            codigo = str(r.get("codigo") or "").strip()
            if codigo.endswith(".0"):
                codigo = codigo[:-2]
            barras = str(r.get("barras") or "").strip()
            if barras.endswith(".0"):
                barras = barras[:-2]
            unidad = str(r.get("unidad") or "UND").strip().upper() or "UND"
            if unidad not in unidades:
                db.guardar_unidad(unidad, unidad.capitalize(), False)
                unidades.add(unidad)
            valores = {k: numero(r.get(k), None) if not isinstance(r.get(k), (int, float)) else float(r.get(k))
                       for k in ("costo", "precio", "precio_mayor", "cantidad_mayor", "stock", "stock_min",
                                 "stock_max")}
            if any(v is not None and v < 0 for v in valores.values()):
                raise ValueError("Hay montos o cantidades negativas")
            impuesto = para_buscar(str(r.get("impuesto") or "gravado"))
            impuesto = "exonerado" if impuesto.startswith("exo") else "inafecto" if impuesto.startswith("ina") \
                else "gravado"
            datos = {"nombre": nombre, "barras": barras, "unidad": unidad, "impuesto": impuesto,
                     "categoria_id": db.categoria_id(r.get("categoria")) if r.get("categoria") else None,
                     "marca_id": db.marca_id(r.get("marca")) if r.get("marca") else None,
                     "ubicacion": str(r.get("ubicacion") or "").strip()}
            for clave in ("precio", "precio_mayor", "cantidad_mayor", "stock_min", "stock_max"):
                if valores[clave] is not None:
                    datos[clave] = valores[clave]
            existente = existentes.get(codigo.lower()) if codigo else None
            if existente:
                if barras and db.barras_en_uso(barras, existente["id"]):
                    raise ValueError(f"El código de barras {barras} ya lo usa otro producto")
                if not r.get("categoria"):
                    datos.pop("categoria_id")
                if not r.get("marca"):
                    datos.pop("marca_id")
                db.actualizar_producto(existente["id"], datos)
                actualizados += 1
            else:
                if barras and db.barras_en_uso(barras):
                    raise ValueError(f"El código de barras {barras} ya lo usa otro producto")
                datos["codigo"] = codigo or db.siguiente_codigo()
                stock = valores["stock"] or 0
                nuevo = inventario.crear_producto(db, datos, costo=valores["costo"] or 0, usuario=usuario,
                                                  stock_inicial=[{"almacen_id": almacen_id, "cantidad": stock}]
                                                  if stock > 0 else None)
                existentes[datos["codigo"].lower()] = db.producto(nuevo)
                creados += 1
        except (ValueError, DatoDuplicado) as e:
            errores.append((n, str(e)))
    return creados, actualizados, errores


def plantilla(ruta):
    _libro([c[1] for c in COLUMNAS], EJEMPLOS, ruta, "Productos")


def exportar_catalogo(db, ruta):
    filas = []
    for p in db.productos():
        filas.append([p["codigo"], p["barras"], p["nombre"], p["categoria"] or "", p["marca"] or "", p["unidad"],
                      round(p["costo"], 4), p["precio"], p["precio_mayor"] or "", p["cantidad_mayor"] or "",
                      p["stock"], p["stock_min"], p["stock_max"], p["ubicacion"], p["impuesto"].capitalize()])
    _libro([c[1] for c in COLUMNAS], filas, ruta, "Catálogo")


def _libro(titulos, filas, ruta, nombre_hoja):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter
    libro = Workbook()
    hoja = libro.active
    hoja.title = nombre_hoja
    hoja.append(titulos)
    for i, _ in enumerate(titulos, 1):
        celda = hoja.cell(1, i)
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor="0F766E")
        hoja.column_dimensions[get_column_letter(i)].width = 34 if i == 3 else 16
    for fila in filas:
        hoja.append(fila)
    hoja.freeze_panes = "A2"
    buffer = io.BytesIO()
    libro.save(buffer)
    escribir_atomico(ruta, buffer.getvalue())
