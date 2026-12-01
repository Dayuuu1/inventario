"""Compras: registro de documentos de compra (ingreso al kardex con costo promedio y lotes), pagos a proveedores
y anulaciones."""

import flet as ft

from nucleo import compras, config
from nucleo import ventas as nv
from nucleo.utils import cantidad, coincide, fecha_corta, fh_corta, margen, numero, plural

from . import estilo
from .componentes import FiltroPeriodo, SelectorProducto
from .estilo import (Marca, SelectorFecha, Tabla, accion, actualizar, boton, campo, celda_texto, con_evento,
                     desplegable, secundario, tarea, tarjeta)


class Compras:
    def __init__(self, app):
        self.app = app
        self.db = app.db
        self.lista = []
        self.subtitulo = secundario("", 13)
        self.periodo = FiltroPeriodo(app, self.refrescar, "mes")
        self.proveedor = desplegable(None, [], "", ancho=240, on_change=con_evento(lambda e: self.refrescar()))
        self.estado = estilo.segmentos([("todas", "Todas"), ("saldo", "Por pagar"), ("anulada", "Anuladas")], "todas",
                                       lambda e: self.pintar())
        self.buscar = campo(None, pista="Documento o proveedor", icono=ft.Icons.SEARCH, expand=True,
                            on_change=con_evento(lambda e: self.pintar()))
        self.kpis = {
            "total": estilo.kpi("Compras del período", "—", ft.Icons.SHOPPING_CART_OUTLINED, Marca.primario),
            "n": estilo.kpi("Documentos", "—", ft.Icons.RECEIPT_OUTLINED, estilo.AZUL),
            "por_pagar": estilo.kpi("Por pagar (total)", "—", ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED, estilo.AMBAR),
        }
        self.tabla = Tabla([("Fecha", 100), ("Documento", 170), ("Proveedor", None), ("Almacén", 130),
                            ("Ítems", 60, "centro"), ("Total", 110, "der"), ("Saldo", 110, "der"),
                            ("Estado", 100, "centro")], al_tocar=self._detalle, alto_fila=48,
                           vacio=estilo.estado_vacio(ft.Icons.SHOPPING_CART_OUTLINED, "Sin compras",
                                                     "Registra las facturas o boletas de tus proveedores: el stock y "
                                                     "el costo promedio se actualizan solos.",
                                                     [boton("Nueva compra", ft.Icons.ADD, accion(self.nueva),
                                                            "primario")]))
        self.zonas = {}

        def z(clave, control):
            return estilo.zona(self.zonas, clave, control)
        self.lista_vista = ft.Column([
            estilo.encabezado("Compras", self.subtitulo, [z("acciones", boton("Nueva compra", ft.Icons.ADD,
                                                                              accion(self.nueva), "primario"))]),
            z("kpis", ft.Row(list(self.kpis.values()), spacing=14)),
            z("periodo", self.periodo.control),
            z("filtros", ft.Row([self.buscar, self.proveedor, self.estado], spacing=10)),
            z("tabla", self.tabla.control),
        ], spacing=14, expand=True)
        self.control = ft.Container(self.lista_vista, padding=ft.Padding.symmetric(horizontal=28, vertical=24),
                                    expand=True)

    def al_mostrar(self):
        if self.control.content is self.lista_vista:
            self.refrescar()

    def refrescar(self):
        proveedores = self.db.proveedores()
        self.proveedor.options = [ft.DropdownOption(key="", text="Todos los proveedores")] + [
            ft.DropdownOption(key=str(p["id"]), text=p["nombre"]) for p in proveedores]
        desde, hasta = self.periodo.rango
        proveedor = int(self.proveedor.value) if self.proveedor.value else None
        self.lista = compras.listar(self.db, desde, hasta, proveedor)
        r = compras.resumen(self.db, desde, hasta)
        estilo.fijar_kpi(self.kpis["total"], self.app.dinero(r["total"]), "Sin las anuladas")
        estilo.fijar_kpi(self.kpis["n"], r["n"], "Facturas, boletas y guías")
        estilo.fijar_kpi(self.kpis["por_pagar"], self.app.dinero(r["por_pagar"]), "A todos los proveedores")
        actualizar(self.proveedor, *self.kpis.values())
        self.pintar()

    def pintar(self):
        texto_ = self.buscar.value or ""
        filtro = self.estado.selected[0]
        filas = []
        for c in self.lista:
            anulada = c["estado"] == "anulada"
            if filtro == "saldo" and (anulada or c["saldo"] <= 0.004) or filtro == "anulada" and not anulada:
                continue
            if texto_ and not coincide(texto_, c["documento"], c["proveedor"], c["proveedor_ruc"]):
                continue
            estado = (estilo.insignia("Anulada", estilo.ROJO) if anulada else
                      estilo.insignia("Por pagar", estilo.AMBAR) if c["saldo"] > 0.004 else
                      estilo.insignia("Pagada", estilo.VERDE))
            filas.append((c, [celda_texto(fecha_corta(c["fecha"]), secundario_=True), celda_texto(c["documento"]),
                              celda_texto(c["proveedor"] or "Sin proveedor"), celda_texto(c["almacen"], secundario_=True),
                              celda_texto(str(c["items"])),
                              ft.Text(self.app.dinero(c["total"]), size=13, weight=ft.FontWeight.W_700,
                                      style=ft.TextStyle(decoration=ft.TextDecoration.LINE_THROUGH) if anulada else None),
                              celda_texto(self.app.dinero(c["saldo"]) if c["saldo"] > 0.004 else "—",
                                          color=estilo.AMBAR if c["saldo"] > 0.004 else None), estado]))
        self.subtitulo.value = plural(len(filas), "documento") + " en la lista"
        actualizar(self.subtitulo)
        self.tabla.filas(filas)

    def _detalle(self, compra):
        DetalleCompra(self.app, compra["id"], self.refrescar).abrir()

    def nueva(self, proveedor_id=None):
        editor = NuevaCompra(self.app, proveedor_id, self._volver)
        self.control.content = editor.control
        actualizar(self.control)
        editor.al_mostrar()

    def _volver(self, registrada=False):
        self.control.content = self.lista_vista
        actualizar(self.control)
        self.refrescar()


class NuevaCompra:
    def __init__(self, app, proveedor_id, al_volver):
        self.app = app
        self.db = app.db
        self.al_volver = al_volver
        self.lineas = []
        moneda = app.moneda
        almacenes = self.db.almacenes(activos=True)
        self.proveedor = desplegable("Proveedor", [], str(proveedor_id or ""), expand=True)
        self._opciones_proveedor()
        self.tipo_doc = desplegable("Documento", list(config.DOCUMENTOS_COMPRA.items()), "factura", ancho=180)
        self.num_doc = campo("Serie y número", ancho=170, max_length=30, hint_text="F001-000123")
        self.fecha = SelectorFecha(lambda: app.page, app.hoy(), etiqueta_="Fecha del documento", ancho=170)
        self.almacen = desplegable("Ingresa a", [(a["id"], a["nombre"]) for a in almacenes], "1", ancho=200,
                                   visible=len(almacenes) > 1)
        pct = float(app.ajustes.get("impuesto_pct") or 0)
        self.incluye = ft.Switch(label=f"Los costos del documento incluyen {app.ajustes.get('impuesto_nombre') or 'IGV'}",
                                 value=bool(app.ajustes.get("precios_incluyen_impuesto")), visible=pct > 0,
                                 on_change=con_evento(lambda e: self._calcular()))
        self.selector = SelectorProducto(app, self._agregar, pista="Agrega productos: busca o escanea el código",
                                         autofocus=True, expand=False, reenfocar=False)
        self.filas = ft.Column(spacing=0)
        self.totales = ft.Column(spacing=4)
        self.metodo = desplegable("Forma de pago", [(k, v) for k, v in config.METODOS_PAGO.items()], "efectivo",
                                  ancho=200, on_change=con_evento(lambda e: self._metodo_cambiado()))
        self.pagado = estilo.campo_numero(f"Pagado ahora ({moneda})", None, 2, ancho=180,
                                          hint_text="Vacío = todo")
        self.de_caja = ft.Checkbox(label="El efectivo sale de la caja abierta", value=False)
        self.referencia = campo("N.° de operación", ancho=180, max_length=40, visible=False)
        self.notas = campo("Notas (opcional)", max_length=200, expand=True)
        self.error = ft.Text("", size=12.5, color=estilo.ROJO, visible=False)
        self.boton_registrar = boton("Registrar compra", ft.Icons.CHECK, tarea(self._registrar), "primario", alto=42)
        encabezado = ft.Row([
            estilo.boton_icono(ft.Icons.ARROW_BACK, "Volver a las compras", accion(self._cancelar), 22),
            ft.Column([estilo.titulo("Nueva compra"),
                       secundario("El stock entra al almacén y el costo promedio se recalcula al registrar.", 13)],
                      spacing=2, expand=True),
            boton("Cancelar", on_click=accion(self._cancelar), tipo="fantasma"), self.boton_registrar], spacing=8)
        documento = tarjeta(ft.Column([
            ft.Row([self.proveedor, estilo.boton_icono(ft.Icons.ADD_CIRCLE_OUTLINE, "Nuevo proveedor",
                                                       accion(self._nuevo_proveedor), 22, Marca.acento_claro),
                    self.tipo_doc, self.num_doc, self.fecha.control, self.almacen], spacing=10),
        ], spacing=12), padding=16)
        cabecera_lineas = ft.Container(ft.Row([
            secundario("Producto", 11.5, expand=True), secundario("Compra por", 11.5, width=170),
            secundario("Cantidad", 11.5, width=100), secundario(f"Costo unit. ({moneda})", 11.5, width=120),
            secundario("Lote / vence", 11.5, width=250), secundario("Importe", 11.5, width=100,
                                                                   text_align=ft.TextAlign.RIGHT),
            ft.Container(width=36)], spacing=10), padding=ft.Padding.symmetric(horizontal=14, vertical=8),
            bgcolor=ft.Colors.SURFACE_CONTAINER_LOW)
        lineas = tarjeta(ft.Column([self.selector.control, ft.Container(ft.Column([
            cabecera_lineas, self.filas], spacing=0), border_radius=8, border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS)], spacing=12), padding=16)
        pago = tarjeta(ft.Row([
            ft.Column([self.incluye, ft.Row([self.metodo, self.pagado, self.referencia], spacing=10), self.de_caja,
                       self.notas, self.error], spacing=12, expand=True),
            ft.Container(self.totales, width=300, padding=ft.Padding.only(left=20),
                         border=ft.Border(left=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT))),
        ], spacing=16, vertical_alignment=ft.CrossAxisAlignment.START), padding=16)
        self.control = ft.Column([encabezado, documento, lineas, pago], spacing=14, scroll=ft.ScrollMode.AUTO,
                                 expand=True)
        self._metodo_cambiado(actualizar_=False)
        self._pintar()

    def al_mostrar(self):
        pass

    def _opciones_proveedor(self):
        self.proveedor.options = [ft.DropdownOption(key="", text="Sin proveedor")] + [
            ft.DropdownOption(key=str(p["id"]), text=p["nombre"] + (f" · RUC {p['ruc']}" if p["ruc"] else ""))
            for p in self.db.proveedores(activos=True)]

    def _nuevo_proveedor(self):
        from .contactos import FichaProveedor

        def creado(proveedor_id):
            self._opciones_proveedor()
            self.proveedor.value = str(proveedor_id)
            actualizar(self.proveedor)
        FichaProveedor(self.app, None, creado).abrir()

    def _metodo_cambiado(self, actualizar_=True):
        metodo = self.metodo.value
        self.pagado.visible = metodo != "credito"
        self.referencia.visible = metodo in ("tarjeta", "yape", "transferencia")
        caja = self.app.caja()
        self.de_caja.visible = metodo == "efectivo" and caja is not None
        self.de_caja.value = self.de_caja.visible and self.de_caja.value
        if actualizar_:
            actualizar(self.pagado, self.referencia, self.de_caja)

    def _agregar(self, producto):
        if any(l["producto"]["id"] == producto["id"] for l in self.lineas):
            self.app.aviso("Ese producto ya está en la compra", tipo="info")
            return
        producto = self.db.producto(producto["id"])
        ultimo = compras.ultimo_costo(self.db, producto["id"])
        presentaciones = self.db.presentaciones(producto["id"])
        linea = {"producto": producto, "presentaciones": presentaciones}
        linea["unidad"] = desplegable(None, [("", f"{producto['unidad']} (unidad)")] +
                                      [(p["id"], f"{p['nombre']} ({cantidad(p['factor'])})") for p in presentaciones],
                                      "", ancho=170, disabled=not presentaciones,
                                      on_change=con_evento(lambda e: self._calcular()))
        costo_inicial = (ultimo["costo"] / ultimo["factor"]) if ultimo else producto["costo"]
        linea["cantidad"] = estilo.campo_numero(None, None, 3, ancho=100, hint_text="0",
                                                on_change=con_evento(lambda e: self._calcular()))
        linea["costo"] = estilo.campo_numero(None, round(costo_inicial, 4) if costo_inicial else None, 4, ancho=120,
                                             on_change=con_evento(lambda e: self._calcular()))
        linea["lote"] = campo(None, pista="Lote", ancho=110, max_length=30, visible=bool(producto["lotes"]))
        linea["vence"] = SelectorFecha(lambda: self.app.page, None, ancho=130, opcional=True)
        linea["vence"].control.visible = bool(producto["lotes"])
        linea["importe"] = ft.Text("", size=13, weight=ft.FontWeight.W_700, width=100, text_align=ft.TextAlign.RIGHT)
        linea["detalle"] = secundario("", 11, max_lines=1)
        # Teclado: producto → cantidad → costo (→ lote) → de vuelta a la búsqueda.
        linea["cantidad"].on_submit = tarea(self._enfocar, linea["costo"])
        linea["costo"].on_submit = tarea(self._enfocar, linea["lote"] if producto["lotes"] else None)
        linea["lote"].on_submit = tarea(self._enfocar, None)
        self.lineas.append(linea)
        self._pintar()
        self.app.page.run_task(self._enfocar, linea["cantidad"])

    async def _enfocar(self, control=None):
        try:
            await (control.focus() if control is not None else self.selector.enfocar())
        except Exception:
            pass

    def _quitar(self, linea):
        self.lineas.remove(linea)
        self._pintar()

    def _factor(self, linea):
        elegido = next((p for p in linea["presentaciones"] if str(p["id"]) == (linea["unidad"].value or "")), None)
        return (float(elegido["factor"]), elegido["nombre"]) if elegido else (1.0, linea["producto"]["unidad"])

    def _pintar(self):
        filas = []
        for linea in self.lineas:
            p = linea["producto"]
            lote = ft.Row([linea["lote"], linea["vence"].control], spacing=6, width=250) if p["lotes"] else \
                ft.Container(secundario("—", 12), width=250)
            filas.append(ft.Container(ft.Row([
                ft.Column([ft.Text(p["nombre"], size=13, weight=ft.FontWeight.W_600, max_lines=1,
                                   overflow=ft.TextOverflow.ELLIPSIS), linea["detalle"]], spacing=0, expand=True,
                          tight=True),
                linea["unidad"], linea["cantidad"], linea["costo"], lote, linea["importe"],
                estilo.boton_icono(ft.Icons.CLOSE, "Quitar", accion(self._quitar, linea), 16)], spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.CENTER),
                padding=ft.Padding.symmetric(horizontal=14, vertical=8),
                border=ft.Border(bottom=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT))))
        self.filas.controls = filas or [ft.Container(secundario("Todavía no agregaste productos.", 12.5), padding=16)]
        actualizar(self.filas)
        self._calcular()

    def _items(self):
        items = []
        for linea in self.lineas:
            factor, unidad = self._factor(linea)
            items.append({"producto_id": linea["producto"]["id"], "cantidad": numero(linea["cantidad"].value, 0) or 0,
                          "costo": numero(linea["costo"].value, 0) or 0, "factor": factor, "unidad": unidad,
                          "lote": linea["lote"].value or "", "vence": linea["vence"].valor,
                          "impuesto": linea["producto"]["impuesto"]})
        return items

    def _calcular(self):
        app = self.app
        items = self._items()
        pct = float(app.ajustes.get("impuesto_pct") or 0)
        t = compras.calcular(items, pct, bool(self.incluye.value))
        precios_incluyen = bool(app.ajustes.get("precios_incluyen_impuesto"))
        for linea, item, importe in zip(self.lineas, items, t["importes"]):
            linea["importe"].value = f"{importe:,.2f}"
            p = linea["producto"]
            base = compras.costo_base(item["costo"], item["factor"], p["impuesto"] == "gravado", pct / 100,
                                      bool(self.incluye.value), precios_incluyen) if item["costo"] else 0
            m = margen(p["precio"], base)
            linea["detalle"].value = (f"Stock {cantidad(p['stock'])} · venta {p['precio']:,.2f}" +
                                      (f" · margen {m:.0f} %" if base and m is not None else ""))
            linea["detalle"].tooltip = "Margen sobre el precio de venta actual con el costo de esta compra"
            linea["detalle"].color = estilo.ROJO if m is not None and base and m < 0 else None
        filas = []
        if pct:
            filas += [("Op. gravada", t["gravado"]), ("Op. exonerada", t["exonerado"]) if t["exonerado"] else None,
                      (f"{app.ajustes.get('impuesto_nombre') or 'IGV'} {pct:g} %", t["impuesto"])]
        self.totales.controls = [ft.Row([secundario(e, 13, expand=True), ft.Text(app.dinero(v), size=13.5)])
                                 for e, v in filter(None, filas)] + [
            ft.Row([ft.Text("TOTAL", size=15, weight=ft.FontWeight.W_700, expand=True),
                    ft.Text(app.dinero(t["total"]), size=22, weight=ft.FontWeight.W_800)]),
            secundario(f"{plural(len(self.lineas), 'producto')} · "
                       f"{cantidad(sum(i['cantidad'] * i['factor'] for i in items))} unidades", 12)]
        actualizar(*(l["importe"] for l in self.lineas), *(l["detalle"] for l in self.lineas), self.totales)
        return t

    def _cancelar(self):
        if not self.lineas:
            self.al_volver()
            return
        self.app.confirmar("¿Descartar la compra?", "Se pierden los productos que agregaste.", "Descartar",
                           self.al_volver, icono=ft.Icons.DELETE_OUTLINE)

    def _error(self, texto_):
        self.error.value, self.error.visible = texto_, True
        actualizar(self.error)

    async def _registrar(self):
        app = self.app
        items = self._items()
        if not items:
            return self._error("Agrega al menos un producto")
        for item, linea in zip(items, self.lineas):
            if item["cantidad"] <= 0:
                return self._error(f"Escribe la cantidad de «{linea['producto']['nombre']}»")
            if linea["producto"]["lotes"] and not item["lote"].strip():
                return self._error(f"Indica el lote de «{linea['producto']['nombre']}»")
        t = self._calcular()
        metodo = self.metodo.value
        if metodo == "credito":
            pagos = []
        else:
            pagado = numero(self.pagado.value, None)
            pagado = t["total"] if pagado is None else pagado
            if pagado > t["total"] + 0.004:
                return self._error("Lo pagado supera el total")
            pagos = [{"metodo": metodo, "monto": pagado, "referencia": self.referencia.value or ""}] if pagado else []
            if metodo == "efectivo" and self.de_caja.value and pagado:
                abierta = app.caja()
                resumen = nv.resumen_caja(self.db, abierta["id"]) if abierta else None
                if resumen and pagado > resumen["esperado"] + 0.004:
                    return self._error(f"En la caja hay {app.dinero(resumen['esperado'])}: no alcanza para pagar")
        caja = app.caja() if metodo == "efectivo" and self.de_caja.value else None
        self.boton_registrar.disabled = True
        actualizar(self.boton_registrar)
        try:
            compra_id = compras.registrar_compra(
                self.db, int(self.proveedor.value) if self.proveedor.value else None, items, self.tipo_doc.value,
                self.num_doc.value or "", self.fecha.valor, int(self.almacen.value or 1), bool(self.incluye.value),
                pagos, app.usuario["usuario"], self.notas.value or "", caja["id"] if caja else None, app.ajustes)
        except ValueError as e:
            self.boton_registrar.disabled = False
            actualizar(self.boton_registrar)
            return self._error(str(e))
        compra = compras.obtener(self.db, compra_id)
        app.evento("compra.registrar", f"{compra['documento']} · {compra['proveedor'] or 'sin proveedor'} · "
                                       f"{compra['total']:.2f}")
        app.aviso(f"Compra registrada: {plural(len(items), 'producto')} ingresaron al inventario", tipo="ok")
        app.invalidar("vender", "productos", "inventario", "panel", "proveedores", "caja")
        app.actualizar_estado()
        self.al_volver(True)


class DetalleCompra:
    def __init__(self, app, compra_id, al_cambiar=None):
        self.app = app
        self.compra = compras.obtener(app.db, compra_id)
        self.al_cambiar = al_cambiar

    def abrir(self):
        app, c = self.app, self.compra
        anulada = c["estado"] == "anulada"
        items = [ft.Container(ft.Row([
            ft.Column([ft.Text(i["nombre"], size=13, weight=ft.FontWeight.W_600),
                       secundario(f"{cantidad(i['cantidad'])} {i['unidad']} × {i['costo']:,.2f}"
                                  + (f" · lote {i['lote']}" if i["lote"] else "")
                                  + (f" · vence {fecha_corta(i['vence'])}" if i["vence"] else ""), 11.5)],
                      spacing=0, expand=True),
            ft.Text(f"{i['total']:,.2f}", size=13.5, weight=ft.FontWeight.W_700)]),
            padding=ft.Padding.symmetric(vertical=6), border=ft.Border(bottom=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT)))
            for i in c["items"]]
        totales = [("Op. gravada", c["gravado"]) if c["impuesto"] else None,
                   (app.ajustes.get("impuesto_nombre") or "IGV", c["impuesto"]) if c["impuesto"] else None,
                   ("Total", c["total"]), ("Pagado", c["pagado"]), ("Saldo", c["saldo"]) if c["saldo"] > 0.004 else None]
        filas = [ft.Row([ft.Text(e, size=13, expand=True, weight=ft.FontWeight.W_700 if e in ("Total", "Saldo")
                                 else None, color=estilo.AMBAR if e == "Saldo" else None),
                         ft.Text(app.dinero(v), size=13.5, weight=ft.FontWeight.W_700 if e in ("Total", "Saldo")
                                 else None)]) for e, v in filter(None, totales)]
        pagos = [secundario(f"{config.METODOS_PAGO.get(p['metodo'], p['metodo'])} · {fh_corta(p['fecha'])} · "
                            f"{app.dinero(p['monto'])}" + (" · desde la caja" if p["caja_id"] else "")
                            + (" · ANULADO" if p["anulado"] else ""), 12) for p in c["pagos"]]
        cabecera = [secundario(f"{c['proveedor'] or 'Sin proveedor'} · {fecha_corta(c['fecha'])} · {c['almacen']} · "
                               f"registró {c['usuario']} el {fh_corta(c['creado'])}", 12.5)]
        if anulada:
            cabecera.append(estilo.aviso_caja(f"Anulada por {c['anulada_por']} el {fh_corta(c['anulada'])}: "
                                              f"{c['motivo_anulacion']}", estilo.ROJO, ft.Icons.BLOCK))
        if c.get("notas"):
            cabecera.append(secundario(f"Notas: {c['notas']}", 12))
        acciones = []
        if not anulada and c["saldo"] > 0.004:
            acciones.append(boton("Registrar pago", ft.Icons.PAYMENTS_OUTLINED, accion(self._pagar), "tonal"))
        if not anulada and app.puede("anular"):
            acciones.append(boton("Anular", ft.Icons.BLOCK, accion(self._anular), "fantasma"))
        acciones.append(boton("Cerrar", on_click=accion(app.cerrar_dialogo), tipo="primario"))
        app.dialogo(c["documento"], ft.Column([*cabecera, ft.Column(items, spacing=0), ft.Column(filas, spacing=3),
                                               *pagos], tight=True, spacing=10,
                                              scroll=ft.ScrollMode.AUTO if len(items) + len(pagos) > 9 else None),
                    acciones, ancho=560, icono=ft.Icons.SHOPPING_CART_OUTLINED,
                    color_icono=estilo.ROJO if anulada else None)

    def _pagar(self):
        self.app.cerrar_dialogo()
        dialogo_pago_compra(self.app, self.compra, self._cambio)

    def _anular(self):
        c, app = self.compra, self.app

        def anular(motivo):
            compras.anular_compra(app.db, c["id"], app.usuario["usuario"], motivo)
            app.evento("compra.anular", f"{c['documento']} · {motivo}")
            app.aviso("Compra anulada: la mercadería salió del inventario", tipo="ok")
            self._cambio()

        app.cerrar_dialogo()
        app.pedir_motivo(f"Anular {c['documento']}", "La mercadería de esta compra sale del inventario (si ya se vendió, "
                         "no se puede anular) y los pagos registrados se anulan.", anular, "Anular compra")

    def _cambio(self):
        self.app.invalidar("vender", "productos", "inventario", "panel", "proveedores", "caja")
        self.app.actualizar_estado()
        if self.al_cambiar:
            self.al_cambiar()


def dialogo_pago_compra(app, compra, al_terminar=None):
    metodo = desplegable("Forma de pago", [(k, v) for k, v in config.METODOS_PAGO.items() if k != "credito"],
                         "efectivo")
    monto = estilo.campo_numero(f"Monto ({app.moneda})", round(compra["saldo"], 2), 2, autofocus=True)
    referencia = campo("N.° de operación (opcional)", max_length=40)
    caja = app.caja()
    de_caja = ft.Checkbox(label="El efectivo sale de la caja abierta", value=False, visible=caja is not None)
    error = ft.Text("", size=12.5, color=estilo.ROJO, visible=False)

    async def pagar(_=None):
        valor = numero(monto.value, 0) or 0
        usar_caja = caja if metodo.value == "efectivo" and de_caja.value else None
        try:
            compras.pagar(app.db, compra["id"], valor, metodo.value, app.usuario["usuario"],
                          usar_caja["id"] if usar_caja else None, referencia.value or "")
        except ValueError as e:
            error.value, error.visible = str(e), True
            actualizar(error)
            return
        app.evento("compra.pago", f"{compra['documento']} · {valor:.2f}")
        app.cerrar_dialogo()
        app.aviso("Pago registrado", tipo="ok")
        if al_terminar:
            al_terminar()

    monto.on_submit = tarea(pagar)
    app.dialogo("Pago al proveedor", ft.Column([
        secundario(f"{compra['documento']} · {compra['proveedor'] or 'Sin proveedor'} · saldo "
                   f"{app.dinero(compra['saldo'])}", 12.5), metodo, monto, referencia, de_caja, error],
        tight=True, spacing=12), [
        boton("Cancelar", on_click=accion(app.cerrar_dialogo), tipo="fantasma"),
        boton("Registrar pago", ft.Icons.CHECK, tarea(pagar), "primario")], ancho=440,
        icono=ft.Icons.PAYMENTS_OUTLINED)
