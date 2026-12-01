"""Caja: apertura con monto inicial, ingresos y egresos de efectivo, arqueo por denominación y cierre."""

import json

import flet as ft

from nucleo import config, documentos, ventas
from nucleo.utils import fh_corta, fh_desde, numero, redondear

from . import estilo
from .estilo import Marca, Tabla, accion, actualizar, boton, campo, celda_texto, con_evento, secundario, tarea, tarjeta

COLORES_MOVIMIENTO = {"venta": estilo.VERDE, "cobro": estilo.AZUL, "ingreso": estilo.CIAN, "egreso": estilo.AMBAR,
                      "proveedor": estilo.VIOLETA}
NOMBRES_MOVIMIENTO = {"venta": "Venta", "cobro": "Cobro", "ingreso": "Ingreso", "egreso": "Egreso",
                      "proveedor": "Proveedor"}


def dialogo_abrir_caja(app, al_abrir=None):
    ultima = next((c for c in ventas.cajas(app.db, limite=5) if c["estado"] == "cerrada"), None)
    monto = estilo.campo_numero(f"Monto inicial en efectivo ({app.moneda})", None, 2, autofocus=True,
                                hint_text="Sencillo con el que empiezas", text_size=18)
    notas = campo("Notas (opcional)", max_length=200)
    error = ft.Text("", size=12.5, color=estilo.ROJO, visible=False)

    async def abrir(_=None):
        valor = numero(monto.value, 0) or 0
        try:
            caja_id = ventas.abrir_caja(app.db, app.usuario["usuario"], valor, notas.value or "")
        except ValueError as e:
            error.value, error.visible = str(e), True
            actualizar(error)
            return
        app.evento("caja.abrir", f"Caja {caja_id} · inicial {valor:.2f}")
        app.cerrar_dialogo()
        app.aviso("Caja abierta: ya puedes vender", tipo="ok")
        app.actualizar_estado()
        app.invalidar("caja", "panel")
        if al_abrir:
            al_abrir()

    monto.on_submit = tarea(abrir)
    detalle = (f"La última caja cerró con {app.dinero(ultima['contado'])} contados el {fh_corta(ultima['cerrada'])}."
               if ultima and ultima["contado"] is not None else "Cuenta el efectivo con el que empiezas el turno.")
    app.dialogo("Abrir caja", ft.Column([secundario(detalle, 12.5), monto, notas, error], tight=True, spacing=12), [
        boton("Cancelar", on_click=accion(app.cerrar_dialogo), tipo="fantasma"),
        boton("Abrir caja", ft.Icons.LOCK_OPEN, tarea(abrir), "primario")], ancho=420,
        icono=ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED)


class Caja:
    def __init__(self, app):
        self.app = app
        self.db = app.db
        self.subtitulo = secundario("", 13)
        self.acciones = ft.Row(spacing=8)
        self.contenido = ft.Column(spacing=16, expand=True, scroll=ft.ScrollMode.AUTO)
        self.historial = Tabla([("N.°", 50), ("Apertura", 140), ("Abrió", 110), ("Cierre", 140), ("Ventas", 110, "der"),
                                ("Esperado", 110, "der"), ("Contado", 110, "der"), ("Diferencia", 120, "centro")],
                               al_tocar=self._detalle, alto_fila=44,
                               vacio=estilo.estado_vacio(ft.Icons.HISTORY, "Sin cierres", "Los cierres de caja "
                                                         "aparecerán aquí.", alto=160))
        self.zonas = {}
        self.control = ft.Container(ft.Column([
            estilo.encabezado("Caja", self.subtitulo, [estilo.zona(self.zonas, "acciones", self.acciones)]),
            estilo.zona(self.zonas, "contenido", self.contenido),
        ], spacing=16, expand=True), padding=ft.Padding.symmetric(horizontal=28, vertical=24), expand=True)

    def al_mostrar(self):
        self.refrescar()

    def refrescar(self):
        caja = self.app.caja()
        if caja:
            datos = ventas.resumen_caja(self.db, caja["id"])
            self.subtitulo.value = (f"Caja N.° {caja['id']} abierta por {caja['usuario']} el "
                                    f"{fh_desde(caja['abierta']):%d/%m/%Y a las %H:%M}")
            self.acciones.controls = [
                boton("Ingreso", ft.Icons.ADD, accion(self._movimiento, "ingreso")),
                boton("Egreso", ft.Icons.REMOVE, accion(self._movimiento, "egreso")),
                boton("Arqueo parcial", ft.Icons.PRINT_OUTLINED, accion(self._imprimir, datos),
                      tooltip="Imprime el estado de la caja sin cerrarla"),
                boton("Cerrar caja", ft.Icons.LOCK_OUTLINE, accion(self._cerrar, datos), "primario"),
            ]
            cuerpo = self._abierta(datos)
        else:
            self.subtitulo.value = "La caja está cerrada"
            self.acciones.controls = [boton("Abrir caja", ft.Icons.LOCK_OPEN, accion(self._abrir), "primario")]
            cuerpo = [tarjeta(estilo.estado_vacio(
                ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED, "La caja está cerrada",
                "Ábrela al empezar el turno con el efectivo inicial. Las ventas, cobros, ingresos y egresos se suman "
                "solos y al final cuentas el dinero para cuadrar.",
                [boton("Abrir caja", ft.Icons.LOCK_OPEN, accion(self._abrir), "primario")], alto=260))]
        historial = [c for c in ventas.cajas(self.db, limite=60) if c["estado"] == "cerrada"]
        self.historial.filas([(c, [
            celda_texto(str(c["id"]), secundario_=True), celda_texto(fh_corta(c["abierta"])),
            celda_texto(c["usuario"]), celda_texto(fh_corta(c["cerrada"])), celda_texto(self.app.dinero(c["ventas"])),
            celda_texto(self.app.dinero(c["esperado"] or 0)), celda_texto(self.app.dinero(c["contado"] or 0)),
            self._insignia_diferencia(c["diferencia"] or 0)]) for c in historial])
        self.historial.control.height = min(480, 46 + max(1, len(historial)) * 44 + 120 * (not historial))
        self.historial.control.expand = False
        self.contenido.controls = cuerpo + [ft.Text("Cierres anteriores", size=15, weight=ft.FontWeight.W_700),
                                            self.historial.control]
        actualizar(self.subtitulo, self.acciones, self.contenido)

    def _insignia_diferencia(self, diferencia):
        if abs(diferencia) < 0.005:
            return estilo.insignia("Cuadrada", estilo.VERDE)
        return estilo.insignia(f"{'Sobra' if diferencia > 0 else 'Falta'} {abs(diferencia):,.2f}",
                               estilo.AMBAR if diferencia > 0 else estilo.ROJO)

    def _abierta(self, d):
        app = self.app
        kpis = ft.Row([
            estilo.kpi("Monto inicial", app.dinero(d["monto_inicial"]), ft.Icons.SAVINGS_OUTLINED, estilo.GRIS),
            estilo.kpi("Ventas", app.dinero(d["ventas_total"]), ft.Icons.POINT_OF_SALE_OUTLINED, Marca.primario,
                       f"{d['ventas_n']} comprobantes" + (f" · {d['anuladas']} anuladas" if d["anuladas"] else "")),
            estilo.kpi("Ingresos / egresos", f"+{d['ingresos'] + d['efectivo_cobros']:,.2f} / "
                       f"-{d['egresos'] + d['pagos_proveedores']:,.2f}", ft.Icons.SWAP_VERT, estilo.CIAN,
                       "Cobros, aportes, gastos y pagos"),
            estilo.kpi("Efectivo esperado", app.dinero(d["esperado"]), ft.Icons.PAYMENTS_OUTLINED, estilo.VERDE,
                       "Lo que debe haber en la gaveta"),
        ], spacing=14)
        total_metodos = sum(d["por_metodo"].values()) or 1
        metodos = []
        for metodo, total in sorted(d["por_metodo"].items(), key=lambda x: -x[1]):
            metodos.append(ft.Column([
                ft.Row([ft.Text(config.METODOS_PAGO.get(metodo, metodo), size=13, expand=True),
                        ft.Text(app.dinero(total), size=13, weight=ft.FontWeight.W_700)]),
                ft.ProgressBar(value=total / total_metodos, color=Marca.primario, bgcolor=ft.Colors.SURFACE_CONTAINER,
                               bar_height=6, border_radius=3)], spacing=4))
        if d["ventas_credito"]:
            metodos.append(ft.Row([ft.Text("Al crédito (por cobrar)", size=13, expand=True),
                                   ft.Text(app.dinero(d["ventas_credito"]), size=13, weight=ft.FontWeight.W_700,
                                           color=estilo.AMBAR)]))
        movimientos = []
        for m in reversed(ventas.movimientos_de_caja(self.db, d["caja"]["id"])):
            color = COLORES_MOVIMIENTO.get(m["tipo"], estilo.GRIS)
            movimientos.append(ft.Container(ft.Row([
                estilo.insignia(NOMBRES_MOVIMIENTO.get(m["tipo"], m["tipo"]), color, tam=11),
                ft.Column([ft.Text(m["concepto"], size=12.5, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS,
                                   style=ft.TextStyle(decoration=ft.TextDecoration.LINE_THROUGH)
                                   if m["anulado"] else None),
                           secundario(f"{fh_desde(m['fecha']):%H:%M} · {config.METODOS_PAGO.get(m['metodo'], '')}"
                                      f" · {m['usuario'] or ''}" + (" · ANULADO" if m["anulado"] else ""), 11)],
                          spacing=0, expand=True, tight=True),
                ft.Text(f"{m['monto']:+,.2f}", size=13, weight=ft.FontWeight.W_700,
                        color=estilo.ROJO if m["monto"] < 0 else None)], spacing=10),
                padding=ft.Padding.symmetric(vertical=7),
                border=ft.Border(bottom=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT))))
        return [kpis, ft.Row([
            tarjeta(ft.Column([ft.Text("Por forma de pago", size=15, weight=ft.FontWeight.W_700),
                               *(metodos or [secundario("Aún no hay cobros en esta caja.", 12.5)])], spacing=12),
                    width=360),
            tarjeta(ft.Column([ft.Text("Movimientos de la caja", size=15, weight=ft.FontWeight.W_700),
                               ft.Container(ft.Column(movimientos or [secundario("Sin movimientos todavía.", 12.5)],
                                                      spacing=0, scroll=ft.ScrollMode.AUTO), height=300)],
                              spacing=8), expand=True),
        ], spacing=14, vertical_alignment=ft.CrossAxisAlignment.START)]

    # ── Acciones ──

    def _abrir(self):
        dialogo_abrir_caja(self.app, self._tras_cambio)

    def _tras_cambio(self):
        self.refrescar()
        self.app.actualizar_estado()
        self.app.invalidar("vender", "panel")
        vender = self.app.secciones.get("vender")
        if vender:
            vender.pintar_venta()

    def _movimiento(self, tipo):
        app = self.app
        caja = app.caja()
        if not caja:
            return
        concepto = estilo.desplegable("Concepto", [(c, c) for c in config.CONCEPTOS_CAJA[tipo]],
                                      config.CONCEPTOS_CAJA[tipo][0])
        monto = estilo.campo_numero(f"Monto ({app.moneda})", None, 2, autofocus=True)
        detalle = campo("Detalle (opcional)", max_length=120, hint_text="Ej.: pasajes, recibo de luz N.° 123")
        error = ft.Text("", size=12.5, color=estilo.ROJO, visible=False)

        async def guardar(_=None):
            try:
                ventas.movimiento_caja(app.db, caja["id"], tipo, concepto.value, numero(monto.value, 0) or 0,
                                       app.usuario["usuario"], detalle.value or "")
            except ValueError as e:
                error.value, error.visible = str(e), True
                actualizar(error)
                return
            app.evento(f"caja.{tipo}", f"{concepto.value} · {numero(monto.value, 0):.2f}")
            app.cerrar_dialogo()
            app.aviso("Movimiento registrado", tipo="ok")
            self.refrescar()

        monto.on_submit = tarea(guardar)
        app.dialogo("Ingreso de efectivo" if tipo == "ingreso" else "Egreso de efectivo", ft.Column([
            secundario("Dinero que entra a la caja sin ser una venta (sencillo, aportes)." if tipo == "ingreso" else
                       "Dinero que sale de la caja (gastos, pagos, retiros). Queda registrado con tu usuario.", 12.5),
            concepto, monto, detalle, error], tight=True, spacing=12), [
            boton("Cancelar", on_click=accion(app.cerrar_dialogo), tipo="fantasma"),
            boton("Registrar", ft.Icons.CHECK, tarea(guardar), "primario")], ancho=420,
            icono=ft.Icons.ADD if tipo == "ingreso" else ft.Icons.REMOVE,
            color_icono=estilo.CIAN if tipo == "ingreso" else estilo.AMBAR)

    def _cerrar(self, datos):
        app = self.app
        moneda = app.moneda
        conteo = {}
        campos = []
        for valor in config.DENOMINACIONES:
            c = estilo.campo_numero(None, None, 0, ancho=70, hint_text="0", on_change=con_evento(lambda e: calcular()))
            conteo[valor] = c
            campos.append(ft.Row([ft.Text(f"{moneda} {valor:g}", size=13, width=70,
                                          weight=ft.FontWeight.W_600 if valor >= 10 else None), c,
                                  ft.Text("", size=12, color=ft.Colors.ON_SURFACE_VARIANT, width=80)], spacing=8))
        directo = estilo.campo_numero(f"…o escribe el total contado ({moneda})", None, 2,
                                      on_change=con_evento(lambda e: calcular()))
        esperado = datos["esperado"]
        resumen = ft.Column(spacing=4)
        notas = campo("Observaciones (opcional)", max_length=300, multiline=True, min_lines=1, max_lines=3)

        def contado():
            if (directo.value or "").strip():
                return numero(directo.value, 0) or 0
            return redondear(sum(v * (numero(c.value, 0) or 0) for v, c in conteo.items()))

        def calcular():
            for (valor, c), fila in zip(conteo.items(), campos):
                n = numero(c.value, 0) or 0
                fila.controls[2].value = f"{valor * n:,.2f}" if n else ""
            total = contado()
            diferencia = redondear(total - esperado)
            color = estilo.VERDE if abs(diferencia) < 0.005 else estilo.AMBAR if diferencia > 0 else estilo.ROJO
            resumen.controls = [
                ft.Row([secundario("Efectivo esperado", 13, expand=True),
                        ft.Text(app.dinero(esperado), size=14, weight=ft.FontWeight.W_700)]),
                ft.Row([secundario("Contado", 13, expand=True),
                        ft.Text(app.dinero(total), size=14, weight=ft.FontWeight.W_700)]),
                ft.Row([ft.Text("Cuadra" if abs(diferencia) < 0.005 else "Sobrante" if diferencia > 0 else "Faltante",
                                size=15, weight=ft.FontWeight.W_700, color=color, expand=True),
                        ft.Text(app.dinero(diferencia), size=18, weight=ft.FontWeight.W_800, color=color)]),
            ]
            actualizar(*campos, resumen)

        async def cerrar(_=None):
            total = contado()
            detalle = {str(v): int(numero(c.value, 0) or 0) for v, c in conteo.items() if numero(c.value, 0)}
            diferencia = ventas.cerrar_caja(app.db, datos["caja"]["id"], total, app.usuario["usuario"], detalle,
                                            notas.value or "")
            app.evento("caja.cerrar", f"Caja {datos['caja']['id']} · esperado {esperado:.2f} · contado {total:.2f}")
            app.cerrar_dialogo()
            app.aviso("Caja cerrada" + ("" if abs(diferencia) < 0.005 else
                                        f" con {'sobrante' if diferencia > 0 else 'faltante'} de "
                                        f"{app.dinero(abs(diferencia))}"), tipo="ok" if abs(diferencia) < 0.005
                      else "aviso", duracion=6000)
            self._imprimir(ventas.resumen_caja(app.db, datos["caja"]["id"]))
            self._tras_cambio()

        calcular()
        mitad = len(campos) // 2 + 1
        app.dialogo("Cerrar caja · arqueo", ft.Column([
            secundario("Cuenta los billetes y monedas de la gaveta. Al cerrar se imprime el reporte de cierre.", 12.5),
            ft.Row([ft.Column(campos[:mitad], spacing=6), ft.Column(campos[mitad:], spacing=6)], spacing=24,
                   vertical_alignment=ft.CrossAxisAlignment.START),
            directo, estilo.separador(), resumen, notas], tight=True, spacing=12, scroll=ft.ScrollMode.AUTO), [
            boton("Cancelar", on_click=accion(app.cerrar_dialogo), tipo="fantasma"),
            boton("Cerrar caja", ft.Icons.LOCK_OUTLINE, tarea(cerrar), "primario")], ancho=520,
            icono=ft.Icons.LOCK_OUTLINE)

    def _imprimir(self, datos):
        ancho = int(self.app.ajustes.get("ticket_ancho") or 80)
        pdf = documentos.cierre_caja(datos, self.app.ajustes, self.app.logo(), ancho if ancho in (58, 80) else 80)
        self.app.abrir_pdf(pdf, f"Caja-{datos['caja']['id']}-{'cierre' if datos['caja']['estado'] == 'cerrada' else 'arqueo'}")

    def _detalle(self, caja):
        app = self.app
        d = ventas.resumen_caja(self.db, caja["id"])
        filas = [("Monto inicial", d["monto_inicial"]), ("Ventas en efectivo", d["efectivo_ventas"]),
                 ("Cobros en efectivo", d["efectivo_cobros"]), ("Otros ingresos", d["ingresos"]),
                 ("Egresos", -d["egresos"]), ("Pagos a proveedores", -d["pagos_proveedores"]),
                 ("Efectivo esperado", caja["esperado"] or 0), ("Contado", caja["contado"] or 0)]
        try:
            denominaciones = json.loads(caja["detalle"] or "{}")
        except ValueError:
            denominaciones = {}
        app.dialogo(f"Caja N.° {caja['id']}", ft.Column([
            secundario(f"Abrió {caja['usuario']} el {fh_corta(caja['abierta'])} · cerró {caja['cerrada_por']} el "
                       f"{fh_corta(caja['cerrada'])}", 12.5),
            *[ft.Row([ft.Text(e, size=13, expand=True), ft.Text(app.dinero(v), size=13, weight=ft.FontWeight.W_600)])
              for e, v in filas],
            ft.Row([ft.Text("Diferencia", size=14, weight=ft.FontWeight.W_700, expand=True),
                    self._insignia_diferencia(caja["diferencia"] or 0)]),
            secundario(f"Ventas: {d['ventas_n']} por {app.dinero(d['ventas_total'])}" +
                       (" · conteo: " + ", ".join(f"{n}×{float(v):g}" for v, n in denominaciones.items())
                        if denominaciones else ""), 12),
            secundario(f"Notas: {caja['notas']}", 12) if caja.get("notas") else ft.Container(),
        ], tight=True, spacing=8), [
            boton("Imprimir cierre", ft.Icons.PRINT_OUTLINED, accion(self._imprimir, d)),
            boton("Cerrar", on_click=accion(app.cerrar_dialogo), tipo="primario")], ancho=460,
            icono=ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED)
