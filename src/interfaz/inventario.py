"""Inventario: existencias valorizadas, movimientos (kardex), lotes por vencer, tomas de inventario físico y
traslados entre almacenes."""

import flet as ft

from nucleo import config, inventario
from nucleo.basedatos import NoPermitido
from nucleo.utils import cantidad, coincide, fecha_corta, fh_corta, numero, plural

from . import estilo
from .componentes import FiltroPeriodo, SelectorProducto
from .estilo import (Marca, Tabla, accion, actualizar, boton, campo, celda_producto, celda_texto, con_evento,
                     desplegable, secundario, tarea)
from .productos import dialogo_ajuste, dialogo_kardex, insignia_stock

VISTAS = [("existencias", "Existencias"), ("movimientos", "Movimientos"), ("lotes", "Lotes y vencimientos"),
          ("conteos", "Tomas de inventario"), ("traslados", "Traslados")]
COLOR_MOVIMIENTO = {"inicial": estilo.GRIS, "compra": estilo.VERDE, "venta": estilo.AZUL,
                    "ajuste_entrada": estilo.CIAN, "ajuste_salida": estilo.AMBAR, "traslado_entrada": estilo.VIOLETA,
                    "traslado_salida": estilo.VIOLETA, "anulacion_venta": estilo.ROJO, "anulacion_compra": estilo.ROJO,
                    "conteo": "#0F766E"}


class Inventario:
    def __init__(self, app):
        self.app = app
        self.db = app.db
        self.vista = "existencias"
        self.ver_costos = app.puede("ver_costos")
        self.subtitulo = secundario("", 13)
        self.selector = estilo.segmentos(VISTAS, self.vista, self._cambiar_vista)
        self.acciones = ft.Row(spacing=8)
        self.cuerpo = ft.Container(expand=True)
        self.conteo_abierto = None
        self.zonas = {}
        self.control = ft.Container(ft.Column([
            estilo.encabezado("Inventario", self.subtitulo, [estilo.zona(self.zonas, "acciones", self.acciones)]),
            ft.Row([estilo.zona(self.zonas, "selector", self.selector)]),
            estilo.zona(self.zonas, "cuerpo", self.cuerpo),
        ], spacing=16, expand=True), padding=ft.Padding.symmetric(horizontal=28, vertical=24), expand=True)
        self._preparar_vistas()

    def _preparar_vistas(self):
        almacenes = [("", "Todos los almacenes")] + [(a["id"], a["nombre"]) for a in self.db.almacenes()]
        self.varios_almacenes = len(almacenes) > 2
        # Existencias
        self.ex_almacen = desplegable(None, almacenes, "", ancho=220, on_change=con_evento(lambda e: self._existencias()),
                                      visible=self.varios_almacenes)
        self.ex_categoria = desplegable(None, [("", "Todas las categorías")] +
                                        [(c["id"], c["nombre"]) for c in self.db.categorias()], "", ancho=220,
                                        on_change=con_evento(lambda e: self._existencias()))
        self.ex_buscar = campo(None, pista="Buscar producto", icono=ft.Icons.SEARCH, expand=True,
                               on_change=con_evento(lambda e: self._pintar_existencias()))
        self.ex_kpis = {
            "productos": estilo.kpi("Productos con stock", "—", ft.Icons.INVENTORY_2_OUTLINED, Marca.primario),
            "unidades": estilo.kpi("Unidades", "—", ft.Icons.STACKED_BAR_CHART, estilo.AZUL),
            "bajo": estilo.kpi("Bajo mínimo / agotados", "—", ft.Icons.WARNING_AMBER_ROUNDED, estilo.AMBAR),
        }
        if self.ver_costos:
            self.ex_kpis["costo"] = estilo.kpi("Valor a costo", "—", ft.Icons.SAVINGS_OUTLINED, estilo.VERDE)
            self.ex_kpis["venta"] = estilo.kpi("Valor a precio de venta", "—", ft.Icons.SELL_OUTLINED, estilo.CIAN)
        columnas = [("Producto", None), ("Categoría", 140), ("Ubicación", 100), ("Stock", 120, "centro"),
                    ("Mínimo", 80, "der")]
        if self.ver_costos:
            columnas += [("Costo prom.", 100, "der"), ("Valor a costo", 120, "der")]
        columnas.append(("Valor a precio", 120, "der"))
        self.ex_tabla = Tabla(columnas, al_tocar=lambda p: dialogo_kardex(self.app, p), alto_fila=52,
                              vacio=estilo.estado_vacio(ft.Icons.INVENTORY_2_OUTLINED, "Sin productos",
                                                        "No hay productos con control de stock."))
        self.ex_datos = []
        # Movimientos
        self.mv_periodo = FiltroPeriodo(self.app, self._movimientos, "7dias")
        self.mv_tipo = desplegable(None, [("", "Todos los movimientos")] +
                                   [(k, v[0]) for k, v in config.MOVIMIENTOS.items()], "", ancho=220,
                                   on_change=con_evento(lambda e: self._movimientos()))
        self.mv_almacen = desplegable(None, almacenes, "", ancho=200, visible=self.varios_almacenes,
                                      on_change=con_evento(lambda e: self._movimientos()))
        self.mv_buscar = campo(None, pista="Producto o documento", icono=ft.Icons.SEARCH, expand=True,
                               on_change=con_evento(lambda e: self._pintar_movimientos()))
        columnas = [("Fecha", 130), ("Producto", None), ("Movimiento", 150, "centro"), ("Documento", 130),
                    ("Almacén", 120), ("Cantidad", 90, "der"), ("Saldo", 80, "der")]
        if self.ver_costos:
            columnas.append(("Costo", 90, "der"))
        columnas.append(("Usuario", 90))
        self.mv_tabla = Tabla(columnas, alto_fila=46, vacio=estilo.estado_vacio(
            ft.Icons.HISTORY, "Sin movimientos", "No hay movimientos con estos filtros."))
        self.mv_datos = []
        # Lotes
        self.lt_dias = desplegable("Vencen en", [(30, "30 días"), (60, "60 días"), (90, "90 días"), (180, "6 meses"),
                                                 (3650, "Todos los lotes")],
                                   int(self.app.ajustes.get("dias_alerta_vencimiento") or 30), ancho=180,
                                   on_change=con_evento(lambda e: self._lotes()))
        self.lt_tabla = Tabla([("Producto", None), ("Lote", 130), ("Almacén", 140), ("Vence", 110, "centro"),
                               ("Estado", 140, "centro"), ("Cantidad", 100, "der"), ("", 44, "centro")], alto_fila=50,
                              vacio=estilo.estado_vacio(ft.Icons.EVENT_AVAILABLE_OUTLINED, "Nada por vencer",
                                                        "No hay lotes con stock que venzan en ese plazo."))
        # Conteos y traslados
        self.ct_tabla = Tabla([("N.°", 70), ("Fecha", 140), ("Almacén", None), ("Responsable", 120),
                               ("Avance", 140, "centro"), ("Diferencias", 110, "centro"), ("Estado", 110, "centro")],
                              al_tocar=self._abrir_conteo, alto_fila=48,
                              vacio=estilo.estado_vacio(ft.Icons.FACT_CHECK_OUTLINED, "Sin tomas de inventario",
                                                        "Cuenta físicamente la mercadería y el sistema ajusta las "
                                                        "diferencias en el kardex.",
                                                        [boton("Nueva toma de inventario", ft.Icons.ADD,
                                                               accion(self._nuevo_conteo), "primario")]))
        self.tr_tabla = Tabla([("Documento", 110), ("Fecha", 140), ("Origen", None), ("Destino", None),
                               ("Productos", 100, "centro"), ("Responsable", 120), ("Notas", 200)], alto_fila=46,
                              vacio=estilo.estado_vacio(ft.Icons.SWAP_HORIZ, "Sin traslados",
                                                        "Pasa mercadería de un almacén a otro sin perder el costo ni "
                                                        "los lotes."))

    # ── Navegación ──

    def al_mostrar(self):
        self._preparar_vistas()
        self.conteo_abierto = None
        self._mostrar()

    def _cambiar_vista(self, e):
        self.vista = e.control.selected[0]
        self.conteo_abierto = None
        self._mostrar()

    def _mostrar(self):
        app = self.app
        acciones = [boton("Ajuste de stock", ft.Icons.TUNE, accion(dialogo_ajuste, app, None, self._mostrar))]
        if self.varios_almacenes:
            acciones.append(boton("Traslado", ft.Icons.SWAP_HORIZ, accion(self._nuevo_traslado)))
        acciones.append(boton("Toma de inventario", ft.Icons.FACT_CHECK_OUTLINED, accion(self._nuevo_conteo),
                              "primario"))
        self.acciones.controls = acciones
        resumen = inventario.resumen_inventario(self.db)
        self.subtitulo.value = (f"{plural(resumen['productos'], 'producto')} con control de stock" +
                                (f" · {self.app.dinero(resumen['valor_costo'])} a costo" if self.ver_costos else ""))
        self.selector.selected = [self.vista]
        actualizar(self.acciones, self.subtitulo, self.selector)
        getattr(self, f"_{self.vista}")()

    # ── Existencias ──

    def _existencias(self):
        almacen = int(self.ex_almacen.value) if self.ex_almacen.value else None
        categoria = int(self.ex_categoria.value) if self.ex_categoria.value else None
        self.ex_datos = inventario.valorizado(self.db, almacen, categoria)
        con_stock = [p for p in self.ex_datos if p["stock"] > 0]
        estilo.fijar_kpi(self.ex_kpis["productos"], len(con_stock), f"de {len(self.ex_datos)} productos")
        estilo.fijar_kpi(self.ex_kpis["unidades"], cantidad(sum(p["stock"] for p in con_stock)), "En existencia")
        bajos = sum(1 for p in self.ex_datos if p["stock"] > 0 and p["stock_min"] and p["stock"] <= p["stock_min"])
        agotados = sum(1 for p in self.ex_datos if p["stock"] <= 0)
        estilo.fijar_kpi(self.ex_kpis["bajo"], f"{bajos} / {agotados}", "Reponer pronto")
        if self.ver_costos:
            estilo.fijar_kpi(self.ex_kpis["costo"], self.app.dinero(sum(p["valor_costo"] for p in self.ex_datos)),
                             "Costo promedio ponderado")
            estilo.fijar_kpi(self.ex_kpis["venta"], self.app.dinero(sum(p["valor_venta"] for p in self.ex_datos)),
                             "Si se vendiera todo")
        self.cuerpo.content = ft.Column([
            ft.Row(list(self.ex_kpis.values()), spacing=14),
            ft.Row([self.ex_buscar, self.ex_categoria, self.ex_almacen], spacing=10),
            self.ex_tabla.control], spacing=14, expand=True)
        actualizar(self.cuerpo)
        self._pintar_existencias()

    def _pintar_existencias(self):
        texto_ = self.ex_buscar.value or ""
        filas = []
        for p in self.ex_datos:
            if texto_ and not coincide(texto_, p["nombre"], p["codigo"], p["barras"], p["ubicacion"]):
                continue
            celdas = [celda_producto(p), celda_texto(p["categoria"]), celda_texto(p["ubicacion"], secundario_=True),
                      insignia_stock(p), celda_texto(cantidad(p["stock_min"]) if p["stock_min"] else "—",
                                                     secundario_=True)]
            if self.ver_costos:
                celdas += [celda_texto(f"{p['costo']:,.2f}", secundario_=True),
                           ft.Text(f"{p['valor_costo']:,.2f}", size=13, weight=ft.FontWeight.W_600)]
            celdas.append(celda_texto(f"{p['valor_venta']:,.2f}"))
            filas.append((p, celdas))
            if len(filas) >= 500:
                break
        self.ex_tabla.filas(filas)

    # ── Movimientos ──

    def _movimientos(self):
        desde, hasta = self.mv_periodo.rango
        self.mv_datos = list(reversed(inventario.kardex(
            self.db, almacen_id=int(self.mv_almacen.value) if self.mv_almacen.value else None, desde=desde,
            hasta=hasta, tipo=self.mv_tipo.value or None)))
        self.cuerpo.content = ft.Column([
            self.mv_periodo.control,
            ft.Row([self.mv_buscar, self.mv_tipo, self.mv_almacen], spacing=10),
            self.mv_tabla.control], spacing=14, expand=True)
        actualizar(self.cuerpo)
        self._pintar_movimientos()

    def _pintar_movimientos(self):
        texto_ = self.mv_buscar.value or ""
        filas = []
        for m in self.mv_datos:
            if texto_ and not coincide(texto_, m["producto"], m["codigo"], m["documento"], m["lote"], m["detalle"]):
                continue
            entrada = m["cantidad"] > 0
            celdas = [celda_texto(fh_corta(m["fecha"]), secundario_=True),
                      ft.Column([ft.Text(m["producto"], size=13, weight=ft.FontWeight.W_600, max_lines=1,
                                         overflow=ft.TextOverflow.ELLIPSIS),
                                 secundario(" · ".join(x for x in (m["codigo"], f"lote {m['lote']}" if m["lote"] else "",
                                                                   m["detalle"]) if x), 11, max_lines=1)],
                                spacing=0, tight=True),
                      estilo.insignia(config.MOVIMIENTOS.get(m["tipo"], (m["tipo"],))[0],
                                      COLOR_MOVIMIENTO.get(m["tipo"], estilo.GRIS), tam=11),
                      celda_texto(m["documento"]), celda_texto(m["almacen"], secundario_=True),
                      ft.Text(f"{'+' if entrada else ''}{cantidad(m['cantidad'])}", size=13, weight=ft.FontWeight.W_700,
                              color=estilo.VERDE if entrada else estilo.ROJO),
                      celda_texto(cantidad(m["saldo"]))]
            if self.ver_costos:
                celdas.append(celda_texto(f"{m['costo']:,.2f}", secundario_=True))
            celdas.append(celda_texto(m["usuario"], secundario_=True))
            filas.append((m, celdas))
            if len(filas) >= 500:
                break
        self.mv_tabla.filas(filas)

    # ── Lotes ──

    def _lotes(self):
        dias = int(self.lt_dias.value or 30)
        lotes = inventario.por_vencer(self.db, dias)
        filas = []
        for l in lotes:
            vencido = l["dias"] < 0
            texto_ = "Vencido" if vencido else "Vence hoy" if l["dias"] == 0 else f"En {plural(l['dias'], 'día')}"
            color = estilo.ROJO if l["dias"] <= 0 else estilo.AMBAR if l["dias"] <= 30 else estilo.VERDE
            producto = {"id": l["producto_id"], "nombre": l["producto"], "codigo": l["codigo"]}
            filas.append((l, [celda_producto(producto, detalle=l["codigo"]), celda_texto(l["lote"]),
                              celda_texto(l["almacen"], secundario_=True), celda_texto(fecha_corta(l["vence"])),
                              estilo.insignia(texto_, color), ft.Text(f"{cantidad(l['cantidad'])} {l['unidad']}",
                                                                      size=13, weight=ft.FontWeight.W_600),
                              estilo.boton_icono(ft.Icons.TUNE, "Dar de baja o ajustar",
                                                 accion(dialogo_ajuste, self.app, producto, self._mostrar), 18)]))
        self.lt_tabla.filas(filas)
        vencidos = sum(1 for l in lotes if l["dias"] < 0)
        self.cuerpo.content = ft.Column([
            ft.Row([self.lt_dias, ft.Container(expand=True),
                    estilo.insignia(f"{vencidos} vencidos", estilo.ROJO) if vencidos else ft.Container()],
                   vertical_alignment=ft.CrossAxisAlignment.CENTER),
            self.lt_tabla.control], spacing=14, expand=True)
        actualizar(self.cuerpo)

    # ── Tomas de inventario ──

    def _conteos(self):
        if self.conteo_abierto:
            self._pintar_conteo()
            return
        filas = []
        for c in inventario.conteos(self.db):
            color = {"abierto": estilo.AZUL, "aplicado": estilo.VERDE, "descartado": estilo.GRIS}[c["estado"]]
            filas.append((c, [celda_texto(f"INV-{c['id']:04d}"), celda_texto(fh_corta(c["fecha"]), secundario_=True),
                              celda_texto(c["almacen"]), celda_texto(c["usuario"]),
                              ft.ProgressBar(value=c["contados"] / c["items"] if c["items"] else 0, width=110,
                                             color=Marca.primario, bgcolor=ft.Colors.SURFACE_CONTAINER, bar_height=6,
                                             border_radius=3, tooltip=f"{c['contados']} de {c['items']} contados"),
                              celda_texto(str(c["diferencias"])), estilo.insignia(c["estado"].capitalize(), color)]))
        self.ct_tabla.filas(filas)
        self.cuerpo.content = ft.Column([
            estilo.aviso_caja("Al aplicar una toma, el stock de cada producto contado pasa a ser lo que se contó y la "
                              "diferencia queda en el kardex como «Toma de inventario». Los productos no contados no "
                              "cambian.", Marca.primario, ft.Icons.FACT_CHECK_OUTLINED),
            self.ct_tabla.control], spacing=14, expand=True)
        actualizar(self.cuerpo)

    def _nuevo_conteo(self):
        app = self.app
        almacenes = self.db.almacenes(activos=True)
        almacen = desplegable("Almacén", [(a["id"], a["nombre"]) for a in almacenes], str(almacenes[0]["id"]))
        categoria = desplegable("Productos a contar", [("", "Todos los productos")] +
                                [(c["id"], c["nombre"]) for c in self.db.categorias()], "")
        error = ft.Text("", size=12.5, color=estilo.ROJO, visible=False)

        async def crear(_=None):
            try:
                conteo_id = inventario.crear_conteo(self.db, int(almacen.value), app.usuario["usuario"],
                                                    int(categoria.value) if categoria.value else None)
            except ValueError as e:
                error.value, error.visible = str(e), True
                actualizar(error)
                return
            app.evento("inventario.conteo", f"INV-{conteo_id:04d} creado")
            app.cerrar_dialogo()
            self.vista = "conteos"
            self._abrir_conteo({"id": conteo_id})

        app.dialogo("Nueva toma de inventario", ft.Column([
            secundario("Se toma una foto del stock actual. Luego anotas (o escaneas) lo que cuentas en los anaqueles y, "
                       "al terminar, aplicas las diferencias. Puedes guardar el avance y seguir después.", 12.5),
            almacen, categoria, error], tight=True, spacing=12), [
            boton("Cancelar", on_click=accion(app.cerrar_dialogo), tipo="fantasma"),
            boton("Empezar", ft.Icons.PLAY_ARROW, tarea(crear), "primario")], ancho=460,
            icono=ft.Icons.FACT_CHECK_OUTLINED)

    def _abrir_conteo(self, conteo):
        self.conteo_abierto = inventario.conteo(self.db, conteo["id"])
        self.conteo_valores = {i["producto_id"]: i["contado"] for i in self.conteo_abierto["items"]}
        self.conteo_buscar = campo(None, pista="Filtrar productos", icono=ft.Icons.SEARCH, expand=True,
                                   on_change=con_evento(lambda e: self._pintar_filas_conteo()))
        self.conteo_escaner = campo(None, pista="Escanea un código: cada lectura suma 1", icono=ft.Icons.QR_CODE_SCANNER,
                                    expand=True, on_submit=tarea(self._escaneo))
        self.conteo_filas = ft.ListView(spacing=0, expand=True)
        self.conteo_resumen = secundario("", 12.5)
        self.selector.selected = ["conteos"]
        actualizar(self.selector)
        self._pintar_conteo()

    def _pintar_conteo(self):
        c = self.conteo_abierto
        abierto = c["estado"] == "abierto"
        acciones = [boton("Volver", ft.Icons.ARROW_BACK, accion(self._cerrar_conteo), "fantasma")]
        if abierto:
            acciones += [boton("Descartar", ft.Icons.DELETE_OUTLINE, accion(self._descartar_conteo), "fantasma"),
                         boton("Guardar avance", ft.Icons.SAVE_OUTLINED, accion(self._guardar_conteo)),
                         boton("Aplicar diferencias", ft.Icons.DONE_ALL, accion(self._aplicar_conteo), "primario")]
        cabecera = ft.Row([
            ft.Column([ft.Text(f"Toma INV-{c['id']:04d} · {c['almacen']}", size=16, weight=ft.FontWeight.W_700),
                       self.conteo_resumen], spacing=2, expand=True), *acciones], spacing=8)
        encabezado = ft.Container(ft.Row([
            secundario("Producto", 11.5, expand=True), secundario("Ubicación", 11.5, width=100),
            secundario("Sistema", 11.5, width=90, text_align=ft.TextAlign.RIGHT),
            secundario("Contado", 11.5, width=110, text_align=ft.TextAlign.CENTER),
            secundario("Diferencia", 11.5, width=100, text_align=ft.TextAlign.RIGHT)], spacing=10),
            padding=ft.Padding.symmetric(horizontal=16, vertical=8), bgcolor=ft.Colors.SURFACE_CONTAINER_LOW)
        filtros = ft.Row([self.conteo_escaner, self.conteo_buscar], spacing=10) if abierto else ft.Row(
            [self.conteo_buscar])
        self.cuerpo.content = ft.Column([
            cabecera, filtros,
            ft.Container(ft.Column([encabezado, self.conteo_filas], spacing=0, expand=True), expand=True,
                         border_radius=10, border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT), bgcolor=ft.Colors.SURFACE,
                         clip_behavior=ft.ClipBehavior.ANTI_ALIAS)], spacing=12, expand=True)
        actualizar(self.cuerpo)
        self._pintar_filas_conteo()

    def _pintar_filas_conteo(self):
        c = self.conteo_abierto
        abierto = c["estado"] == "abierto"
        texto_ = self.conteo_buscar.value or ""
        filas = []
        for item in c["items"]:
            if texto_ and not coincide(texto_, item["nombre"], item["codigo"], item["barras"], item["ubicacion"]):
                continue
            contado = self.conteo_valores.get(item["producto_id"])
            diferencia = None if contado is None else contado - item["sistema"]
            texto_diferencia = ft.Text("—" if diferencia is None else f"{diferencia:+g}", size=13, width=100,
                                       text_align=ft.TextAlign.RIGHT, weight=ft.FontWeight.W_700,
                                       color=None if not diferencia else estilo.VERDE if diferencia > 0 else estilo.ROJO)
            if abierto:
                entrada = estilo.campo_numero(None, contado if contado is not None else None, 3, ancho=110,
                                              hint_text="—", text_align=ft.TextAlign.CENTER)
                entrada.on_change = con_evento(lambda e, i=item, t=texto_diferencia: self._contado(i, e.control.value, t))
            else:
                entrada = ft.Text("—" if contado is None else cantidad(contado), size=13, width=110,
                                  text_align=ft.TextAlign.CENTER)
            filas.append(ft.Container(ft.Row([
                ft.Column([ft.Text(item["nombre"], size=13, weight=ft.FontWeight.W_600, max_lines=1,
                                   overflow=ft.TextOverflow.ELLIPSIS),
                           secundario(" · ".join(x for x in (item["codigo"], item["barras"], item["categoria"]) if x),
                                      11, max_lines=1)], spacing=0, expand=True, tight=True),
                secundario(item["ubicacion"] or "—", 12, width=100),
                ft.Text(f"{cantidad(item['sistema'])} {item['unidad']}", size=13, width=90,
                        text_align=ft.TextAlign.RIGHT),
                entrada, texto_diferencia], spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                padding=ft.Padding.symmetric(horizontal=16, vertical=6),
                border=ft.Border(bottom=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT))))
            if len(filas) >= 250:
                break
        self.conteo_filas.controls = filas
        actualizar(self.conteo_filas)
        self._resumen_conteo()

    def _contado(self, item, valor, texto_diferencia):
        cantidad_ = numero(valor, None)
        self.conteo_valores[item["producto_id"]] = cantidad_
        diferencia = None if cantidad_ is None else cantidad_ - item["sistema"]
        texto_diferencia.value = "—" if diferencia is None else f"{diferencia:+g}"
        texto_diferencia.color = None if not diferencia else estilo.VERDE if diferencia > 0 else estilo.ROJO
        actualizar(texto_diferencia)
        self._resumen_conteo()

    def _resumen_conteo(self):
        c = self.conteo_abierto
        contados = sum(1 for v in self.conteo_valores.values() if v is not None)
        diferencias = sum(1 for i in c["items"] if self.conteo_valores.get(i["producto_id"]) is not None and
                          abs(self.conteo_valores[i["producto_id"]] - i["sistema"]) > 1e-9)
        estado = {"abierto": "En curso", "aplicado": f"Aplicada el {fh_corta(c['aplicado'])}",
                  "descartado": "Descartada"}[c["estado"]]
        self.conteo_resumen.value = (f"{estado} · {contados} de {len(c['items'])} contados · {diferencias} con "
                                     f"diferencia · iniciada por {c['usuario']} el {fh_corta(c['fecha'])}")
        actualizar(self.conteo_resumen)

    async def _escaneo(self, _=None):
        codigo = (self.conteo_escaner.value or "").strip()
        self.conteo_escaner.value = ""
        actualizar(self.conteo_escaner)
        item = next((i for i in self.conteo_abierto["items"] if codigo and codigo in (i["barras"], i["codigo"])), None)
        if not item:
            producto, presentacion = self.db.producto_por_codigo(codigo)
            item = next((i for i in self.conteo_abierto["items"] if producto and i["producto_id"] == producto["id"]),
                        None)
            suma = presentacion["factor"] if item and presentacion else 1
        else:
            suma = 1
        if not item:
            self.app.aviso(f"«{codigo}» no está en esta toma de inventario", tipo="aviso")
        else:
            self.conteo_valores[item["producto_id"]] = (self.conteo_valores.get(item["producto_id"]) or 0) + suma
            self.conteo_buscar.value = item["nombre"]
            actualizar(self.conteo_buscar)
            self._pintar_filas_conteo()
        try:
            await self.conteo_escaner.focus()
        except Exception:
            pass

    def _guardar_conteo(self, avisar=True):
        inventario.guardar_conteo(self.db, self.conteo_abierto["id"], self.conteo_valores)
        if avisar:
            self.app.aviso("Avance guardado", tipo="ok")

    def _aplicar_conteo(self):
        c = self.conteo_abierto
        diferencias = sum(1 for i in c["items"] if self.conteo_valores.get(i["producto_id"]) is not None and
                          abs(self.conteo_valores[i["producto_id"]] - i["sistema"]) > 1e-9)

        def aplicar():
            self._guardar_conteo(False)
            try:
                cambios = inventario.aplicar_conteo(self.db, c["id"], self.app.usuario["usuario"])
            except ValueError as e:
                self.app.aviso(str(e), tipo="aviso")
                return
            self.app.evento("inventario.conteo", f"INV-{c['id']:04d} aplicado · {cambios} ajustes")
            self.app.aviso(f"Toma aplicada: {plural(cambios, 'producto ajustado', 'productos ajustados')}", tipo="ok")
            self.app.invalidar("vender", "productos", "panel")
            self._abrir_conteo(c)
        self.app.confirmar("¿Aplicar la toma de inventario?",
                           f"{plural(diferencias, 'producto contado tiene', 'productos contados tienen')} diferencia "
                           "con el sistema. Su stock pasará a ser lo contado (comparado con el stock de este momento). "
                           "No se puede deshacer.", "Aplicar", aplicar, peligro=False, icono=ft.Icons.DONE_ALL)

    def _descartar_conteo(self):
        def descartar():
            inventario.descartar_conteo(self.db, self.conteo_abierto["id"])
            self.app.evento("inventario.conteo", f"INV-{self.conteo_abierto['id']:04d} descartado")
            self._cerrar_conteo()
        self.app.confirmar("¿Descartar la toma?", "Se pierde lo contado y el stock no cambia.", "Descartar", descartar,
                           icono=ft.Icons.DELETE_OUTLINE)

    def _cerrar_conteo(self):
        if self.conteo_abierto and self.conteo_abierto["estado"] == "abierto":
            try:
                self._guardar_conteo(False)
            except NoPermitido:
                pass
        self.conteo_abierto = None
        self._mostrar()

    # ── Traslados ──

    def _traslados(self):
        filas = [(t, [celda_texto(f"TR-{t['id']:05d}"), celda_texto(fh_corta(t["fecha"]), secundario_=True),
                      celda_texto(t["origen"]), celda_texto(t["destino"]), celda_texto(str(t["productos"])),
                      celda_texto(t["usuario"]), celda_texto(t["notas"], secundario_=True)])
                 for t in inventario.traslados(self.db)]
        self.tr_tabla.filas(filas)
        contenido = [self.tr_tabla.control]
        if not self.varios_almacenes:
            contenido.insert(0, estilo.aviso_caja("Para trasladar mercadería crea otro almacén o tienda en Ajustes › "
                                                  "Almacenes.", estilo.AZUL))
        self.cuerpo.content = ft.Column(contenido, spacing=14, expand=True)
        actualizar(self.cuerpo)

    def _nuevo_traslado(self):
        app = self.app
        almacenes = self.db.almacenes(activos=True)
        if len(almacenes) < 2:
            app.aviso("Necesitas al menos dos almacenes activos (Ajustes › Almacenes)", tipo="info")
            return
        origen = desplegable("Desde", [(a["id"], a["nombre"]) for a in almacenes], str(almacenes[0]["id"]),
                             expand=True)
        destino = desplegable("Hacia", [(a["id"], a["nombre"]) for a in almacenes], str(almacenes[1]["id"]),
                              expand=True)
        notas = campo("Notas (opcional)", max_length=150)
        lineas = []
        lista = ft.Column(spacing=6)
        error = ft.Text("", size=12.5, color=estilo.ROJO, visible=False)

        def pintar():
            lista.controls = [ft.Row([
                ft.Text(l["producto"]["nombre"], size=13, expand=True, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                secundario(f"hay {cantidad(l['producto']['stock'])}", 11.5), l["campo"],
                estilo.boton_icono(ft.Icons.CLOSE, "Quitar", accion(quitar, l), 16)], spacing=8)
                for l in lineas] or [secundario("Busca y agrega los productos a trasladar.", 12.5)]
            actualizar(lista)

        def agregar(producto):
            producto = self.db.producto(producto["id"], int(origen.value))
            if any(l["producto"]["id"] == producto["id"] for l in lineas):
                return
            lineas.append({"producto": producto, "campo": estilo.campo_numero(None, 1, 3, ancho=100,
                                                                                 suffix=producto["unidad"])})
            pintar()

        def quitar(linea):
            lineas.remove(linea)
            pintar()

        selector = SelectorProducto(app, agregar, almacen_id=int(origen.value), solo_stock=True, expand=False)

        def origen_cambiado(_):
            selector.recargar(int(origen.value))
            lineas.clear()
            pintar()
        origen.on_select = con_evento(origen_cambiado)

        async def trasladar(_=None):
            items = [(l["producto"]["id"], numero(l["campo"].value, 0) or 0) for l in lineas]
            try:
                traslado_id = inventario.trasladar(self.db, int(origen.value), int(destino.value), items,
                                                   app.usuario["usuario"], notas.value or "")
            except ValueError as e:
                error.value, error.visible = str(e), True
                actualizar(error)
                return
            app.evento("inventario.traslado", f"TR-{traslado_id:05d} · {len(items)} productos")
            app.cerrar_dialogo()
            app.aviso(f"Traslado TR-{traslado_id:05d} registrado", tipo="ok")
            app.invalidar("vender", "productos")
            self.vista = "traslados"
            self._mostrar()

        pintar()
        app.dialogo("Traslado entre almacenes", ft.Column([
            ft.Row([origen, ft.Icon(ft.Icons.ARROW_FORWARD, color=ft.Colors.ON_SURFACE_VARIANT), destino], spacing=10),
            selector.control, lista, notas, error], tight=True, spacing=12, scroll=ft.ScrollMode.AUTO), [
            boton("Cancelar", on_click=accion(app.cerrar_dialogo), tipo="fantasma"),
            boton("Trasladar", ft.Icons.SWAP_HORIZ, tarea(trasladar), "primario")], ancho=620,
            icono=ft.Icons.SWAP_HORIZ)
