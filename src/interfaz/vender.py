"""Punto de venta: buscar o escanear, armar la venta, cobrar e imprimir el comprobante.

Atajos: F2 buscar · F4 cliente · F6 descuento · F8 poner en espera · F9 cobrar · Esc limpiar la búsqueda.
En la búsqueda, «3*7751234567895» agrega 3 unidades de ese código. La lectora de códigos de barras escribe el
código y un Enter: se agrega solo.
"""

import re
from datetime import datetime, timedelta

import flet as ft

from nucleo import config, documentos, rubros, sunat, ventas
from nucleo.utils import cantidad, coincide, numero, plural, redondear

from . import estilo
from .electronicos import estado_envio
from .estilo import Marca, accion, actualizar, boton, campo, con_evento, secundario, tarea

MAX_TARJETAS = 60
EPS = 1e-9


class Vender:
    def __init__(self, app):
        self.app = app
        self.db = app.db
        self.carrito = []
        self.descuento = 0.0
        self.cliente = self.db.cliente(config.CLIENTE_VARIOS)
        self.tipo = app.ajustes.get("comprobante_defecto") or "nota"
        self.en_espera = []
        self.categoria = None
        self.productos = []
        self.imagenes = {}
        self.almacen_id = self.db.almacen_de_venta()

        self.buscar = campo(None, pista="Buscar producto o escanear código de barras  (F2)",
                            icono=ft.Icons.QR_CODE_SCANNER, expand=True, autofocus=True,
                            on_change=con_evento(lambda e: self.pintar_productos()), on_submit=tarea(self._enter))
        self.categorias = ft.Row(scroll=ft.ScrollMode.AUTO, spacing=6)
        self.grilla = ft.GridView(max_extent=196, child_aspect_ratio=1.12, spacing=10, run_spacing=10, expand=True,
                                  padding=ft.Padding.only(bottom=8))
        self.nota_grilla = secundario("", 11.5)
        self.boton_espera = boton("En espera", ft.Icons.PAUSE_CIRCLE_OUTLINE, accion(self._recuperar), tipo="secundario")
        self.subtitulo = secundario("", 13)
        self.zonas = {}

        def z(clave, control):
            return estilo.zona(self.zonas, clave, control)
        izquierda = ft.Container(ft.Column([
            estilo.encabezado("Punto de venta", self.subtitulo, [z("acciones", ft.Row([
                self.boton_espera,
                boton("Cotizar", ft.Icons.REQUEST_QUOTE_OUTLINED, tarea(self._cotizar),
                      tooltip="PDF de cotización con los productos de la venta actual")], spacing=8))]),
            z("buscar", ft.Row([self.buscar], spacing=10)),
            z("categorias", self.categorias),
            z("grilla", ft.Container(self.grilla, expand=True)),
            self.nota_grilla,
        ], spacing=12, expand=True), padding=ft.Padding.only(left=24, right=16, top=20, bottom=10), expand=True)

        # Panel de la venta
        tipos = [(k, v.split(" ")[0]) for k, v in config.COMPROBANTES.items()
                 if not (k == "factura" and app.ajustes.get("sunat_activo") and app.ajustes.get("sunat_regimen") == "nrus")]
        if self.tipo not in dict(tipos):
            self.tipo = "boleta"
        self.tipo_selector = estilo.segmentos(tipos, self.tipo, self._cambiar_tipo)
        self.sunat_chip = ft.Container()
        self.cliente_caja = ft.Container()
        self.aviso_caja = ft.Container()
        self.lista = ft.ListView(spacing=0, expand=True)
        self.totales = ft.Column(spacing=4)
        self.total_texto = ft.Text("", size=30, weight=ft.FontWeight.W_800)
        self.boton_cobrar = ft.Container(
            ft.Row([ft.Icon(ft.Icons.PAYMENTS_OUTLINED, color="#FFFFFF", size=22),
                    ft.Text("Cobrar", size=17, weight=ft.FontWeight.W_700, color="#FFFFFF"),
                    ft.Text("F9", size=12, color=ft.Colors.with_opacity(0.75, "#FFFFFF"))],
                   alignment=ft.MainAxisAlignment.CENTER, spacing=10),
            height=54, border_radius=12, bgcolor=Marca.boton, ink=True, on_click=accion(self.cobrar))
        derecha = ft.Container(ft.Column([
            z("tipo", ft.Row([ft.Column([ft.Text("Venta actual", size=17, weight=ft.FontWeight.W_700),
                                         self.sunat_chip], spacing=3, tight=True, expand=True),
                              self.tipo_selector], vertical_alignment=ft.CrossAxisAlignment.CENTER)),
            z("cliente", self.cliente_caja),
            self.aviso_caja,
            z("lista", ft.Container(self.lista, expand=True, border_radius=10, bgcolor=ft.Colors.SURFACE_CONTAINER_LOW,
                                    padding=ft.Padding.symmetric(horizontal=4, vertical=2))),
            z("total", ft.Column([
                self.totales,
                ft.Row([ft.Text("TOTAL", size=15, weight=ft.FontWeight.W_700, expand=True), self.total_texto]),
            ], spacing=10)),
            z("cobrar", self.boton_cobrar),
            z("opciones", ft.Row([boton("Descuento", ft.Icons.DISCOUNT_OUTLINED, accion(self._descuento_global), "fantasma",
                          tooltip="Descuento a toda la venta (F6)"),
                    ft.Container(expand=True),
                    boton("En espera", ft.Icons.PAUSE_CIRCLE_OUTLINE, accion(self._poner_en_espera), "fantasma",
                          tooltip="Guardar la venta para atender a otro cliente (F8)"),
                    boton("Vaciar", ft.Icons.DELETE_SWEEP_OUTLINED, accion(self._vaciar), "fantasma")], spacing=0)),
        ], spacing=10, expand=True), width=440, bgcolor=ft.Colors.SURFACE,
            padding=ft.Padding.only(left=18, right=18, top=20, bottom=12),
            border=ft.Border(left=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT)))
        self.control = ft.Row([izquierda, derecha], spacing=0, expand=True,
                              vertical_alignment=ft.CrossAxisAlignment.STRETCH)

    # ── Datos ──

    def al_mostrar(self):
        self.recargar()
        self.app.page.run_task(self._enfocar)

    def recargar(self):
        self.almacen_id = self.db.almacen_de_venta()
        self.productos = self.db.productos(activos=True, almacen_id=self.almacen_id)
        self.modulos = config.modulos_activos(self.app.ajustes)
        if "variantes" in self.modulos:       # el modelo muestra el stock de todas sus tallas y colores
            stock = rubros.stock_de_modelos(self.db)
            for p in self.productos:
                if p["tipo"] == "modelo":
                    p["stock"], p["variantes"] = stock.get(p["id"], (0, 0))
        cliente = self.db.cliente(self.cliente["id"]) if self.cliente else None
        self.cliente = cliente if cliente and cliente["activo"] else self.db.cliente(config.CLIENTE_VARIOS)
        almacen = self.db.almacen(self.almacen_id)
        n_almacenes = len(self.db.almacenes(activos=True))
        self.subtitulo.value = (f"{len(self.productos)} productos" +
                                (f" · stock de {almacen['nombre']}" if n_almacenes > 1 and almacen else ""))
        actualizar(self.subtitulo)
        self._pintar_categorias()
        self.pintar_productos()
        self.pintar_venta()

    async def enfocar(self):
        await self._enfocar()

    async def _enfocar(self):
        try:
            await self.buscar.focus()
        except Exception:
            pass

    def hay_venta(self):
        return bool(self.carrito)

    def _permitir_negativo(self):
        return bool(self.app.ajustes.get("permitir_stock_negativo"))

    # ── Catálogo ──

    def _pintar_categorias(self):
        usadas = {}
        for p in self.productos:
            if p["categoria_id"]:
                usadas[p["categoria_id"]] = (p["categoria"], p["color"])
        if self.categoria not in usadas:
            self.categoria = None
        chips = [estilo.chip("Todos", self.categoria is None, accion(self._filtrar_categoria, None))]
        for cid, (nombre, color) in sorted(usadas.items(), key=lambda x: x[1][0].lower()):
            chips.append(estilo.chip(nombre, self.categoria == cid, accion(self._filtrar_categoria, cid),
                                     color or None))
        self.categorias.controls = chips
        self.categorias.visible = len(chips) > 2
        actualizar(self.categorias)

    def _filtrar_categoria(self, categoria_id):
        self.categoria = categoria_id
        self._pintar_categorias()
        self.pintar_productos()

    def _filtrados(self):
        texto_ = (self.buscar.value or "").strip()
        texto_ = re.sub(r"^\d+(?:[.,]\d+)?\s*[*xX]\s*", "", texto_)
        resultado = []
        con_variantes = "variantes" in getattr(self, "modulos", [])
        for p in self.productos:
            if self.categoria and p["categoria_id"] != self.categoria:
                continue
            if con_variantes and not texto_ and p.get("modelo_id"):
                continue        # sin búsqueda, las tallas y colores se eligen desde su modelo
            if texto_ and not coincide(texto_, p["nombre"], p["codigo"], p["barras"], p["marca"], p["categoria"],
                                       rubros.texto_busqueda(p)):
                continue
            resultado.append(p)
        return resultado

    def pintar_productos(self):
        filtrados = self._filtrados()
        tarjetas = [self._tarjeta(p) for p in filtrados[:MAX_TARJETAS]]
        if not self.productos:
            self.grilla.controls = []
            self.nota_grilla.value = ""
            contenido = estilo.estado_vacio(ft.Icons.INVENTORY_2_OUTLINED, "Aún no hay productos",
                                            "Registra tus productos en la sección Productos (o impórtalos desde Excel) "
                                            "para empezar a vender.",
                                            [boton("Ir a Productos", ft.Icons.ARROW_FORWARD,
                                                   accion(self.app.ir, "productos"), "primario")]
                                            if self.app.puede("productos") else None)
            self.grilla.controls = [contenido]
        elif not tarjetas:
            self.grilla.controls = []
            self.nota_grilla.value = "Ningún producto coincide con la búsqueda."
        else:
            self.grilla.controls = tarjetas
            self.nota_grilla.value = (f"Mostrando {MAX_TARJETAS} de {len(filtrados)}: escribe para filtrar."
                                      if len(filtrados) > MAX_TARJETAS else "")
        actualizar(self.grilla, self.nota_grilla)

    def _imagen(self, producto):
        if not producto["tiene_imagen"]:
            return None
        if producto["id"] not in self.imagenes:
            self.imagenes[producto["id"]] = self.db.imagen(producto["id"])
        return self.imagenes[producto["id"]]

    def _tarjeta(self, p):
        moneda = self.app.moneda
        if p["tipo"] == "servicio":
            insignia = estilo.insignia("Servicio", estilo.CIAN, tam=10.5)
        elif p["tipo"] == "modelo":
            insignia = estilo.insignia(f"{cantidad(p['stock'])} u. · {p.get('variantes', 0)} var.",
                                       estilo.VIOLETA if p["stock"] > EPS else estilo.ROJO, tam=10.5)
        elif p["stock"] <= EPS:
            insignia = estilo.insignia("Agotado", estilo.ROJO, tam=10.5)
        elif p["stock_min"] and p["stock"] <= p["stock_min"]:
            insignia = estilo.insignia(f"{cantidad(p['stock'])} {p['unidad']}", estilo.AMBAR, tam=10.5)
        else:
            insignia = estilo.insignia(f"{cantidad(p['stock'])} {p['unidad']}", estilo.GRIS, tam=10.5)
        agotado = p["tipo"] in ("producto", "modelo") and p["stock"] <= EPS and not self._permitir_negativo()
        color = p["color"] or Marca.primario
        tarjeta = ft.Container(ft.Column([
            ft.Row([estilo.miniatura(p["nombre"], self._imagen(p), color, 42), ft.Container(expand=True), insignia],
                   vertical_alignment=ft.CrossAxisAlignment.START),
            ft.Text(p["nombre"], size=13, weight=ft.FontWeight.W_600, max_lines=2, overflow=ft.TextOverflow.ELLIPSIS),
            ft.Container(expand=True),
            ft.Row([ft.Text(f"{moneda} {p['precio']:,.2f}", size=15.5, weight=ft.FontWeight.W_800,
                            color=ft.Colors.PRIMARY),
                    ft.Container(expand=True),
                    secundario(p["codigo"], 10.5)]),
        ], spacing=6), padding=12, border_radius=12, bgcolor=ft.Colors.SURFACE, ink=True,
            opacity=0.55 if agotado else 1, on_click=accion(self.agregar, p),
            border=ft.Border(top=ft.BorderSide(3, color), left=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT),
                             right=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT),
                             bottom=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT)),
            tooltip=f"{p['nombre']}\n{p['categoria'] or 'Sin categoría'} · {p['codigo']}"
                    + (f" · {p['ubicacion']}" if p["ubicacion"] else ""))
        return tarjeta

    async def _enter(self, _=None):
        if self.app.guia.activa:     # un Enter durante la guía no cobra ni agrega nada
            return
        texto_ = (self.buscar.value or "").strip()
        if not texto_:
            if self.carrito:
                self.cobrar()
            return
        cuantos = 1.0
        m = re.fullmatch(r"(\d+(?:[.,]\d+)?)\s*[*xX]\s*(.+)", texto_)
        if m:
            cuantos, texto_ = numero(m.group(1), 1.0), m.group(2).strip()
        producto, presentacion = self.db.producto_por_codigo(texto_, self.almacen_id)
        if not producto:
            filtrados = self._filtrados()
            if len(filtrados) == 1:
                producto = filtrados[0]
        if producto:
            self.buscar.value = ""
            actualizar(self.buscar)
            self.agregar(producto, presentacion, cuantos)
            self.pintar_productos()
        else:
            self.app.aviso(f"No se encontró «{texto_}». Elige el producto en la lista.", tipo="aviso")
        await self._enfocar()

    # ── Carrito ──

    def _en_carrito(self, producto_id, excepto=None):
        return sum(l["cantidad"] * l["factor"] for l in self.carrito if l["producto_id"] == producto_id
                   and l is not excepto)

    def _stock_alcanza(self, producto, base_total):
        if producto["tipo"] == "servicio" or self._permitir_negativo():
            return True
        if base_total > producto["stock"] + EPS:
            disponible = max(0.0, producto["stock"])
            self.app.aviso(f"Stock insuficiente de «{producto['nombre']}»: hay {cantidad(disponible)} "
                           f"{producto['unidad']}.", tipo="aviso")
            return False
        return True

    def agregar(self, producto, presentacion=None, cuantos=1.0):
        """Agrega al carrito. Un modelo abre la matriz de tallas y colores; un equipo con serie pide su IMEI; un
        medicamento con receta lo avisa."""
        producto = next((p for p in self.productos if p["id"] == producto["id"]), producto)
        ajustes = self.app.ajustes
        if producto.get("tipo") == "modelo":
            self._elegir_variante(producto)
            return
        if rubros.requiere_receta(producto, ajustes) and not any(l["producto_id"] == producto["id"]
                                                                  for l in self.carrito):
            self.app.aviso(f"{producto['nombre']} requiere receta médica: pídela al cliente", tipo="aviso",
                           duracion=5000)
        if rubros.requiere_serie(producto, ajustes) and not presentacion:
            self._pedir_serie(producto)
            return
        self._agregar(producto, presentacion, cuantos)

    def _agregar(self, producto, presentacion=None, cuantos=1.0, serie=None):
        producto = next((p for p in self.productos if p["id"] == producto["id"]), producto)
        presentacion_id = presentacion["id"] if presentacion else None
        factor = float(presentacion["factor"]) if presentacion else 1.0
        linea = next((l for l in self.carrito if l["producto_id"] == producto["id"]
                      and l["presentacion_id"] == presentacion_id), None)
        nueva = (linea["cantidad"] if linea else 0) + cuantos
        if not self._stock_alcanza(producto, self._en_carrito(producto["id"], linea) + nueva * factor):
            return
        if linea:
            linea["cantidad"] = nueva
            if serie:
                linea.setdefault("series", []).append(serie)
            self._precio_automatico(linea)
            self.carrito.remove(linea)
            self.carrito.insert(0, linea)
        else:
            decimales = producto["unidad"].upper() in self.db.unidades_con_decimales() and not presentacion
            linea = {"producto": producto, "producto_id": producto["id"], "presentacion_id": presentacion_id,
                     "descripcion": producto["nombre"] + (f" ({presentacion['nombre']})" if presentacion else ""),
                     "unidad": presentacion["nombre"] if presentacion else producto["unidad"], "factor": factor,
                     "cantidad": nueva, "precio": 0.0, "descuento": 0.0, "impuesto": producto["impuesto"],
                     "manual": False, "decimales": decimales, "presentacion": presentacion,
                     "series": [serie] if serie else []}
            self._precio_automatico(linea)
            self.carrito.insert(0, linea)
        self.pintar_venta()

    def _precio_automatico(self, linea):
        if not linea["manual"]:
            linea["precio"] = ventas.precio_para(linea["producto"], linea["cantidad"] * linea["factor"],
                                                 linea["presentacion"])
            lista = self.cliente.get("lista_id") if "listas" in config.modulos_activos(self.app.ajustes) else None
            if lista:      # la lista de precios del cliente (distribuidora)
                linea["precio"] = rubros.precio_en_lista(self.db, lista, linea["producto"], linea["precio"],
                                                         {} if linea["presentacion"] else None)

    # ── Tallas, series ──

    def _elegir_variante(self, modelo):
        """Matriz talla × color con el stock de cada combinación; tocar una celda la agrega."""
        app = self.app
        tallas, colores, celdas = rubros.matriz(self.db, modelo["id"])
        if not celdas:
            app.aviso("Este modelo aún no tiene tallas y colores: créalos en su ficha (Productos)", tipo="aviso")
            return
        stock = {p["id"]: p["stock"] for p in self.productos}

        def elegir(variante):
            app.cerrar_dialogo()
            self.agregar(variante)

        filas = [ft.Row([ft.Container(width=110)] + [ft.Container(ft.Text(t, size=13, weight=ft.FontWeight.W_700),
                                                                  width=74, alignment=ft.Alignment.CENTER)
                                                     for t in tallas], spacing=6)]
        for color in colores:
            celdas_fila = [ft.Container(ft.Text(color or "—", size=13, weight=ft.FontWeight.W_600), width=110)]
            for talla in tallas:
                v = celdas.get((talla, color))
                if not v:
                    celdas_fila.append(ft.Container(width=74))
                    continue
                cuanto = stock.get(v["id"], v["stock"])
                hay = cuanto > EPS or self._permitir_negativo()
                celdas_fila.append(ft.Container(
                    ft.Column([ft.Text(cantidad(cuanto), size=16, weight=ft.FontWeight.W_800,
                                       color=estilo.VERDE if cuanto > EPS else estilo.ROJO),
                               ft.Text("en stock" if cuanto > EPS else "agotado", size=9.5,
                                       color=ft.Colors.ON_SURFACE_VARIANT)], spacing=0,
                              horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                    width=74, height=56, border_radius=10, alignment=ft.Alignment.CENTER, ink=hay,
                    bgcolor=estilo.suave(estilo.VERDE if cuanto > EPS else estilo.ROJO, 0.08),
                    border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT), opacity=1 if hay else 0.5,
                    on_click=accion(elegir, v) if hay else None, tooltip=f"{v['nombre']} · {v['codigo']}"))
            filas.append(ft.Row(celdas_fila, spacing=6))
        app.dialogo(modelo["nombre"], ft.Column([
            secundario(f"{app.dinero(modelo['precio'])} · toca la talla y el color", 12.5),
            ft.Column(filas, spacing=6, scroll=ft.ScrollMode.AUTO)], tight=True, spacing=12), [
            boton("Cerrar", on_click=accion(app.cerrar_dialogo), tipo="fantasma")],
            ancho=min(860, 150 + 80 * len(tallas)), icono=ft.Icons.CHECKROOM)

    def _pedir_serie(self, producto):
        """Número de serie o IMEI (se puede escanear) antes de agregar el equipo."""
        app = self.app
        serie = campo("Número de serie o IMEI", autofocus=True, max_length=40, icono=ft.Icons.QR_CODE_SCANNER)
        en_carrito = [s.upper() for l in self.carrito for s in l.get("series") or []]

        async def aceptar(_=None):
            valor = (serie.value or "").strip()
            if len(valor) < 3:
                serie.error = "Escribe o escanea el número"
            elif valor.upper() in en_carrito:
                serie.error = "Ya está en esta venta"
            elif (vendida := rubros.serie_vendida(self.db, valor, producto["id"])):
                serie.error = f"Ya se vendió en {vendida}"
            else:
                app.cerrar_dialogo()
                self._agregar(producto, serie=valor)
                self.app.page.run_task(self._enfocar)
                return
            actualizar(serie)

        serie.on_submit = tarea(aceptar)
        meses = int(rubros.atributos(producto).get("garantia_meses") or 0)
        app.dialogo(producto["nombre"], ft.Column([
            secundario("Escanea o escribe la serie del equipo: queda en el comprobante y sirve para su garantía"
                       + (f" ({meses} meses)." if meses else "."), 12.5), serie], tight=True, spacing=12), [
            boton("Cancelar", on_click=accion(app.cerrar_dialogo), tipo="fantasma"),
            boton("Agregar", ft.Icons.CHECK, tarea(aceptar), "primario")], ancho=460,
            icono=ft.Icons.QR_CODE_SCANNER)

    def _cambiar_cantidad(self, linea, delta):
        if linea.get("series"):          # cada unidad lleva su serie: sumar pide otra, restar quita la última
            if delta > 0:
                self._pedir_serie(linea["producto"])
                return
            linea["series"].pop()
        nueva = redondear(linea["cantidad"] + delta, 3)
        if nueva <= 0:
            self.carrito.remove(linea)
        else:
            base = self._en_carrito(linea["producto_id"], linea) + nueva * linea["factor"]
            if delta > 0 and not self._stock_alcanza(linea["producto"], base):
                return
            linea["cantidad"] = nueva
            self._precio_automatico(linea)
        self.pintar_venta()

    def _quitar(self, linea):
        if linea in self.carrito:
            self.carrito.remove(linea)
        self.pintar_venta()

    def _vaciar(self):
        if not self.carrito:
            return

        def vaciar():
            self._reiniciar()
            self.app.page.run_task(self._enfocar)
        self.app.confirmar("¿Vaciar la venta?", "Se quitan todos los productos de la venta actual.", "Vaciar", vaciar,
                           icono=ft.Icons.DELETE_SWEEP_OUTLINED)

    def _reiniciar(self):
        self.carrito = []
        self.descuento = 0.0
        self.cliente = self.db.cliente(config.CLIENTE_VARIOS)
        self.tipo = self.app.ajustes.get("comprobante_defecto") or "nota"
        self.tipo_selector.selected = [self.tipo]
        actualizar(self.tipo_selector)
        self.pintar_venta()

    def totales_actuales(self):
        monto = self.app.ajustes.get("icbper_monto")
        items = [dict(l, icbper=ventas.icbper_linea(l["cantidad"], l["factor"], l["producto"].get("icbper"), monto))
                 for l in self.carrito]
        return ventas.calcular(items, self.descuento, ventas.tasa_venta(self.app.ajustes),
                               self.app.ajustes.get("precios_incluyen_impuesto"))

    def _pintar_sunat(self):
        """Indica si el comprobante elegido sale como electrónico (y si es en modo de prueba)."""
        ajustes = self.app.ajustes
        if sunat.es_electronico(self.tipo, ajustes):
            prueba = ajustes.get("sunat_proveedor") == "prueba"
            self.sunat_chip.content = estilo.insignia("Electrónica · modo de prueba" if prueba else "Electrónica · SUNAT",
                                                      estilo.AMBAR if prueba else estilo.VERDE,
                                                      ft.Icons.SCIENCE_OUTLINED if prueba else ft.Icons.VERIFIED_OUTLINED,
                                                      tam=10.5)
        else:
            self.sunat_chip.content = None
        actualizar(self.sunat_chip)

    def pintar_venta(self):
        moneda = self.app.moneda
        self._pintar_cliente()
        self._pintar_aviso_caja()
        filas = []
        for linea in self.carrito:
            importe = ventas.importe_item(linea)
            detalle = f"{moneda} {linea['precio']:,.2f} / {linea['unidad']}"
            if linea["descuento"]:
                detalle += f" · desc. {linea['descuento']:,.2f}"
            if linea.get("series"):
                detalle += " · S/N " + ", ".join(linea["series"])
            if linea["producto"].get("precio_mayor") and not linea["manual"] and not linea["presentacion"] and \
                    linea["precio"] == linea["producto"]["precio_mayor"]:
                detalle += " · por mayor"
            filas.append(ft.Container(ft.Row([
                ft.Column([ft.Text(linea["descripcion"], size=13, weight=ft.FontWeight.W_600, max_lines=2,
                                   overflow=ft.TextOverflow.ELLIPSIS),
                           secundario(detalle, 11.5, max_lines=1)], spacing=1, expand=True, tight=True),
                ft.Row([
                    estilo.boton_icono(ft.Icons.REMOVE, "Quitar uno", accion(self._cambiar_cantidad, linea, -1), 16),
                    ft.Container(ft.Text(cantidad(linea["cantidad"]), size=14, weight=ft.FontWeight.W_700,
                                         text_align=ft.TextAlign.CENTER), width=46, alignment=ft.Alignment.CENTER,
                                 on_click=accion(self._editar_linea, linea), tooltip="Cambiar cantidad, precio o "
                                                                                      "descuento"),
                    estilo.boton_icono(ft.Icons.ADD, "Agregar uno", accion(self._cambiar_cantidad, linea, 1), 16),
                ], spacing=0, tight=True),
                ft.Container(ft.Text(f"{importe:,.2f}", size=13.5, weight=ft.FontWeight.W_700), width=74,
                             alignment=ft.Alignment.CENTER_RIGHT),
                estilo.boton_icono(ft.Icons.CLOSE, "Quitar de la venta", accion(self._quitar, linea), 16,
                                   ft.Colors.ON_SURFACE_VARIANT),
            ], spacing=4, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                padding=ft.Padding.only(left=10, right=2, top=6, bottom=6), on_click=accion(self._editar_linea, linea),
                border=ft.Border(bottom=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT)), ink=True))
        if not filas:
            filas = [ft.Container(ft.Column([
                ft.Icon(ft.Icons.ADD_SHOPPING_CART, size=40, color=ft.Colors.OUTLINE),
                ft.Text("La venta está vacía", size=14, weight=ft.FontWeight.W_600),
                secundario("Escanea un código de barras o toca un producto de la lista.", 12,
                           text_align=ft.TextAlign.CENTER)],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=6), padding=ft.Padding.only(top=70),
                alignment=ft.Alignment.CENTER)]
        self.lista.controls = filas
        t = self.totales_actuales()
        pct = ventas.tasa_venta(self.app.ajustes)
        lineas = [("Subtotal", t["subtotal"], None)]
        if t["descuento"]:
            lineas.append(("Descuento", -t["descuento"], estilo.ROJO))
        if pct and self.carrito:
            lineas.append((f"Op. gravada · {self.app.ajustes.get('impuesto_nombre') or 'IGV'} {pct:g} %",
                           f"{t['gravado']:,.2f} + {t['impuesto']:,.2f}", None))
        if t["icbper"]:
            lineas.append(("Impuesto a las bolsas (ICBPER)", t["icbper"], None))
        self._pintar_sunat()
        self.totales.controls = [ft.Row([secundario(e, 12.5, expand=True),
                                         ft.Text(v if isinstance(v, str) else f"{moneda} {v:,.2f}", size=13,
                                                 color=c, weight=ft.FontWeight.W_600)]) for e, v, c in lineas]
        self.total_texto.value = f"{moneda} {t['total']:,.2f}"
        unidades = sum(l["cantidad"] for l in self.carrito)
        self.boton_cobrar.opacity = 1 if self.carrito else 0.5
        self.boton_cobrar.tooltip = f"{plural(len(self.carrito), 'producto')} · {cantidad(unidades)} unidades"
        self.boton_espera.content = f"En espera ({len(self.en_espera)})" if self.en_espera else "En espera"
        self.boton_espera.visible = bool(self.en_espera)
        actualizar(self.lista, self.totales, self.total_texto, self.boton_cobrar, self.boton_espera)

    def _pintar_cliente(self):
        c = self.cliente
        varios = c["id"] == config.CLIENTE_VARIOS
        detalle = "Toca para elegir un cliente (F4)" if varios else \
            f"{config.TIPOS_DOC_CLIENTE.get(c['tipo_doc'], 'Doc.')} {c['num_doc']}".strip()
        if not varios and c["saldo"] > 0.004:
            detalle += f" · debe {self.app.dinero(c['saldo'])}"
        if c.get("lista_id") and "listas" in config.modulos_activos(self.app.ajustes):
            nombre = self.db._valor("SELECT nombre FROM listas_precio WHERE id = ? AND activo = 1", (c["lista_id"],))
            if nombre:
                detalle += f" · lista {nombre}"
        self.cliente_caja.content = ft.Container(ft.Row([
            estilo.avatar(c["nombre"], tam=36, color=estilo.GRIS if varios else None),
            ft.Column([ft.Text(c["nombre"], size=13.5, weight=ft.FontWeight.W_600, max_lines=1,
                               overflow=ft.TextOverflow.ELLIPSIS),
                       secundario(detalle, 11.5, max_lines=1)], spacing=0, expand=True, tight=True),
            estilo.boton_icono(ft.Icons.PERSON_ADD_ALT, "Registrar un cliente nuevo", accion(self._nuevo_cliente), 19),
            estilo.boton_icono(ft.Icons.CLOSE, "Volver a «Clientes varios»", accion(self._elegir_cliente_id,
                                                                                   config.CLIENTE_VARIOS), 18)
            if not varios else ft.Container(),
        ], spacing=10), padding=ft.Padding.symmetric(horizontal=10, vertical=6), border_radius=10, ink=True,
            border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT), on_click=accion(self._buscar_cliente))
        actualizar(self.cliente_caja)

    def _pintar_aviso_caja(self):
        if self.app.ajustes.get("exigir_caja_abierta") and not self.app.caja():
            self.aviso_caja.content = ft.Container(ft.Row([
                ft.Icon(ft.Icons.LOCK_OUTLINE, color=estilo.AMBAR, size=20),
                ft.Text("La caja está cerrada", size=13, weight=ft.FontWeight.W_600, expand=True),
                boton("Abrir caja", ft.Icons.LOCK_OPEN, accion(self._abrir_caja), "primario", alto=34)], spacing=10),
                bgcolor=estilo.suave(estilo.AMBAR, 0.12), border_radius=10, padding=ft.Padding.only(left=12, right=8,
                                                                                                   top=6, bottom=6))
            self.aviso_caja.visible = True
        else:
            self.aviso_caja.content = None
            self.aviso_caja.visible = False
        actualizar(self.aviso_caja)

    def _abrir_caja(self):
        from .caja import dialogo_abrir_caja
        dialogo_abrir_caja(self.app, lambda: (self._pintar_aviso_caja(), self.app.actualizar_estado()))

    def _cambiar_tipo(self, e):
        self.tipo = e.control.selected[0]
        self._pintar_sunat()
        if self.tipo == "factura" and self.cliente["tipo_doc"] != "RUC":
            self.app.aviso("La factura necesita un cliente con RUC: elígelo o regístralo.", tipo="info")
            self._buscar_cliente()

    # ── Editar ──

    def _limite_descuento(self, linea_cambiada=None, descuento_linea=0.0, descuento_global=None):
        """El cajero no puede descontar más del máximo configurado (sobre el importe sin descuentos)."""
        if self.app.puede("descuento_libre"):
            return None
        maximo = float(self.app.ajustes.get("descuento_max_pct") or 0)
        bruto = sum(l["cantidad"] * l["precio"] for l in self.carrito)
        descuentos = sum(descuento_linea if l is linea_cambiada else l["descuento"] for l in self.carrito)
        descuentos += self.descuento if descuento_global is None else descuento_global
        if bruto and descuentos / bruto * 100 > maximo + 1e-6:
            return f"Tu cuenta puede descontar hasta {maximo:g} % de la venta"
        return None

    def _editar_linea(self, linea):
        app = self.app
        producto = linea["producto"]
        presentaciones = self.db.presentaciones(producto["id"])
        unidad = ft.Dropdown(label="Vender por", dense=True, text_size=13.5, border_radius=8, expand=True,
                             value=str(linea["presentacion_id"] or ""),
                             options=[ft.DropdownOption(key="", text=f"{producto['unidad']} (unidad)")] +
                             [ft.DropdownOption(key=str(p["id"]), text=f"{p['nombre']} · {cantidad(p['factor'])} "
                                                f"{producto['unidad']}") for p in presentaciones],
                             visible=bool(presentaciones))
        cant = estilo.campo_numero("Cantidad", linea["cantidad"], 3 if linea["decimales"] else 0, autofocus=True,
                                   expand=True)
        precio = estilo.campo_numero(f"Precio unitario ({app.moneda})", linea["precio"], 2, expand=True,
                                     disabled=not app.puede("editar_precios"),
                                     helper=None if app.puede("editar_precios") else "Tu cuenta no cambia precios")
        descuento = estilo.campo_numero(f"Descuento ({app.moneda})", linea["descuento"] or "", 2, expand=True)
        error = ft.Text("", size=12.5, color=estilo.ROJO, visible=False)
        stock = secundario(f"Stock en este almacén: {cantidad(producto['stock'])} {producto['unidad']}"
                           if producto["tipo"] == "producto" else "Servicio: no controla stock", 12)

        async def guardar(_=None):
            nueva = numero(cant.value, 0) or 0
            nuevo_precio = numero(precio.value, linea["precio"])
            nuevo_desc = numero(descuento.value, 0) or 0
            presentacion = next((p for p in presentaciones if str(p["id"]) == (unidad.value or "")), None)
            factor = float(presentacion["factor"]) if presentacion else 1.0
            problema = None
            if nueva <= 0:
                problema = "La cantidad debe ser mayor que cero"
            elif nuevo_precio is None or nuevo_precio < 0:
                problema = "Precio no válido"
            elif nuevo_desc < 0 or nuevo_desc > nueva * nuevo_precio + 1e-9:
                problema = "El descuento no puede superar el importe"
            elif not linea["decimales"] and not presentacion and nueva != int(nueva):
                problema = f"«{producto['unidad']}» se vende en cantidades enteras"
            else:
                problema = self._limite_descuento(linea, nuevo_desc)
            if problema:
                error.value, error.visible = problema, True
                actualizar(error)
                return
            if not self._stock_alcanza(producto, self._en_carrito(producto["id"], linea) + nueva * factor):
                return
            cambio_presentacion = (presentacion["id"] if presentacion else None) != linea["presentacion_id"]
            linea.update(cantidad=nueva, descuento=nuevo_desc, factor=factor, presentacion=presentacion,
                         presentacion_id=presentacion["id"] if presentacion else None,
                         unidad=presentacion["nombre"] if presentacion else producto["unidad"],
                         descripcion=producto["nombre"] + (f" ({presentacion['nombre']})" if presentacion else ""))
            if abs(nuevo_precio - linea["precio"]) > 1e-9 and not cambio_presentacion:
                linea["precio"], linea["manual"] = nuevo_precio, True
            else:
                if cambio_presentacion:
                    linea["manual"] = False
                self._precio_automatico(linea)
            app.cerrar_dialogo()
            self.pintar_venta()
            await self._enfocar()

        def quitar():
            app.cerrar_dialogo()
            self._quitar(linea)

        cant.on_submit = tarea(guardar)
        precio.on_submit = tarea(guardar)
        descuento.on_submit = tarea(guardar)
        app.dialogo(producto["nombre"], ft.Column([
            stock, unidad, ft.Row([cant, precio], spacing=10), descuento, error], tight=True, spacing=12), [
            boton("Quitar", ft.Icons.DELETE_OUTLINE, accion(quitar), "fantasma"),
            boton("Cancelar", on_click=accion(app.cerrar_dialogo), tipo="fantasma"),
            boton("Aplicar", ft.Icons.CHECK, tarea(guardar), "primario")], ancho=440, icono=ft.Icons.EDIT_OUTLINED)

    def _descuento_global(self):
        app = self.app
        if not self.carrito:
            app.aviso("Agrega productos antes de aplicar un descuento", tipo="info")
            return
        subtotal = self.totales_actuales()["subtotal"]
        modo = estilo.segmentos([("monto", f"Monto ({app.moneda})"), ("porcentaje", "Porcentaje (%)")], "monto")
        valor = estilo.campo_numero("Descuento", self.descuento or "", 2, autofocus=True)
        error = ft.Text("", size=12.5, color=estilo.ROJO, visible=False)

        async def aplicar(_=None):
            v = numero(valor.value, 0) or 0
            monto = redondear(subtotal * v / 100) if modo.selected[0] == "porcentaje" else redondear(v)
            problema = "El descuento no puede superar el subtotal" if monto > subtotal or monto < 0 else \
                self._limite_descuento(descuento_global=monto)
            if problema:
                error.value, error.visible = problema, True
                actualizar(error)
                return
            self.descuento = monto
            app.cerrar_dialogo()
            self.pintar_venta()
            await self._enfocar()

        valor.on_submit = tarea(aplicar)
        app.dialogo("Descuento a la venta", ft.Column([
            secundario(f"Subtotal: {app.dinero(subtotal)}. El descuento se reparte entre los productos al calcular el "
                       "impuesto.", 12.5), modo, valor, error], tight=True, spacing=12), [
            boton("Quitar descuento", on_click=accion(self._quitar_descuento), tipo="fantasma"),
            boton("Cancelar", on_click=accion(app.cerrar_dialogo), tipo="fantasma"),
            boton("Aplicar", ft.Icons.CHECK, tarea(aplicar), "primario")], ancho=400, icono=ft.Icons.DISCOUNT_OUTLINED)

    def _quitar_descuento(self):
        self.descuento = 0.0
        self.app.cerrar_dialogo()
        self.pintar_venta()

    # ── Cliente ──

    def _buscar_cliente(self):
        elegir_cliente(self.app, self._elegir_cliente_id)

    def _elegir_cliente(self, cliente):
        self.app.cerrar_dialogo()
        self._elegir_cliente_id(cliente["id"])

    def _elegir_cliente_id(self, cliente_id):
        self.cliente = self.db.cliente(cliente_id)
        if self.carrito:              # otra lista de precios: se recalculan los precios automáticos
            for linea in self.carrito:
                self._precio_automatico(linea)
            self.pintar_venta()
        self._pintar_cliente()
        self.app.page.run_task(self._enfocar)

    def _nuevo_cliente_desde_busqueda(self):
        self.app.cerrar_dialogo()
        self._nuevo_cliente()

    def _nuevo_cliente(self):
        from .contactos import FichaCliente
        FichaCliente(self.app, None, al_guardar=self._elegir_cliente_id).abrir()

    # ── En espera y cotización ──

    def _poner_en_espera(self):
        if not self.carrito:
            return
        self.en_espera.append({"momento": datetime.now(), "carrito": self.carrito, "descuento": self.descuento,
                               "cliente": self.cliente, "tipo": self.tipo,
                               "total": self.totales_actuales()["total"]})
        self.carrito = []
        self._reiniciar()
        self.app.aviso("Venta en espera: recupérala con el botón «En espera»", tipo="info")
        self.app.page.run_task(self._enfocar)

    def _recuperar(self):
        app = self.app
        if not self.en_espera:
            return
        filas = []
        for n, venta in enumerate(self.en_espera):
            filas.append(ft.Container(ft.Row([
                estilo.icono_caja(ft.Icons.PAUSE_CIRCLE_OUTLINE, Marca.primario, 34),
                ft.Column([ft.Text(f"{venta['cliente']['nombre']} · {len(venta['carrito'])} productos", size=13,
                                   weight=ft.FontWeight.W_600),
                           secundario(f"Desde las {venta['momento']:%H:%M}", 11.5)], spacing=0, expand=True),
                ft.Text(app.dinero(venta["total"]), size=14, weight=ft.FontWeight.W_700),
            ], spacing=10), padding=10, border_radius=10, ink=True, on_click=accion(self._retomar, n),
                border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT)))
        app.dialogo("Ventas en espera", ft.Column([
            secundario("Al retomar una, la venta actual (si tiene productos) queda en espera.", 12.5), *filas],
            tight=True, spacing=8, scroll=ft.ScrollMode.AUTO if len(filas) > 6 else None), [
            boton("Cerrar", on_click=accion(app.cerrar_dialogo), tipo="fantasma")], ancho=460,
            icono=ft.Icons.PAUSE_CIRCLE_OUTLINE)

    def _retomar(self, indice):
        self.app.cerrar_dialogo()
        venta = self.en_espera.pop(indice)
        if self.carrito:
            self._poner_en_espera()
        self.carrito, self.descuento, self.tipo = venta["carrito"], venta["descuento"], venta["tipo"]
        self.cliente = self.db.cliente(venta["cliente"]["id"]) or self.db.cliente(config.CLIENTE_VARIOS)
        self.tipo_selector.selected = [self.tipo]
        actualizar(self.tipo_selector)
        self.pintar_venta()

    async def _cotizar(self):
        if not self.carrito:
            self.app.aviso("Agrega productos para cotizar", tipo="info")
            return
        t = self.totales_actuales()
        items = [{"cantidad": l["cantidad"], "unidad": l["unidad"], "descripcion": l["descripcion"],
                  "precio": l["precio"], "descuento": l["descuento"], "total": imp}
                 for l, imp in zip(self.carrito, t["importes"])]
        cliente = None if self.cliente["id"] == config.CLIENTE_VARIOS else self.cliente
        datos = documentos.cotizacion(items, t, cliente, self.app.ajustes, self.app.logo(),
                                      numero=f"COT-{datetime.now():%Y%m%d-%H%M}")
        self.app.abrir_pdf(datos, f"Cotizacion-{datetime.now():%Y%m%d-%H%M%S}")
        self.app.evento("venta.cotizacion", f"{len(items)} productos · {t['total']:.2f}")
        self.app.aviso("Cotización generada (PDF)", tipo="ok", duracion=5000)

    # ── Cobrar ──

    def cobrar(self):
        app = self.app
        if not self.carrito:
            app.aviso("La venta está vacía", tipo="info")
            return
        caja = app.caja()
        if app.ajustes.get("exigir_caja_abierta") and not caja:
            app.aviso("Abre la caja antes de cobrar", tipo="aviso")
            self._abrir_caja()
            return
        if problema := self._limite_descuento():
            app.aviso(problema, tipo="aviso")
            return
        if self.tipo == "factura" and (self.cliente["tipo_doc"] != "RUC" or len(self.cliente["num_doc"] or "") != 11):
            app.aviso("La factura necesita un cliente con RUC", tipo="aviso")
            self._buscar_cliente()
            return
        if sunat.es_electronico(self.tipo, app.ajustes):
            try:   # las reglas de SUNAT antes de cobrar (la fecha de pago del crédito se pide en el cobro)
                sunat.validar_venta(self.tipo, self.cliente, self.totales_actuales()["total"], 0, None, app.ajustes)
            except ValueError as e:
                app.aviso(str(e), tipo="aviso", duracion=7000)
                if "cliente" in str(e).lower():
                    self._buscar_cliente()
                return
        DialogoCobro(self, caja).abrir()

    def venta_registrada(self, venta_id, propina=0.0):
        self._reiniciar()
        self.recargar()
        mostrar_venta_registrada(self.app, venta_id, self._cerrar_exito)

    def _cerrar_exito(self):
        self.app.cerrar_dialogo()
        self.app.page.run_task(self._enfocar)

    def _imprimir(self, venta):
        self.app.imprimir_venta(venta)

    # ── Teclado ──

    async def tecla(self, e):
        if self.app.hay_dialogo():
            return
        if e.key == "F2":
            await self._enfocar()
        elif e.key == "F4":
            self._buscar_cliente()
        elif e.key == "F6":
            self._descuento_global()
        elif e.key == "F8":
            self._poner_en_espera()
        elif e.key in ("F9", "F12"):
            self.cobrar()
        elif e.key == "Escape" and self.buscar.value:
            self.buscar.value = ""
            actualizar(self.buscar)
            self.pintar_productos()


def elegir_cliente(app, al_elegir_id):
    """Diálogo para buscar un cliente por nombre, DNI o RUC (o registrar uno nuevo). Llama a `al_elegir_id(id)`."""
    from .contactos import FichaCliente
    clientes = app.db.clientes(activos=True)
    lista = ft.ListView(spacing=0, height=340)
    buscar = campo(None, pista="Nombre, DNI o RUC", icono=ft.Icons.SEARCH, autofocus=True)

    def elegido(cliente):
        app.cerrar_dialogo()
        al_elegir_id(cliente["id"])

    def pintar(_=None):
        texto_ = buscar.value or ""
        filas = []
        for c in clientes:
            if texto_ and not coincide(texto_, c["nombre"], c["num_doc"], c["telefono"]):
                continue
            detalle = f"{config.TIPOS_DOC_CLIENTE.get(c['tipo_doc'], '')} {c['num_doc']}".strip() or "Sin documento"
            if c["saldo"] > 0.004:
                detalle += f" · debe {app.dinero(c['saldo'])}"
            filas.append(ft.Container(estilo.celda_persona(c["nombre"], detalle, 34),
                                      padding=ft.Padding.symmetric(horizontal=8, vertical=8), border_radius=8,
                                      ink=True, on_click=accion(elegido, c)))
            if len(filas) >= 80:
                break
        lista.controls = filas or [secundario("No hay clientes que coincidan.", 12.5)]
        actualizar(lista)

    async def enter(_=None):
        visibles = [c for c in clientes if coincide(buscar.value or "", c["nombre"], c["num_doc"], c["telefono"])]
        if len(visibles) == 1:
            elegido(visibles[0])

    def nuevo():
        app.cerrar_dialogo()
        FichaCliente(app, None, al_guardar=al_elegir_id).abrir()

    buscar.on_change = con_evento(pintar)
    buscar.on_submit = tarea(enter)
    pintar()
    app.dialogo("Elegir cliente", ft.Column([buscar, lista], tight=True, spacing=10), [
        boton("Nuevo cliente", ft.Icons.PERSON_ADD_ALT, accion(nuevo)),
        boton("Cerrar", on_click=accion(app.cerrar_dialogo), tipo="fantasma")], ancho=480,
        icono=ft.Icons.PEOPLE_OUTLINE)


def mostrar_venta_registrada(app, venta_id, al_cerrar, texto_cerrar="Nueva venta", propina=0.0):
    """Confirmación de una venta: total, vuelto y saldo; si es electrónica la envía a SUNAT y la imprime con su QR
    cuando responde el proveedor (si no, la imprime de inmediato según Ajustes)."""
    venta = ventas.obtener(app.db, venta_id)
    app.evento("venta.registrar", f"{venta['documento']} · {venta['total']:.2f}")
    app.actualizar_estado()
    app.invalidar("panel", "ventas", "caja", "productos", "inventario", "clientes", "electronicos")
    fila = sunat.de_venta(app.db, venta_id)
    estado_sunat = ft.Container()
    if fila:   # comprobante electrónico: se envía ya y se imprime con su QR cuando responde el proveedor
        estado_sunat.content = ft.Row([estilo.girando(16), secundario("Enviando a SUNAT…", 12.5)], spacing=10,
                                      alignment=ft.MainAxisAlignment.CENTER)

        def enviado(f):
            estado_sunat.content = estado_envio(f, centrado=True)
            actualizar(estado_sunat)
            app.actualizar_estado()
            if app.ajustes.get("ticket_abrir"):
                app.imprimir_venta(ventas.obtener(app.db, venta_id))

        app.en_segundo_plano(lambda: sunat.enviar(app.db, fila["id"], app.ajustes), enviado,
                             lambda e: enviado(sunat.de_venta(app.db, venta_id)))
    elif app.ajustes.get("ticket_abrir"):
        app.imprimir_venta(venta)
    vuelto = ft.Column([
        secundario("Vuelto", 14),
        ft.Text(app.dinero(venta["vuelto"]), size=40, weight=ft.FontWeight.W_800, color=estilo.VERDE),
    ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=0) if venta["vuelto"] else ft.Container()
    saldo = estilo.aviso_caja(f"Quedó un saldo de {app.dinero(venta['saldo'])} en la cuenta de "
                              f"{venta['cliente']}.", estilo.AMBAR, ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED) \
        if venta["saldo"] > 0.004 else ft.Container()
    nota_propina = secundario(f"Propina registrada en caja: {app.dinero(propina)}", 12.5) if propina else ft.Container()
    seguir = boton(texto_cerrar, ft.Icons.ADD_SHOPPING_CART, accion(al_cerrar), "primario")
    seguir.autofocus = True
    app.dialogo(f"Venta registrada · {venta['documento']}", ft.Column([
        ft.Text(f"Total cobrado: {app.dinero(venta['total'])}", size=16, weight=ft.FontWeight.W_600,
                text_align=ft.TextAlign.CENTER),
        vuelto, saldo, nota_propina, estado_sunat,
    ], tight=True, spacing=10, horizontal_alignment=ft.CrossAxisAlignment.CENTER), [
        boton("Imprimir comprobante", ft.Icons.PRINT_OUTLINED, accion(app.imprimir_venta, venta)),
        seguir], ancho=420, icono=ft.Icons.CHECK_CIRCLE, color_icono=estilo.VERDE)


class DialogoCobro:
    """Forma de pago, efectivo recibido y vuelto; o venta al crédito con un pago a cuenta."""

    def __init__(self, vender, caja):
        self.v = vender
        self.app = vender.app
        self.caja = caja
        self.totales = vender.totales_actuales()
        self.total = self.totales["total"]
        self.metodo = "efectivo"
        moneda = self.app.moneda
        self.metodos = estilo.segmentos([(k, t) for k, t in config.METODOS_PAGO.items()], "efectivo",
                                        self._cambiar_metodo, 13)
        self.recibido = estilo.campo_numero(f"Efectivo recibido ({moneda})", None, 2, autofocus=True,
                                            text_size=20, on_change=con_evento(lambda e: self._calcular()),
                                            on_submit=tarea(self._confirmar),
                                            hint_text="Vacío = monto exacto")
        self.rapidos = ft.Row(wrap=True, spacing=6, run_spacing=6)
        self.vuelto = ft.Text("", size=26, weight=ft.FontWeight.W_800, color=estilo.VERDE)
        self.referencia = campo("N.° de operación (opcional)", max_length=40, on_submit=tarea(self._confirmar))
        self.a_cuenta = estilo.campo_numero(f"Pago a cuenta en efectivo ({moneda}, opcional)", None, 2,
                                            on_submit=tarea(self._confirmar))
        self.info_credito = secundario("", 12.5)
        self.vence = estilo.SelectorFecha(lambda: self.app.page, (datetime.now() + timedelta(days=30)).date(),
                                          etiqueta_="Fecha de pago del saldo", ancho=200)
        self.notas = campo("Nota en el comprobante (opcional)", max_length=200)
        sugerida = getattr(vender, "propina_sugerida", None)
        self.propina = estilo.campo_numero(f"Propina en efectivo ({moneda}, opcional)", None, 2,
                                           hint_text=f"Sugerida: {sugerida:,.2f}" if sugerida else None,
                                           helper="Entra a la caja como ingreso, aparte del comprobante") \
            if sugerida is not None else None
        self.error = ft.Text("", size=12.5, color=estilo.ROJO, visible=False)
        self.cuerpo = ft.Column(spacing=12, tight=True, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
        self.confirmar_boton = boton("Confirmar venta", ft.Icons.CHECK, tarea(self._confirmar), "primario", alto=42)
        self._pintar_rapidos()

    def _pintar_rapidos(self):
        sugeridos = []
        for base in (1, 5, 10, 20, 50, 100, 200):
            valor = -(-self.total // base) * base
            if valor > self.total and valor not in sugeridos:
                sugeridos.append(valor)
        sugeridos = sorted(set(sugeridos))[:5]
        self.rapidos.controls = [estilo.chip("Exacto", False, accion(self._poner, self.total))] + [
            estilo.chip(f"{self.app.moneda} {v:,.0f}", False, accion(self._poner, v)) for v in sugeridos]

    def _poner(self, valor):
        self.recibido.value = f"{valor:.2f}"
        actualizar(self.recibido)
        self._calcular()

    def _calcular(self):
        recibido = numero(self.recibido.value, None)
        if recibido is None:
            self.vuelto.value = "Monto exacto"
            self.vuelto.color = ft.Colors.ON_SURFACE_VARIANT
        elif recibido + 1e-9 < self.total:
            self.vuelto.value = f"Faltan {self.app.dinero(self.total - recibido)}"
            self.vuelto.color = estilo.ROJO
        else:
            self.vuelto.value = f"Vuelto: {self.app.dinero(recibido - self.total)}"
            self.vuelto.color = estilo.VERDE
        actualizar(self.vuelto)

    def _cambiar_metodo(self, e):
        self.metodo = e.control.selected[0]
        self._pintar()

    def _pintar(self):
        cliente = self.v.cliente
        if self.metodo == "efectivo":
            controles = [self.recibido, self.rapidos, self.vuelto]
            self._calcular()
        elif self.metodo == "credito":
            if cliente["id"] == config.CLIENTE_VARIOS:
                controles = [estilo.aviso_caja("Para vender al crédito elige o registra al cliente.", estilo.AMBAR,
                                               ft.Icons.PERSON_SEARCH),
                             boton("Elegir cliente", ft.Icons.PERSON_SEARCH, accion(self._elegir_cliente))]
            else:
                limite = cliente["limite_credito"]
                self.info_credito.value = (f"{cliente['nombre']} debe {self.app.dinero(cliente['saldo'])}" +
                                           (f" · límite {self.app.dinero(limite)}" if limite else " · sin límite"))
                controles = [self.info_credito, ft.Row([self.a_cuenta, self.vence.control], spacing=10)]
                self.a_cuenta.expand = True
        else:
            controles = [self.referencia]
        self.cuerpo.controls = controles + [c for c in (self.propina, self.notas, self.error) if c]
        actualizar(self.cuerpo)

    def _elegir_cliente(self):
        self.app.cerrar_dialogo()
        self.v._buscar_cliente()

    def abrir(self):
        t = self.totales
        moneda = self.app.moneda
        resumen = ft.Container(ft.Column([
            secundario("Total a cobrar", 13),
            ft.Text(f"{moneda} {self.total:,.2f}", size=36, weight=ft.FontWeight.W_800),
            secundario(f"{plural(len(self.v.carrito), 'producto')} · {self.v.cliente['nombre']} · "
                       f"{config.COMPROBANTES[self.v.tipo]}" + (f" · descuento {t['descuento']:,.2f}"
                                                                 if t["descuento"] else ""), 12),
        ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=2), padding=14, border_radius=12,
            bgcolor=estilo.suave(Marca.primario, 0.08))
        self._pintar()
        self.app.dialogo("Cobrar", ft.Column([resumen, self.metodos, self.cuerpo], tight=True, spacing=14), [
            boton("Cancelar", on_click=accion(self.app.cerrar_dialogo), tipo="fantasma"),
            self.confirmar_boton], ancho=640, icono=ft.Icons.PAYMENTS_OUTLINED)

    async def _confirmar(self, _=None):
        if self.confirmar_boton.disabled:
            return
        app, v = self.app, self.v
        pagos = []
        if self.metodo == "efectivo":
            recibido = numero(self.recibido.value, None)
            recibido = self.total if recibido is None else recibido
            if recibido + 1e-9 < self.total:
                self._error("El efectivo recibido no alcanza. Para dejar saldo, elige «Crédito».")
                return
            pagos.append({"metodo": "efectivo", "monto": recibido, "recibido": recibido})
        elif self.metodo == "credito":
            if v.cliente["id"] == config.CLIENTE_VARIOS:
                self._error("Elige el cliente para vender al crédito")
                return
            cuenta = numero(self.a_cuenta.value, 0) or 0
            if cuenta >= self.total:
                self._error("El pago a cuenta cubre todo: elige «Efectivo»")
                return
            if cuenta > 0:
                pagos.append({"metodo": "efectivo", "monto": cuenta, "recibido": cuenta})
        else:
            pagos.append({"metodo": self.metodo, "monto": self.total, "referencia": self.referencia.value or ""})
        items = [dict({k: l[k] for k in ("producto_id", "descripcion", "unidad", "factor", "cantidad", "precio",
                                          "descuento", "impuesto")}, series=l.get("series") or []) for l in v.carrito]
        self.confirmar_boton.disabled = True
        actualizar(self.confirmar_boton)
        try:
            venta_id = ventas.registrar_venta(
                app.db, items, pagos, cliente_id=v.cliente["id"], tipo=v.tipo, usuario=app.usuario["usuario"],
                almacen_id=v.almacen_id, caja_id=self.caja["id"] if self.caja else None, descuento=v.descuento,
                notas=(self.notas.value or "").strip(), ajustes=app.ajustes,
                vence=self.vence.valor if self.metodo == "credito" else None)
        except ValueError as e:
            self.confirmar_boton.disabled = False
            actualizar(self.confirmar_boton)
            self._error(str(e))
            return
        app.cerrar_dialogo()
        propina = max(0.0, numero(self.propina.value, 0) or 0) if self.propina else 0.0
        if propina and self.caja:
            ventas.movimiento_caja(app.db, self.caja["id"], "ingreso", "Propina", propina, app.usuario["usuario"],
                                   detalle=f"Venta {ventas.obtener(app.db, venta_id)['documento']}")
        if propina:
            v.venta_registrada(venta_id, propina)
        else:
            v.venta_registrada(venta_id)

    def _error(self, texto_):
        self.error.value, self.error.visible = texto_, True
        actualizar(self.error)
