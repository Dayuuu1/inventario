"""Productos: catálogo, ficha (precios, presentaciones, lotes, stock inicial), kardex, ajustes, etiquetas e
importación desde Excel."""

import flet as ft

import json

from nucleo import codigos, compras, config, documentos, exportar, importar, inventario, reportes, restaurante, rubros
from nucleo.basedatos import DatoDuplicado, NoPermitido
from nucleo.utils import (abrir_con_sistema, cantidad, coincide, fecha_desde, fh_corta, hoy, margen, numero, plural,
                          redondear)

from . import estilo
from .estilo import (Marca, Tabla, accion, actualizar, boton, campo, celda_producto, celda_texto, con_evento,
                     desplegable, secundario, tarea)
from .medios import preparar_imagen

EPS = 1e-9


def insignia_stock(producto):
    if producto["tipo"] == "servicio":
        return estilo.insignia("Servicio", estilo.CIAN)
    texto_ = f"{cantidad(producto['stock'])} {producto['unidad']}"
    if producto["stock"] <= EPS:
        return estilo.insignia(texto_ if producto["stock"] < -EPS else "Agotado", estilo.ROJO)
    if producto["stock_min"] and producto["stock"] <= producto["stock_min"]:
        return estilo.insignia(texto_, estilo.AMBAR, ft.Icons.WARNING_AMBER_ROUNDED)
    return estilo.insignia(texto_, estilo.VERDE)


class Productos:
    def __init__(self, app):
        self.app = app
        self.db = app.db
        self.lista = []
        self.filtrados = []
        self.imagenes = {}
        self.ver_costos = app.puede("ver_costos")
        self.subtitulo = secundario("", 13)
        self.buscar = campo(None, pista="Buscar por nombre, código, código de barras o marca", icono=ft.Icons.SEARCH,
                            expand=True, on_change=con_evento(lambda e: self.pintar()))
        self.categoria = desplegable(None, [], "", ancho=220, on_change=con_evento(lambda e: self.pintar()))
        self.filtro = estilo.segmentos([("activos", "Activos"), ("bajo", "Stock bajo"), ("agotados", "Agotados"),
                                        ("inactivos", "Inactivos"), ("todos", "Todos")], "activos",
                                       lambda e: self.pintar())
        columnas = [("Producto", None), ("Categoría", 150), ("Stock", 120, "centro")]
        if self.ver_costos:
            columnas.append(("Costo", 96, "der"))
        columnas.append(("Precio", 96, "der"))
        if self.ver_costos:
            columnas.append(("Margen", 76, "der"))
        columnas.append(("", 44, "centro"))
        self.tabla = Tabla(columnas, al_tocar=self.editar, alto_fila=56,
                           vacio=estilo.estado_vacio(ft.Icons.INVENTORY_2_OUTLINED, "Sin productos",
                                                     "Agrega tus productos uno por uno o impórtalos desde Excel.",
                                                     [boton("Nuevo producto", ft.Icons.ADD, accion(self.editar, None),
                                                            "primario")]))
        menu = ft.PopupMenuButton(
            content=ft.Container(ft.Row([ft.Icon(ft.Icons.IMPORT_EXPORT, size=18), ft.Text("Importar / exportar",
                                                                                         size=13.5)],
                                        spacing=8, tight=True),
                                 padding=ft.Padding.symmetric(horizontal=14, vertical=9), border_radius=8,
                                 border=ft.Border.all(1, ft.Colors.OUTLINE)),
            items=[ft.PopupMenuItem(content="Importar desde Excel o CSV…", icon=ft.Icons.UPLOAD_FILE_OUTLINED,
                                    on_click=tarea(self._importar)),
                   ft.PopupMenuItem(content="Descargar plantilla de Excel", icon=ft.Icons.DOWNLOAD_OUTLINED,
                                    on_click=tarea(self._plantilla)),
                   ft.PopupMenuItem(content="Exportar el catálogo a Excel", icon=ft.Icons.TABLE_VIEW_OUTLINED,
                                    on_click=tarea(self._exportar))])
        self.zonas = {}

        def z(clave, control):
            return estilo.zona(self.zonas, clave, control)
        acciones = [z("importar", menu),
                    z("etiquetas", boton("Etiquetas", ft.Icons.QR_CODE_2, accion(self._etiquetas),
                                         tooltip="Imprimir etiquetas con código de barras y precio")),
                    z("nuevo", boton("Nuevo producto", ft.Icons.ADD, accion(self.editar, None), "primario"))]
        self.control = ft.Container(ft.Column([
            estilo.encabezado("Productos", self.subtitulo, acciones),
            z("filtros", ft.Row([self.buscar, self.categoria, self.filtro], spacing=10)),
            z("tabla", self.tabla.control),
        ], spacing=16, expand=True), padding=ft.Padding.symmetric(horizontal=28, vertical=24), expand=True)

    def al_mostrar(self):
        self.refrescar()

    def refrescar(self):
        self.lista = self.db.productos()
        self.imagenes = {}
        categorias = self.db.categorias()
        self.categoria.options = [ft.DropdownOption(key="", text="Todas las categorías")] + [
            ft.DropdownOption(key=str(c["id"]), text=c["nombre"]) for c in categorias]
        if self.categoria.value not in {o.key for o in self.categoria.options}:
            self.categoria.value = ""
        activos = [p for p in self.lista if p["activo"]]
        bajos = sum(1 for p in activos if p["tipo"] == "producto" and (p["stock"] <= EPS or (
            p["stock_min"] and p["stock"] <= p["stock_min"])))
        valor = sum(max(0, p["stock"]) * p["costo"] for p in activos if p["tipo"] == "producto")
        self.subtitulo.value = (plural(len(activos), "producto activo", "productos activos") +
                                (f" · {bajos} con stock bajo o agotado" if bajos else "") +
                                (f" · inventario a costo {self.app.dinero(valor)}" if self.ver_costos else ""))
        actualizar(self.categoria, self.subtitulo)
        self.pintar()

    def pintar(self):
        texto_ = self.buscar.value or ""
        categoria = self.categoria.value or ""
        filtro = self.filtro.selected[0]
        self.filtrados = []
        for p in self.lista:
            if filtro != "todos" and (filtro == "inactivos") == bool(p["activo"]):
                continue
            if filtro == "bajo" and not (p["tipo"] == "producto" and p["stock"] > EPS and p["stock_min"] and
                                         p["stock"] <= p["stock_min"]):
                continue
            if filtro == "agotados" and not (p["tipo"] == "producto" and p["stock"] <= EPS):
                continue
            if categoria and str(p["categoria_id"]) != categoria:
                continue
            if texto_ and not coincide(texto_, p["nombre"], p["codigo"], p["barras"], p["marca"], p["ubicacion"]):
                continue
            self.filtrados.append(p)
        filas = []
        for p in self.filtrados[:400]:
            if p["tiene_imagen"] and p["id"] not in self.imagenes:
                self.imagenes[p["id"]] = self.db.imagen(p["id"])
            m = margen(p["precio"], p["costo"])
            celdas = [celda_producto(p, self.imagenes.get(p["id"])),
                      ft.Row([estilo.punto(p["color"] or estilo.GRIS), celda_texto(p["categoria"])], spacing=6)
                      if p["categoria"] else celda_texto("—", secundario_=True),
                      insignia_stock(p)]
            if self.ver_costos:
                celdas.append(celda_texto(f"{p['costo']:,.2f}", secundario_=True))
            celdas.append(ft.Text(f"{p['precio']:,.2f}", size=13, weight=ft.FontWeight.W_700))
            if self.ver_costos:
                color = estilo.ROJO if m is not None and m < 0 else estilo.AMBAR if m is not None and m < 10 else None
                celdas.append(celda_texto(f"{m:.0f} %" if m is not None else "—", color=color))
            celdas.append(self._menu(p))
            filas.append((p, celdas))
        self.tabla.filas(filas)

    def _menu(self, p):
        items = [ft.PopupMenuItem(content="Editar", icon=ft.Icons.EDIT_OUTLINED, on_click=accion(self.editar, p))]
        if p["tipo"] == "producto":
            items += [ft.PopupMenuItem(content="Ajustar stock", icon=ft.Icons.TUNE,
                                       on_click=accion(dialogo_ajuste, self.app, p, self.refrescar)),
                      ft.PopupMenuItem(content="Kardex (movimientos)", icon=ft.Icons.HISTORY,
                                       on_click=accion(dialogo_kardex, self.app, p))]
        items += [ft.PopupMenuItem(content="Imprimir etiquetas", icon=ft.Icons.QR_CODE_2,
                                   on_click=accion(self._etiquetas, [p])),
                  ft.PopupMenuItem(content="Desactivar" if p["activo"] else "Activar", icon=ft.Icons.BLOCK,
                                   on_click=accion(self._alternar, p)),
                  ft.PopupMenuItem(content="Eliminar", icon=ft.Icons.DELETE_OUTLINE, on_click=accion(self._eliminar,
                                                                                                     p))]
        return ft.PopupMenuButton(icon=ft.Icons.MORE_VERT, icon_size=18, tooltip="Acciones", items=items)

    def editar(self, producto):
        FichaProducto(self.app, producto, self._guardado).abrir()

    def _guardado(self):
        self.refrescar()
        self.app.invalidar("vender", "inventario", "panel")

    def _alternar(self, p):
        self.db.cambiar_estado_producto(p["id"], not p["activo"])
        self.app.evento("producto.estado", f"{p['codigo']}: {'inactivo' if p['activo'] else 'activo'}")
        self._guardado()

    def _eliminar(self, p):
        def borrar():
            try:
                self.db.borrar_producto(p["id"])
            except NoPermitido as e:
                self.app.aviso(str(e), tipo="aviso", duracion=6000)
                return
            self.app.evento("producto.borrar", f"{p['codigo']} {p['nombre']}")
            self.app.aviso("Producto eliminado", tipo="ok")
            self._guardado()
        self.app.confirmar("¿Eliminar el producto?", f"Se borra «{p['nombre']}». Si ya tiene ventas, compras o "
                           "movimientos solo podrá desactivarse (el historial se conserva).", "Eliminar", borrar,
                           icono=ft.Icons.DELETE_OUTLINE)

    # ── Importar y exportar ──

    async def _plantilla(self):
        ruta = await self.app.guardar_como("Guardar plantilla", "plantilla_productos.xlsx", ["xlsx"])
        if ruta:
            importar.plantilla(ruta)
            self.app.aviso("Plantilla guardada", tipo="ok", accion_texto="Abrir", al_accion=lambda: abrir_con_sistema(ruta))

    async def _exportar(self):
        ruta = await self.app.guardar_como("Exportar catálogo", f"catalogo_{hoy():%Y%m%d}.xlsx", ["xlsx"])
        if ruta:
            importar.exportar_catalogo(self.db, ruta)
            self.app.evento("producto.exportar", ruta)
            self.app.aviso("Catálogo exportado", tipo="ok", accion_texto="Abrir", al_accion=lambda: abrir_con_sistema(ruta))

    async def _importar(self):
        ruta = await self.app.elegir_archivo("Importar productos", ["xlsx", "csv"])
        if not ruta:
            return
        app = self.app

        def trabajo():
            return importar.importar(self.db, importar.leer(ruta), app.usuario["usuario"])

        def listo(resultado):
            creados, actualizados, errores = resultado
            app.evento("producto.importar", f"{creados} nuevos, {actualizados} actualizados, {len(errores)} errores")
            self._guardado()
            detalle = [ft.Text(f"{creados} productos nuevos y {actualizados} actualizados.", size=13.5)]
            if errores:
                detalle.append(estilo.etiqueta(f"{len(errores)} filas con observaciones"))
                detalle.append(ft.Container(ft.Column([secundario(f"Fila {n}: {m}", 12.5) for n, m in errores[:100]],
                                                      spacing=4, scroll=ft.ScrollMode.AUTO), height=200))
            app.dialogo("Importación terminada", ft.Column(detalle, tight=True, spacing=10), [
                boton("Cerrar", on_click=accion(app.cerrar_dialogo), tipo="primario")],
                icono=ft.Icons.TASK_ALT, color_icono=estilo.VERDE, ancho=520)

        app.aviso("Importando productos…", tipo="info")
        app.en_segundo_plano(trabajo, listo, lambda e: app.aviso(f"No se pudo importar: {e}", tipo="error",
                                                                  duracion=7000))

    # ── Etiquetas ──

    def _etiquetas(self, productos=None):
        dialogo_etiquetas(self.app, productos if productos is not None else
                          [p for p in self.filtrados if p["activo"]])


# ── Ficha del producto ──

class FichaProducto:
    PESTANAS = [("general", "General", ft.Icons.INFO_OUTLINE), ("precios", "Precios", ft.Icons.SELL_OUTLINED),
                ("inventario", "Inventario", ft.Icons.WAREHOUSE_OUTLINED)]

    def __init__(self, app, producto, al_guardar):
        self.app = app
        self.db = app.db
        self.al_guardar = al_guardar
        self.producto = self.db.producto(producto["id"]) if producto else None
        p = self.producto or {}
        nuevo = not p
        moneda = app.moneda
        self.imagen = self.db.imagen(p["id"]) if p.get("tiene_imagen") else None
        self.imagen_cambiada = False
        puede_precios = app.puede("editar_precios") or nuevo

        # General
        self.codigo = campo("Código *", p.get("codigo") or self.db.siguiente_codigo(), ancho=140, max_length=30)
        self.barras = campo("Código de barras", p.get("barras") or "", expand=True, max_length=30,
                            hint_text="Escanéalo aquí", suffix=ft.Container(
                                ft.Icon(ft.Icons.AUTO_FIX_HIGH, size=17, color=ft.Colors.ON_SURFACE_VARIANT),
                                on_click=accion(self._generar_barras), tooltip="Generar un código interno (EAN-13)"))
        self.nombre = campo("Nombre *", p.get("nombre") or "", max_length=120, autofocus=nuevo,
                            on_change=con_evento(lambda e: self._pintar_imagen()))
        self.descripcion = campo("Descripción (opcional)", p.get("descripcion") or "", max_length=300)
        self.categoria = desplegable("Categoría", [], str(p["categoria_id"]) if p.get("categoria_id") else "",
                                     expand=True)
        self._opciones_categoria()
        self.marca = campo("Marca", p.get("marca") or "", expand=True, max_length=60)
        self.unidad = desplegable("Unidad de medida", [(u["codigo"], f"{u['codigo']} · {u['nombre']}")
                                                       for u in self.db.unidades()], p.get("unidad") or "UND",
                                  expand=True)
        modulos = config.modulos_activos(app.ajustes)
        tipos = [(k, v) for k, v in config.TIPOS_PRODUCTO.items()
                 if k != "modelo" or "variantes" in modulos or p.get("tipo") == "modelo"]
        self.tipo = desplegable("Tipo", tipos, p.get("tipo") or "producto", expand=True,
                                on_change=con_evento(lambda e: self._tipo_cambiado()))
        # Datos del rubro (farmacia, series, libros…) y tallas y colores
        datos_rubro = rubros.atributos(p)
        self.campos_rubro = {}
        for clave, etiqueta_, tipo_campo in config.campos_de_modulos(app.ajustes):
            valor = datos_rubro.get(clave)
            if tipo_campo == "si_no":
                self.campos_rubro[clave] = ft.Switch(label=etiqueta_, value=bool(valor))
            elif tipo_campo == "numero":
                self.campos_rubro[clave] = estilo.campo_numero(etiqueta_, valor or "", 0, expand=True)
            else:
                self.campos_rubro[clave] = campo(etiqueta_, valor or "", expand=True, max_length=80)
        self.con_variantes = "variantes" in modulos
        self.tallas = campo("Tallas", "", expand=True, max_length=120, pista="S M L XL  ·  38 39 40",
                            on_change=con_evento(lambda e: self._pintar_matriz()))
        self.colores = campo("Colores", "", expand=True, max_length=200, pista="Negro, Blanco, Azul",
                             on_change=con_evento(lambda e: self._pintar_matriz()))
        if p.get("tipo") == "modelo":
            tallas_, colores_, _ = rubros.matriz(self.db, p["id"])
            self.tallas.value, self.colores.value = " ".join(tallas_), ", ".join(c for c in colores_ if c)
        self.matriz = ft.Column(spacing=6)
        self.stock_variantes = {}
        self.aplicar_precio = ft.Switch(label="Aplicar el precio del modelo a todas sus variantes", value=False)
        self.ubicacion = campo("Ubicación", p.get("ubicacion") or "", expand=True, max_length=40,
                               hint_text="Estante, pasillo")
        self.imagen_caja = ft.Container()

        # Precios
        self.costo = estilo.campo_numero(f"Costo unitario ({moneda})", p.get("costo") or "", 4, expand=True,
                                         on_change=con_evento(lambda e: self._margen_desde_precio()),
                                         visible=app.puede("ver_costos"))
        self.precio = estilo.campo_numero(f"Precio de venta ({moneda}) *", p.get("precio") or "", 2, expand=True,
                                          on_change=con_evento(lambda e: self._margen_desde_precio()),
                                          disabled=not puede_precios)
        self.margen = estilo.campo_numero("Margen (%)", None, 2, ancho=130, negativo=True,
                                          on_change=con_evento(lambda e: self._precio_desde_margen()),
                                          visible=app.puede("ver_costos"), disabled=not puede_precios)
        self.precio_mayor = estilo.campo_numero(f"Precio por mayor ({moneda})", p.get("precio_mayor") or "", 2,
                                                expand=True, disabled=not puede_precios)
        self.cantidad_mayor = estilo.campo_numero("Desde (cantidad)", p.get("cantidad_mayor") or "", 3, expand=True,
                                                  disabled=not puede_precios)
        pct = float(app.ajustes.get("impuesto_pct") or 0)
        self.impuesto = desplegable(f"Afectación al {app.ajustes.get('impuesto_nombre') or 'impuesto'}",
                                    list(config.IMPUESTOS.items()), p.get("impuesto") or "gravado", expand=True,
                                    visible=pct > 0)
        self.codigo_sunat = campo("Código de producto SUNAT", p.get("codigo_sunat") or "", expand=True, max_length=8,
                                  input_filter=ft.NumbersOnlyInputFilter(),
                                  pista=app.ajustes.get("sunat_codigo_producto") or "8 dígitos (opcional)",
                                  tooltip="Catálogo 25 de SUNAT (UNSPSC). Vacío = el código por defecto de Ajustes")
        self.icbper = ft.Switch(label=f"Es bolsa de plástico: cobra ICBPER ({app.moneda} "
                                      f"{float(app.ajustes.get('icbper_monto') or 0):.2f} por bolsa)",
                                value=bool(p.get("icbper")))
        self.presentaciones = [dict(x) for x in self.db.presentaciones(p["id"])] if p else []
        self.lista_presentaciones = ft.Column(spacing=8)
        self.ultimo_costo = secundario("", 12)

        # Inventario
        self.stock_min = estilo.campo_numero("Stock mínimo (alerta)", p.get("stock_min") or "", 3, expand=True)
        self.stock_max = estilo.campo_numero("Stock máximo (para reponer)", p.get("stock_max") or "", 3, expand=True)
        usar_lotes = bool(app.ajustes.get("usar_lotes")) or bool(p.get("lotes"))
        self.lotes = ft.Switch(label="Controlar lotes y fechas de vencimiento", value=bool(p.get("lotes")),
                               visible=usar_lotes, disabled=bool(p.get("lotes")) and bool(self.db.lotes(p["id"]))
                               if p else False, on_change=con_evento(lambda e: self._mostrar_pestana()))
        almacenes = self.db.almacenes(activos=True)
        self.almacen_inicial = desplegable("Almacén", [(a["id"], a["nombre"]) for a in almacenes], "1", expand=True,
                                           visible=len(almacenes) > 1)
        self.stock_inicial = estilo.campo_numero("Stock inicial", None, 3, expand=True)
        self.lote_inicial = campo("Lote", "", expand=True, max_length=30)
        self.vence_inicial = estilo.SelectorFecha(lambda: app.page, None, etiqueta_="Vence", ancho=160, opcional=True)

        # Restaurante: dónde se prepara y la receta (insumos que descuenta cada plato)
        self.con_restaurante = "restaurante" in config.modulos_activos(app.ajustes)
        self.area = desplegable("Se prepara en", list(config.AREAS_PREPARACION.items()),
                                p.get("area") if p else ("cocina" if self.con_restaurante else ""), expand=True,
                                visible=self.con_restaurante)
        self.receta = [dict(r) for r in restaurante.receta(self.db, p["id"])] if p else []
        self.lista_receta = ft.Column(spacing=6)
        self.costo_receta = ft.Text("", size=13, weight=ft.FontWeight.W_600)
        self.pestanas = self.PESTANAS + ([("receta", "Receta", ft.Icons.MENU_BOOK_OUTLINED)]
                                         if self.con_restaurante else []) + \
            ([("tallas", "Tallas y colores", ft.Icons.CHECKROOM)] if self.con_variantes else [])

        self.error = ft.Text("", color=estilo.ROJO, size=12.5, visible=False)
        self.pestana = "general"
        self.selector = ft.SegmentedButton(
            segments=[ft.Segment(value=k, label=ft.Text(t, size=12.5), icon=ft.Icon(i, size=16))
                      for k, t, i in self.pestanas],
            selected=[self.pestana], show_selected_icon=False, on_change=con_evento(self._cambiar_pestana),
            style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=8)))
        self.cuerpo = ft.Container(height=360)
        self._margen_desde_precio(actualizar_=False)
        self._pintar_imagen()
        if p:
            ultimo = compras.ultimo_costo(self.db, p["id"])
            if ultimo:
                self.ultimo_costo.value = (f"Última compra: {moneda} {ultimo['costo']:,.2f} por {ultimo['unidad']} el "
                                           f"{fecha_desde(ultimo['fecha']):%d/%m/%Y}")

    # ── Pestañas ──

    def _paneles(self):
        p = self.producto
        nuevo = p is None
        servicio = self.tipo.value == "servicio"
        general = ft.Row([
            ft.Column([
                ft.Row([self.codigo, self.barras], spacing=10), self.nombre, self.descripcion,
                ft.Row([ft.Row([self.categoria, estilo.boton_icono(ft.Icons.ADD_CIRCLE_OUTLINE, "Nueva categoría",
                                                                   accion(self._nueva_categoria), 22,
                                                                   Marca.acento_claro)], spacing=2, expand=True),
                        self.marca], spacing=10),
                ft.Row([self.unidad, self.tipo, self.ubicacion], spacing=10),
                *([self.area] if self.con_restaurante else []),
                *self._bloque_rubro(),
            ], spacing=12, expand=True, horizontal_alignment=ft.CrossAxisAlignment.STRETCH),
            ft.Column([self.imagen_caja,
                       boton("Imagen…", ft.Icons.ADD_PHOTO_ALTERNATE_OUTLINED, tarea(self._elegir_imagen), "fantasma",
                             alto=32),
                       boton("Quitar", on_click=accion(self._quitar_imagen), tipo="fantasma", alto=30)],
                      horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=4, width=130),
        ], spacing=16, vertical_alignment=ft.CrossAxisAlignment.START)
        nota_costo = None
        if self.app.puede("ver_costos") and p and p["stock"] > EPS:
            nota_costo = secundario("El costo es el promedio ponderado del kardex: cambia solo con las compras y "
                                    "las entradas con costo.", 11.5)
            self.costo.disabled = True
        precios = ft.Column([
            ft.Row([self.costo, self.precio, self.margen], spacing=10),
            *(c for c in (nota_costo, self.ultimo_costo if self.ultimo_costo.value else None) if c),
            ft.Row([self.precio_mayor, self.cantidad_mayor, self.impuesto], spacing=10),
            ft.Row([self.codigo_sunat, ft.Container(self.icbper, expand=2)], spacing=10,
                   vertical_alignment=ft.CrossAxisAlignment.CENTER),
            ft.Row([estilo.etiqueta("Presentaciones (otras formas de vender)"), ft.Container(expand=True),
                    boton("Agregar", ft.Icons.ADD, accion(self._agregar_presentacion), "fantasma", alto=30)]),
            self.lista_presentaciones,
        ], spacing=12, scroll=ft.ScrollMode.AUTO, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
        self._pintar_presentaciones(actualizar_=False)
        controles_inventario = []
        if servicio:
            controles_inventario.append(estilo.aviso_caja("Los servicios no controlan stock: se venden sin límite y no "
                                                          "aparecen en el inventario.", estilo.CIAN))
        else:
            controles_inventario += [ft.Row([self.stock_min, self.stock_max], spacing=10), self.lotes]
            if nuevo:
                fila = [self.almacen_inicial, self.stock_inicial]
                controles_inventario += [estilo.etiqueta("Stock con el que empiezas"), ft.Row(fila, spacing=10)]
                if self.lotes.value:
                    controles_inventario.append(ft.Row([self.lote_inicial, self.vence_inicial.control], spacing=10))
                controles_inventario.append(secundario("El stock inicial entra al kardex con el costo indicado. Las "
                                                       "siguientes entradas se registran en Compras.", 11.5))
            else:
                stock = self.db.stock_por_almacen(p["id"])
                controles_inventario.append(estilo.etiqueta("Stock actual"))
                for s in stock:
                    controles_inventario.append(ft.Row([ft.Icon(ft.Icons.WAREHOUSE_OUTLINED, size=16,
                                                                color=ft.Colors.ON_SURFACE_VARIANT),
                                                        ft.Text(s["nombre"], size=13, expand=True),
                                                        ft.Text(f"{cantidad(s['cantidad'])} {p['unidad']}", size=13,
                                                                weight=ft.FontWeight.W_700)]))
                lotes = self.db.lotes(p["id"]) if p["lotes"] else []
                for l in lotes[:6]:
                    controles_inventario.append(secundario(
                        f"Lote {l['lote']} · {l['almacen']} · {cantidad(l['cantidad'])} · vence "
                        f"{fecha_desde(l['vence']):%d/%m/%Y}" if l["vence"] else f"Lote {l['lote']} · "
                        f"{cantidad(l['cantidad'])}", 12))
                controles_inventario.append(ft.Row([
                    boton("Ajustar stock", ft.Icons.TUNE, accion(self._ajustar)),
                    boton("Ver kardex", ft.Icons.HISTORY, accion(dialogo_kardex, self.app, p))], spacing=8))
        paneles = {"general": general, "precios": precios,
                   "inventario": ft.Column(controles_inventario, spacing=12, scroll=ft.ScrollMode.AUTO,
                                           horizontal_alignment=ft.CrossAxisAlignment.STRETCH)}
        if self.con_restaurante:
            from .componentes import SelectorProducto
            buscador = SelectorProducto(self.app, self._agregar_insumo, pista="Agregar insumo (arroz, carne, aceite…)",
                                        reenfocar=False)
            self._pintar_receta(actualizar_=False)
            paneles["receta"] = ft.Column([
                secundario("Lo que lleva una porción. Al vender el plato, estos insumos salen del inventario y su "
                           "costo es el costo del plato (la utilidad sale real).", 12),
                buscador.control, self.lista_receta, self.costo_receta,
            ], spacing=10, scroll=ft.ScrollMode.AUTO, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
        if self.con_variantes:
            self._pintar_matriz(actualizar_=False)
            paneles["tallas"] = ft.Column([
                secundario("Para ropa y calzado: el modelo agrupa sus tallas y colores. Cada combinación es un "
                           "producto con su stock y su código de barras (imprime sus etiquetas en Productos).", 12),
                self.tallas,
                ft.Row([estilo.chip(n, False, accion(self._tallas_sugeridas, t))
                        for n, t in config.TALLAS_SUGERIDAS.items()], wrap=True, spacing=6, run_spacing=6),
                self.colores,
                ft.Row([estilo.chip(c, False, accion(self._agregar_color, c)) for c in config.COLORES_SUGERIDOS],
                       wrap=True, spacing=6, run_spacing=6),
                self.matriz, self.aplicar_precio,
            ], spacing=10, scroll=ft.ScrollMode.AUTO, horizontal_alignment=ft.CrossAxisAlignment.STRETCH) \
                if self.tipo.value == "modelo" else ft.Column([estilo.aviso_caja(
                    "Para crear tallas y colores, elige en General el tipo «Modelo con tallas y colores».",
                    estilo.AZUL, ft.Icons.CHECKROOM)])
        return paneles

    # ── Datos del rubro y tallas ──

    def _bloque_rubro(self):
        controles = []
        p = self.producto or {}
        if p.get("modelo_id"):
            modelo = self.db.producto(p["modelo_id"])
            controles.append(estilo.aviso_caja(
                f"Variante de «{modelo['nombre'] if modelo else '—'}» · talla {p['talla'] or '—'} · "
                f"color {p['color'] or '—'}", estilo.VIOLETA, ft.Icons.CHECKROOM, 12))
        if self.campos_rubro:
            campos_ = list(self.campos_rubro.values())
            textos = [c for c in campos_ if not isinstance(c, ft.Switch)]
            interruptores = [c for c in campos_ if isinstance(c, ft.Switch)]
            controles.append(estilo.etiqueta("Datos del rubro"))
            for n in range(0, len(textos), 2):
                controles.append(ft.Row(textos[n:n + 2], spacing=10))
            controles += interruptores
        return controles

    def _atributos(self):
        datos = rubros.atributos(self.producto or {})
        for clave, control in self.campos_rubro.items():
            if isinstance(control, ft.Switch):
                datos[clave] = bool(control.value)
            elif clave == "garantia_meses":
                datos[clave] = int(numero(control.value, 0) or 0)
            else:
                datos[clave] = (control.value or "").strip()
        return json.dumps({k: v for k, v in datos.items() if v not in ("", None)}, ensure_ascii=False)

    def _tallas_sugeridas(self, texto_):
        self.tallas.value = texto_
        actualizar(self.tallas)
        self._pintar_matriz()

    def _agregar_color(self, color):
        actuales = [c.strip() for c in (self.colores.value or "").split(",") if c.strip()]
        if color not in actuales:
            actuales.append(color)
        self.colores.value = ", ".join(actuales)
        actualizar(self.colores)
        self._pintar_matriz()

    def _pintar_matriz(self, actualizar_=True):
        """Vista previa de talla × color: el stock de las que existen y el stock inicial de las nuevas."""
        tallas = rubros._lista(self.tallas.value) or ["Única"]
        colores = rubros._lista((self.colores.value or "").replace(",", " , ").split(",")) if self.colores.value \
            else [""]
        colores = [c.strip() for c in colores if c.strip()] or [""]
        existentes = rubros.matriz(self.db, self.producto["id"])[2] if self.producto else {}
        filas = [ft.Row([ft.Container(width=110)] + [ft.Container(ft.Text(t, size=12.5, weight=ft.FontWeight.W_700),
                                                                  width=70, alignment=ft.Alignment.CENTER)
                                                     for t in tallas], spacing=6)]
        for color in colores:
            fila = [ft.Container(ft.Text(color or "Sin color", size=12.5, weight=ft.FontWeight.W_600), width=110)]
            for talla in tallas:
                actual = existentes.get((talla, color))
                if actual:
                    fila.append(ft.Container(ft.Text(cantidad(actual["stock"]), size=13, weight=ft.FontWeight.W_700),
                                             width=70, height=40, alignment=ft.Alignment.CENTER, border_radius=8,
                                             bgcolor=estilo.suave(estilo.VERDE, 0.10), tooltip="Ya existe (stock)"))
                    continue
                clave = (talla, color)
                campo_ = self.stock_variantes.get(clave) or estilo.campo_numero(None, None, 0, ancho=70,
                                                                               hint_text="0")
                self.stock_variantes[clave] = campo_
                fila.append(campo_)
            filas.append(ft.Row(fila, spacing=6))
        nuevas = sum(1 for c in colores for t in tallas if (t, c) not in existentes)
        self.matriz.controls = [estilo.etiqueta(f"Stock inicial de las nuevas ({nuevas})" if nuevas else
                                                "Todas las combinaciones ya existen"),
                                ft.Column(filas, spacing=6, scroll=ft.ScrollMode.AUTO)]
        if actualizar_:
            actualizar(self.matriz)

    def _agregar_insumo(self, insumo):
        if self.producto and insumo["id"] == self.producto["id"]:
            self.app.aviso("Un plato no puede ser insumo de sí mismo", tipo="aviso")
            return
        if any(r["insumo_id"] == insumo["id"] for r in self.receta):
            return
        self.receta.append({"insumo_id": insumo["id"], "nombre": insumo["nombre"], "unidad": insumo["unidad"],
                            "costo": insumo["costo"], "cantidad": 1.0 if insumo["unidad"] == "UND" else 0.1})
        self._pintar_receta()

    def _pintar_receta(self, actualizar_=True):
        moneda = self.app.moneda
        ver_costos = self.app.puede("ver_costos")
        filas = []
        for r in self.receta:
            cantidad_ = estilo.campo_numero(None, r["cantidad"], 3, ancho=110, suffix=ft.Text(r["unidad"], size=11))

            def cambio(e, r=r):
                r["cantidad"] = numero(e.control.value, 0) or 0
                self._pintar_costo_receta()
            cantidad_.on_change = con_evento(cambio)
            filas.append(ft.Row([
                ft.Icon(ft.Icons.EGG_OUTLINED, size=18, color=ft.Colors.ON_SURFACE_VARIANT),
                ft.Text(r["nombre"], size=13, expand=True), cantidad_,
                secundario(f"{moneda} {r['costo'] * r['cantidad']:,.2f}" if ver_costos else "", 12),
                estilo.boton_icono(ft.Icons.CLOSE, "Quitar", accion(self._quitar_insumo, r), 16)], spacing=8))
        self.lista_receta.controls = filas or [secundario("Sin receta: el plato no descuenta insumos.", 12)]
        self._pintar_costo_receta(actualizar_)
        if actualizar_:
            actualizar(self.lista_receta)

    def _pintar_costo_receta(self, actualizar_=True):
        if not self.receta or not self.app.puede("ver_costos"):
            self.costo_receta.value = ""
        else:
            costo = sum(r["costo"] * float(r["cantidad"] or 0) for r in self.receta)
            precio = numero(self.precio.value, 0) or 0
            self.costo_receta.value = (f"Costo de la porción: {self.app.moneda} {costo:,.2f}" +
                                       (f" · margen {(precio - costo) / precio * 100:.0f} % sobre el precio"
                                        if precio else ""))
        if actualizar_:
            actualizar(self.costo_receta)

    def _quitar_insumo(self, r):
        self.receta.remove(r)
        self._pintar_receta()

    def _cambiar_pestana(self, e):
        self.pestana = e.control.selected[0]
        self._mostrar_pestana()

    def _mostrar_pestana(self):
        self.selector.selected = [self.pestana]
        self.cuerpo.content = self._paneles()[self.pestana]
        actualizar(self.selector, self.cuerpo)

    def _tipo_cambiado(self):
        if self.tipo.value == "servicio":
            self.lotes.value = False
        self._mostrar_pestana()

    # ── Campos ──

    def _opciones_categoria(self):
        self.categoria.options = [ft.DropdownOption(key="", text="Sin categoría")] + [
            ft.DropdownOption(key=str(c["id"]), text=c["nombre"]) for c in self.db.categorias()]

    def _nueva_categoria(self):
        dialogo_categoria(self.app, None, self._categoria_creada)

    def _categoria_creada(self, categoria_id):
        self._opciones_categoria()
        self.categoria.value = str(categoria_id)
        actualizar(self.categoria)

    def _generar_barras(self):
        siguiente = (self.db._valor("SELECT MAX(id) FROM productos") or 0) + 1
        numero_ = self.producto["id"] if self.producto else siguiente
        codigo = codigos.interno(numero_)
        while self.db.barras_en_uso(codigo, self.producto["id"] if self.producto else None):
            numero_ += 100000
            codigo = codigos.interno(numero_)
        self.barras.value = codigo
        actualizar(self.barras)

    def _margen_desde_precio(self, actualizar_=True):
        costo, precio = numero(self.costo.value, 0) or 0, numero(self.precio.value, 0) or 0
        m = margen(precio, costo)
        self.margen.value = f"{m:.1f}" if m is not None and costo else ""
        if actualizar_:
            actualizar(self.margen)

    def _precio_desde_margen(self):
        costo, m = numero(self.costo.value, 0) or 0, numero(self.margen.value, None)
        if costo and m is not None and m < 100:
            self.precio.value = f"{redondear(costo / (1 - m / 100), 2):.2f}"
            actualizar(self.precio)

    def _pintar_imagen(self):
        self.imagen_caja.content = estilo.miniatura(self.nombre.value or "?", self.imagen,
                                                    (self.producto or {}).get("color") or Marca.primario, 110)
        actualizar(self.imagen_caja)

    async def _elegir_imagen(self):
        ruta = await self.app.elegir_archivo("Imagen del producto", ["jpg", "jpeg", "png", "webp", "bmp"])
        if not ruta:
            return
        try:
            self.imagen, self.imagen_cambiada = preparar_imagen(ruta), True
        except Exception as e:
            self.app.aviso(f"No se pudo leer la imagen: {e}", tipo="error")
            return
        self._pintar_imagen()

    def _quitar_imagen(self):
        self.imagen, self.imagen_cambiada = None, True
        self._pintar_imagen()

    def _pintar_presentaciones(self, actualizar_=True):
        filas = []
        for n, pr in enumerate(self.presentaciones):
            nombre = campo("Nombre", pr.get("nombre", ""), expand=True, max_length=40, hint_text="Caja x 12")
            factor = estilo.campo_numero("Contiene", pr.get("factor") or "", 3, ancho=110,
                                         suffix=self.unidad.value or "UND")
            precio = estilo.campo_numero(f"Precio ({self.app.moneda})", pr.get("precio") or "", 2, ancho=130)
            barras = campo("Código de barras", pr.get("barras", ""), ancho=170, max_length=30)
            for control, clave in ((nombre, "nombre"), (factor, "factor"), (precio, "precio"), (barras, "barras")):
                control.on_change = con_evento(lambda e, i=n, k=clave: self.presentaciones[i].__setitem__(
                    k, e.control.value))
            filas.append(ft.Row([nombre, factor, precio, barras,
                                 estilo.boton_icono(ft.Icons.DELETE_OUTLINE, "Quitar",
                                                    accion(self._quitar_presentacion, n), 18)], spacing=8))
        self.lista_presentaciones.controls = filas or [secundario(
            "Ej.: «Caja x 12» con su propio precio y código de barras. Al venderla se descuentan 12 unidades.", 12)]
        if actualizar_:
            actualizar(self.lista_presentaciones)

    def _agregar_presentacion(self):
        self.presentaciones.append({"nombre": "", "factor": "", "precio": "", "barras": ""})
        self._pintar_presentaciones()

    def _quitar_presentacion(self, indice):
        self.presentaciones.pop(indice)
        self._pintar_presentaciones()

    # ── Guardar ──

    def abrir(self):
        app = self.app
        nuevo = self.producto is None
        self._mostrar_pestana()
        acciones = [boton("Cancelar", on_click=accion(app.cerrar_dialogo), tipo="fantasma"),
                    boton("Guardar", ft.Icons.CHECK, tarea(self._guardar), "primario")]
        if not nuevo:
            acciones.insert(0, boton("Etiquetas", ft.Icons.QR_CODE_2, accion(self._etiquetas)))
        app.dialogo("Nuevo producto" if nuevo else "Editar producto",
                    ft.Column([self.selector, self.cuerpo, self.error], spacing=14, tight=True), acciones, ancho=820,
                    icono=ft.Icons.INVENTORY_2_OUTLINED)

    def _etiquetas(self):
        self.app.cerrar_dialogo()
        dialogo_etiquetas(self.app, [self.producto])

    def _ajustar(self):
        self.app.cerrar_dialogo()
        dialogo_ajuste(self.app, self.producto, self.al_guardar)

    def _error(self, texto_, pestana=None):
        self.error.value, self.error.visible = texto_, True
        if pestana and pestana != self.pestana:
            self.pestana = pestana
            self._mostrar_pestana()
        actualizar(self.error)

    async def _guardar(self):
        db, app = self.db, self.app
        p = self.producto
        codigo = (self.codigo.value or "").strip()
        nombre = " ".join((self.nombre.value or "").split())
        barras = (self.barras.value or "").strip()
        precio = numero(self.precio.value, None)
        costo = numero(self.costo.value, 0) or 0
        if not codigo or len(nombre) < 2:
            return self._error("Completa el código y el nombre", "general")
        if not db.codigo_libre(codigo, p["id"] if p else None):
            return self._error("Ya existe un producto con ese código", "general")
        if barras and (otro := db.barras_en_uso(barras, p["id"] if p else None)):
            return self._error(f"Ese código de barras ya lo usa «{otro}»", "general")
        if precio is None or precio < 0:
            return self._error("Escribe el precio de venta", "precios")
        presentaciones = []
        for pr in self.presentaciones:
            if not str(pr.get("nombre") or "").strip() and not pr.get("factor"):
                continue
            factor = numero(pr.get("factor"), 0) or 0
            if not str(pr.get("nombre") or "").strip() or factor <= 0:
                return self._error("Cada presentación necesita nombre y cuántas unidades contiene", "precios")
            pr_barras = str(pr.get("barras") or "").strip()
            if pr_barras and (pr_barras == barras or db.barras_en_uso(pr_barras, p["id"] if p else None)):
                return self._error(f"El código {pr_barras} de una presentación ya está en uso", "precios")
            presentaciones.append({"nombre": str(pr["nombre"]).strip(), "factor": factor,
                                   "precio": numero(pr.get("precio"), 0) or 0, "barras": pr_barras})
        servicio = self.tipo.value == "servicio"
        datos = {"codigo": codigo, "barras": barras, "nombre": nombre,
                 "descripcion": (self.descripcion.value or "").strip(),
                 "categoria_id": int(self.categoria.value) if self.categoria.value else None,
                 "marca_id": db.marca_id(self.marca.value), "unidad": self.unidad.value or "UND",
                 "tipo": self.tipo.value or "producto", "precio": precio,
                 "precio_mayor": numero(self.precio_mayor.value, 0) or 0,
                 "cantidad_mayor": numero(self.cantidad_mayor.value, 0) or 0,
                 "impuesto": self.impuesto.value or "gravado", "stock_min": numero(self.stock_min.value, 0) or 0,
                 "stock_max": numero(self.stock_max.value, 0) or 0, "ubicacion": (self.ubicacion.value or "").strip(),
                 "lotes": 1 if self.lotes.value and not servicio else 0,
                 "codigo_sunat": (self.codigo_sunat.value or "").strip(), "icbper": 1 if self.icbper.value else 0,
                 "area": (self.area.value or "") if self.con_restaurante else (p or {}).get("area", ""),
                 "atributos": self._atributos()}
        if datos["codigo_sunat"] and len(datos["codigo_sunat"]) != 8:
            return self._error("El código de producto SUNAT tiene 8 dígitos", "precios")
        if datos["precio_mayor"] and not datos["cantidad_mayor"]:
            return self._error("Indica desde qué cantidad rige el precio por mayor", "precios")
        try:
            if p:
                if not app.puede("editar_precios"):
                    for clave in ("precio", "precio_mayor", "cantidad_mayor"):
                        datos.pop(clave)
                db.actualizar_producto(p["id"], datos)
                db.guardar_presentaciones(p["id"], presentaciones)
                if app.puede("ver_costos") and p["stock"] <= EPS and abs(costo - p["costo"]) > 1e-9:
                    db.fijar_costo(p["id"], costo)
                producto_id = p["id"]
            else:
                inicial = numero(self.stock_inicial.value, 0) or 0
                if inicial and self.lotes.value and not (self.lote_inicial.value or "").strip():
                    return self._error("Indica el lote del stock inicial", "inventario")
                stock = [{"almacen_id": int(self.almacen_inicial.value or 1), "cantidad": inicial,
                          "lote": (self.lote_inicial.value or "").strip(), "vence": self.vence_inicial.valor}] \
                    if inicial > 0 and not servicio else None
                producto_id = inventario.crear_producto(db, datos, costo, stock, app.usuario["usuario"],
                                                        presentaciones, self.imagen if self.imagen_cambiada else None)
        except (DatoDuplicado, ValueError) as e:
            return self._error(str(e))
        if self.imagen_cambiada and p:
            db.fijar_imagen(producto_id, self.imagen)
        if self.con_restaurante:
            try:
                restaurante.guardar_receta(db, producto_id, [r for r in self.receta if float(r["cantidad"] or 0) > 0])
            except ValueError as e:
                return self._error(str(e), "receta")
        if self.con_variantes and datos["tipo"] == "modelo" and (self.tallas.value or "").strip():
            colores = [c.strip() for c in (self.colores.value or "").split(",") if c.strip()]
            stock = {k: numero(c.value, 0) or 0 for k, c in self.stock_variantes.items()}
            nuevas = rubros.crear_variantes(db, producto_id, self.tallas.value, colores, stock, app.usuario["usuario"])
            if self.aplicar_precio.value:
                rubros.aplicar_precio(db, producto_id, datos["precio"], datos.get("precio_mayor"))
            if nuevas:
                app.aviso(f"Se crearon {len(nuevas)} tallas y colores con su código de barras", tipo="ok")
        app.evento("producto.editar" if p else "producto.crear", f"{codigo} {nombre}")
        app.cerrar_dialogo()
        app.aviso("Producto guardado", tipo="ok")
        self.al_guardar()


def dialogo_categoria(app, categoria, al_guardar):
    nombre = campo("Nombre *", (categoria or {}).get("nombre") or "", autofocus=True, max_length=60)
    colores = ft.Row(wrap=True, spacing=6)
    elegido = {"color": (categoria or {}).get("color") or config.COLORES_CATEGORIA[
        len(app.db.categorias()) % len(config.COLORES_CATEGORIA)]}

    def pintar():
        colores.controls = [ft.Container(width=28, height=28, border_radius=14, bgcolor=c, on_click=accion(elegir, c),
                                         border=ft.Border.all(3, ft.Colors.ON_SURFACE) if c == elegido["color"]
                                         else None) for c in config.COLORES_CATEGORIA]
        actualizar(colores)

    def elegir(color):
        elegido["color"] = color
        pintar()

    async def guardar(_=None):
        try:
            categoria_id = app.db.guardar_categoria(nombre.value, elegido["color"],
                                                    categoria["id"] if categoria else None)
        except ValueError as e:
            nombre.error = str(e)
            actualizar(nombre)
            return
        app.evento("categoria.guardar", nombre.value)
        app.cerrar_dialogo()
        al_guardar(categoria_id)

    nombre.on_submit = tarea(guardar)
    pintar()
    app.dialogo("Categoría", ft.Column([nombre, estilo.etiqueta("Color"), colores], tight=True, spacing=12), [
        boton("Cancelar", on_click=accion(app.cerrar_dialogo), tipo="fantasma"),
        boton("Guardar", ft.Icons.CHECK, tarea(guardar), "primario")], ancho=400, icono=ft.Icons.CATEGORY_OUTLINED)


# ── Kardex, ajuste y etiquetas (también se usan desde Inventario) ──

def dialogo_kardex(app, producto):
    db = app.db
    p = db.producto(producto["id"])
    movimientos = inventario.kardex(db, p["id"], limite=300)
    ver_costos = app.puede("ver_costos")
    filas = []
    for m in reversed(movimientos):
        nombre = config.MOVIMIENTOS.get(m["tipo"], (m["tipo"],))[0]
        entrada = m["cantidad"] > 0
        celdas = [secundario(fh_corta(m["fecha"]), 11.5, width=104),
                  ft.Column([ft.Text(nombre, size=12.5, weight=ft.FontWeight.W_600),
                             secundario(" · ".join(x for x in (m["documento"], m["almacen"],
                                                               f"lote {m['lote']}" if m["lote"] else "",
                                                               m["detalle"], m["usuario"]) if x), 11, max_lines=1)],
                            spacing=0, expand=True, tight=True),
                  ft.Text(f"{'+' if entrada else ''}{cantidad(m['cantidad'])}", size=13, width=70,
                          text_align=ft.TextAlign.RIGHT, weight=ft.FontWeight.W_700,
                          color=estilo.VERDE if entrada else estilo.ROJO),
                  ft.Text(cantidad(m["saldo_total"]), size=13, width=64, text_align=ft.TextAlign.RIGHT)]
        if ver_costos:
            celdas.append(ft.Text(f"{m['costo']:,.2f}", size=12.5, width=70, text_align=ft.TextAlign.RIGHT,
                                  color=ft.Colors.ON_SURFACE_VARIANT))
        filas.append(ft.Container(ft.Row(celdas, spacing=8), padding=ft.Padding.symmetric(vertical=5),
                                  border=ft.Border(bottom=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT))))
    cabecera = [secundario("Fecha", 11.5, width=104), secundario("Movimiento", 11.5, expand=True),
                secundario("Cantidad", 11.5, width=70, text_align=ft.TextAlign.RIGHT),
                secundario("Saldo", 11.5, width=64, text_align=ft.TextAlign.RIGHT)]
    if ver_costos:
        cabecera.append(secundario("Costo", 11.5, width=70, text_align=ft.TextAlign.RIGHT))
    kpis = [estilo.kpi("Stock total", f"{cantidad(p['stock'])} {p['unidad']}", ft.Icons.INVENTORY_2_OUTLINED,
                       Marca.primario)]
    if ver_costos:
        kpis += [estilo.kpi("Costo promedio", app.dinero(p["costo"]), ft.Icons.PRICE_CHANGE_OUTLINED, estilo.AZUL),
                 estilo.kpi("Valor a costo", app.dinero(max(0, p["stock"]) * p["costo"]), ft.Icons.SAVINGS_OUTLINED,
                            estilo.VERDE)]

    async def exportar_excel():
        ruta = await app.guardar_como("Exportar kardex", f"kardex_{p['codigo']}.xlsx", ["xlsx"])
        if not ruta:
            return
        primera = fecha_desde(movimientos[0]["fecha"]) if movimientos else hoy()
        reporte = reportes.generar(db, "kardex", primera, hoy(), producto_id=p["id"])
        exportar.exportar(reporte, "xlsx", ruta, app.ajustes, app.logo(), app.usuario["usuario"])
        app.aviso("Kardex exportado", tipo="ok", accion_texto="Abrir", al_accion=lambda: abrir_con_sistema(ruta))

    app.dialogo(f"Kardex · {p['nombre']}", ft.Column([
        ft.Row(kpis, spacing=10), ft.Row(cabecera, spacing=8),
        ft.Container(ft.Column(filas or [secundario("Sin movimientos", 12.5)], spacing=0, scroll=ft.ScrollMode.AUTO),
                     height=340),
        secundario("Los 300 movimientos más recientes. Saldo: stock de todos los almacenes después del movimiento.",
                   11.5),
    ], tight=True, spacing=10), [
        boton("Exportar a Excel", ft.Icons.TABLE_VIEW_OUTLINED, tarea(exportar_excel)),
        boton("Cerrar", on_click=accion(app.cerrar_dialogo), tipo="primario")], ancho=760, icono=ft.Icons.HISTORY)


def dialogo_ajuste(app, producto=None, al_terminar=None):
    """Entrada o salida manual de stock con su motivo (merma, vencido, sobrante…)."""
    db = app.db
    almacenes = db.almacenes(activos=True)
    elegido = {"producto": db.producto(producto["id"]) if producto else None}
    almacen = desplegable("Almacén", [(a["id"], a["nombre"]) for a in almacenes], str(db.almacen_de_venta()),
                          expand=True, visible=len(almacenes) > 1, on_change=con_evento(lambda e: pintar()))
    tipo = estilo.segmentos([("salida", "Salida (−)"), ("entrada", "Entrada (+)")], "salida",
                            lambda e: pintar(), iconos={"salida": ft.Icons.REMOVE_CIRCLE_OUTLINE,
                                                        "entrada": ft.Icons.ADD_CIRCLE_OUTLINE})
    cant = estilo.campo_numero("Cantidad *", None, 3, expand=True, autofocus=producto is not None)
    motivo = desplegable("Motivo *", [], None, expand=True)
    detalle = campo("Detalle (opcional)", max_length=150)
    costo = estilo.campo_numero(f"Costo unitario ({app.moneda})", None, 4, expand=True)
    lote = campo("Lote", expand=True, max_length=30)
    lote_salida = desplegable("Lote", [], "", expand=True)
    vence = estilo.SelectorFecha(lambda: app.page, None, etiqueta_="Vence", ancho=160, opcional=True)
    info = secundario("", 12.5)
    error = ft.Text("", size=12.5, color=estilo.ROJO, visible=False)
    cuerpo = ft.Column(spacing=12, tight=True)
    selector = None
    if not producto:
        from .componentes import SelectorProducto

        def elegir(p):
            elegido["producto"] = p
            pintar()
        selector = SelectorProducto(app, elegir, autofocus=True, expand=False)

    def pintar():
        p = elegido["producto"]
        entrada = tipo.selected[0] == "entrada"
        motivos = config.MOTIVOS_AJUSTE["entrada" if entrada else "salida"]
        motivo.options = [ft.DropdownOption(key=m, text=m) for m in motivos]
        if motivo.value not in motivos:
            motivo.value = motivos[0]
        controles = [selector.control] if selector else []
        if p:
            p = elegido["producto"] = db.producto(p["id"], int(almacen.value or 1))
            info.value = (f"{p['nombre']} · stock en este almacén: {cantidad(p['stock'])} {p['unidad']}"
                          + (f" · costo promedio {app.dinero(p['costo'])}" if app.puede("ver_costos") else ""))
            if not costo.value and app.puede("ver_costos"):
                costo.value = f"{p['costo']:.2f}"
            controles += [info, ft.Row([almacen], spacing=10) if len(almacenes) > 1 else ft.Container(), tipo,
                          ft.Row([cant, motivo], spacing=10)]
            if entrada and app.puede("ver_costos"):
                controles.append(costo)
            if p["lotes"]:
                if entrada:
                    controles.append(ft.Row([lote, vence.control], spacing=10))
                else:
                    lotes = db.lotes(p["id"], int(almacen.value or 1))
                    lote_salida.options = [ft.DropdownOption(key="", text="Automático (primero lo que vence antes)")] \
                        + [ft.DropdownOption(key=l["lote"], text=f"{l['lote']} · {cantidad(l['cantidad'])} · vence "
                                             f"{fecha_desde(l['vence']):%d/%m/%Y}" if l["vence"] else l["lote"])
                           for l in lotes]
                    controles.append(lote_salida)
            controles.append(detalle)
        else:
            controles.append(secundario("Busca y elige el producto a ajustar.", 12.5))
        cuerpo.controls = controles + [error]
        actualizar(cuerpo)

    async def guardar(_=None):
        p = elegido["producto"]
        if not p:
            error.value, error.visible = "Elige un producto", True
            actualizar(error)
            return
        entrada = tipo.selected[0] == "entrada"
        valor = numero(cant.value, 0) or 0
        if valor <= 0:
            error.value, error.visible = "Escribe una cantidad mayor que cero", True
            actualizar(error)
            return
        texto_motivo = motivo.value + (f": {detalle.value.strip()}" if (detalle.value or "").strip() else "")
        try:
            inventario.ajustar(db, p["id"], int(almacen.value or 1), valor if entrada else -valor, texto_motivo,
                               app.usuario["usuario"],
                               costo=numero(costo.value, None) if entrada and app.puede("ver_costos") else None,
                               lote=(lote.value if entrada else lote_salida.value) or None,
                               vence=vence.valor if entrada else None)
        except ValueError as e:
            error.value, error.visible = str(e), True
            actualizar(error)
            return
        app.evento("inventario.ajuste", f"{p['codigo']} {'+' if entrada else '-'}{cantidad(valor)} · {texto_motivo}")
        app.cerrar_dialogo()
        app.aviso("Ajuste registrado en el kardex", tipo="ok")
        app.invalidar("vender", "productos", "inventario", "panel")
        if al_terminar:
            al_terminar()

    cant.on_submit = tarea(guardar)
    pintar()
    app.dialogo("Ajuste de stock", cuerpo, [
        boton("Cancelar", on_click=accion(app.cerrar_dialogo), tipo="fantasma"),
        boton("Registrar ajuste", ft.Icons.CHECK, tarea(guardar), "primario")], ancho=560, icono=ft.Icons.TUNE)


def dialogo_etiquetas(app, productos):
    productos = [p for p in productos if p]
    if not productos:
        app.aviso("No hay productos en la lista para imprimir etiquetas", tipo="info")
        return
    formato = desplegable("Tamaño de etiqueta", [(k, v[0]) for k, v in documentos.FORMATOS_ETIQUETA.items()],
                          "mediana")
    copias = estilo.segmentos([("una", "1 por producto"), ("stock", "Según el stock"), ("n", "Cantidad fija")], "una",
                              lambda e: actualizar(fijas.__setattr__("visible", copias.selected[0] == "n") or fijas))
    fijas = estilo.campo_numero("Copias de cada uno", 1, 0, ancho=180, visible=False)
    precio = ft.Checkbox(label="Mostrar el precio", value=True)
    nombre = ft.Checkbox(label="Mostrar el nombre del negocio", value=False)

    def generar():
        modo = copias.selected[0]
        n = int(numero(fijas.value, 1) or 1)
        items = [(p, 1 if modo == "una" else n if modo == "n" else max(0, int(round(p["stock"]))))
                 for p in productos]
        try:
            datos = documentos.etiquetas(items, app.ajustes, formato.value, bool(precio.value), bool(nombre.value))
        except ValueError as e:
            app.aviso(str(e), tipo="aviso")
            return
        app.cerrar_dialogo()
        app.abrir_pdf(datos, f"Etiquetas-{hoy():%Y%m%d}", carpeta=config.DOCUMENTOS_DIR)
        app.evento("producto.etiquetas", f"{sum(c for _, c in items)} etiquetas")

    app.dialogo("Imprimir etiquetas", ft.Column([
        secundario(f"{plural(len(productos), 'producto')}. Hoja A4 con línea de corte; los productos sin código de "
                   "barras usan su código interno. Imprime al 100 % (sin «ajustar a la página»).", 12.5),
        formato, copias, fijas, precio, nombre], tight=True, spacing=12), [
        boton("Cancelar", on_click=accion(app.cerrar_dialogo), tipo="fantasma"),
        boton("Generar PDF", ft.Icons.PRINT_OUTLINED, accion(generar), "primario")], ancho=480,
        icono=ft.Icons.QR_CODE_2)
