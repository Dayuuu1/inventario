"""Panel: el día de un vistazo (ventas, utilidad, inventario), las últimas dos semanas, lo más vendido y lo que
necesita atención (stock bajo, vencimientos, cobros, caja y respaldos)."""

from datetime import timedelta

import flet as ft

from nucleo import compras, config, inventario, restaurante, sunat, ventas
from nucleo.utils import DIAS_CORTOS, ahora, cantidad, fecha_corta, fecha_larga, fh_desde, plural, saludo

from . import estilo
from .estilo import Marca, accion, actualizar, boton, secundario, tarjeta

DIAS_GRAFICO = 14


class Panel:
    def __init__(self, app):
        self.app = app
        self.db = app.db
        self.ventas_visibles = app.puede("ventas")
        self.ver_costos = app.puede("ver_costos")
        self.saludo = estilo.titulo("")
        self.fecha = secundario("", 13)
        if self.ventas_visibles:
            self.kpis = {
                "hoy": estilo.kpi("Ventas de hoy", "—", ft.Icons.POINT_OF_SALE_OUTLINED, Marca.primario),
                "promedio": estilo.kpi("Ticket promedio", "—", ft.Icons.SHOPPING_BAG_OUTLINED, estilo.AZUL),
                "utilidad" if self.ver_costos else "cobrar":
                    estilo.kpi("Utilidad de hoy", "—", ft.Icons.TRENDING_UP, estilo.VERDE) if self.ver_costos else
                    estilo.kpi("Por cobrar", "—", ft.Icons.HANDSHAKE_OUTLINED, estilo.AMBAR),
                "stock": estilo.kpi("Stock bajo / agotado", "—", ft.Icons.WARNING_AMBER_ROUNDED, estilo.AMBAR),
            }
        else:
            self.kpis = {
                "productos": estilo.kpi("Productos con stock", "—", ft.Icons.INVENTORY_2_OUTLINED, Marca.primario),
                "valor": estilo.kpi("Valor del inventario", "—", ft.Icons.SAVINGS_OUTLINED, estilo.VERDE),
                "stock": estilo.kpi("Stock bajo / agotado", "—", ft.Icons.WARNING_AMBER_ROUNDED, estilo.AMBAR),
                "vencer": estilo.kpi("Lotes por vencer", "—", ft.Icons.EVENT_BUSY_OUTLINED, estilo.ROJO),
            }
        self.grafico = ft.Container(height=210, alignment=ft.Alignment.CENTER, content=estilo.girando(22))
        self.metodos = ft.Column(spacing=10)
        self.top = ft.Column(spacing=0)
        self.alertas = ft.Column(spacing=8)
        self.ultimas = ft.Column(spacing=0)
        acciones = []
        if app.puede("productos"):
            acciones.append(boton("Nuevo producto", ft.Icons.ADD, accion(self._nuevo_producto)))
        if app.puede("vender"):
            acciones.append(boton("Nueva venta", ft.Icons.ADD_SHOPPING_CART, accion(app.ir, "vender"), "primario"))
        self.zonas = {}

        def z(clave, control):
            return estilo.zona(self.zonas, clave, control)
        leyenda = [estilo.punto(Marca.primario), secundario("Ventas", 12)]
        if self.ver_costos:
            leyenda += [estilo.punto(estilo.VERDE), secundario("Utilidad", 12)]
        filas = [
            estilo.encabezado("", ft.Column([self.saludo, self.fecha], spacing=2),
                              [z("acciones", ft.Row(acciones, spacing=8))] if acciones else []),
            z("kpis", ft.Row(list(self.kpis.values()), spacing=14)),
            ft.Row([
                z("grafico", tarjeta(ft.Column([
                    ft.Row([ft.Text(f"Ventas de los últimos {DIAS_GRAFICO} días" if self.ventas_visibles else
                                    "Salidas por venta de los últimos 14 días", size=15, weight=ft.FontWeight.W_700),
                            ft.Container(expand=True), *leyenda], spacing=6),
                    self.grafico], spacing=12), expand=True)),
                z("metodos", tarjeta(ft.Column([ft.Text("Formas de pago de hoy", size=15,
                                                        weight=ft.FontWeight.W_700),
                                                self.metodos], spacing=14), width=320,
                                     visible=self.ventas_visibles)),
            ], spacing=14, vertical_alignment=ft.CrossAxisAlignment.START),
            ft.Row([
                z("top", tarjeta(ft.Column([
                    ft.Row([ft.Text("Más vendidos (30 días)", size=15, weight=ft.FontWeight.W_700),
                            ft.Container(expand=True),
                            boton("Reportes", on_click=accion(app.ir, "reportes"), tipo="fantasma", alto=30)
                            if app.puede("reportes") else ft.Container()]),
                    self.top], spacing=8), expand=True)),
                z("alertas", tarjeta(ft.Column([ft.Text("Requiere atención", size=15, weight=ft.FontWeight.W_700),
                                                self.alertas], spacing=12), width=430)),
            ], spacing=14, vertical_alignment=ft.CrossAxisAlignment.START),
        ]
        if self.ventas_visibles:
            filas.append(z("ultimas", tarjeta(ft.Column([
                ft.Row([ft.Text("Últimas ventas", size=15, weight=ft.FontWeight.W_700), ft.Container(expand=True),
                        boton("Ver todas", on_click=accion(app.ir, "ventas"), tipo="fantasma", alto=30)]),
                self.ultimas], spacing=8))))
        self.control = ft.Container(ft.Column(filas, spacing=18, scroll=ft.ScrollMode.AUTO, expand=True),
                                    padding=ft.Padding.symmetric(horizontal=28, vertical=24), expand=True)

    def al_mostrar(self):
        momento = ahora()
        self.saludo.value = f"{saludo(momento)}, {self.app.usuario['nombre'].split()[0]}"
        self.fecha.value = fecha_larga(momento.date()).capitalize() + f" · {self.app.ajustes.get('empresa_nombre')}"
        actualizar(self.saludo, self.fecha)
        self.refrescar()

    def refrescar(self):
        db, app = self.db, self.app
        hoy_ = app.hoy()
        bajos = db.stock_bajo()
        agotados = sum(1 for p in bajos if p["stock"] <= 0)
        estilo.fijar_kpi(self.kpis["stock"], f"{len(bajos) - agotados} / {agotados}",
                         "Bajo el mínimo / sin stock" if bajos else "Todo con stock")
        if self.ventas_visibles:
            r = ventas.resumen(db, hoy_, hoy_)
            ayer = ventas.resumen(db, hoy_ - timedelta(days=1), hoy_ - timedelta(days=1))
            variacion = ""
            if ayer["total"]:
                cambio = (r["total"] - ayer["total"]) / ayer["total"] * 100
                variacion = f" · {'+' if cambio >= 0 else ''}{cambio:.0f} % vs. ayer"
            estilo.fijar_kpi(self.kpis["hoy"], app.dinero(r["total"]), plural(r["n"], "venta") + variacion)
            estilo.fijar_kpi(self.kpis["promedio"], app.dinero(r["promedio"]),
                             f"{r['anuladas']} anuladas hoy" if r["anuladas"] else "Por comprobante")
            if self.ver_costos:
                estilo.fijar_kpi(self.kpis["utilidad"], app.dinero(r["utilidad"]), f"Margen {r['margen']:.1f} %")
            else:
                deuda = sum(v["saldo"] for v in ventas.por_cobrar(db))
                estilo.fijar_kpi(self.kpis["cobrar"], app.dinero(deuda), "Ventas al crédito")
            self._pintar_metodos(ventas.por_metodo(db, hoy_, hoy_))
            self._pintar_ultimas()
        else:
            resumen = inventario.resumen_inventario(db)
            estilo.fijar_kpi(self.kpis["productos"], resumen["con_stock"], f"de {resumen['productos']} productos")
            estilo.fijar_kpi(self.kpis["valor"], app.dinero(resumen["valor_costo"]), "A costo promedio")
            lotes = inventario.por_vencer(db, int(app.ajustes.get("dias_alerta_vencimiento") or 30))
            estilo.fijar_kpi(self.kpis["vencer"], len(lotes), f"{sum(1 for l in lotes if l['dias'] < 0)} vencidos")
        actualizar(*self.kpis.values())
        self._pintar_top()
        self._pintar_alertas(bajos)
        self.app.en_segundo_plano(self._datos_grafico, self._pintar_grafico)

    def _pintar_metodos(self, metodos):
        total = sum(metodos.values()) or 1
        filas = []
        for metodo, monto in metodos.items():
            filas.append(ft.Column([
                ft.Row([ft.Text(config.METODOS_PAGO.get(metodo, metodo), size=13, expand=True),
                        ft.Text(self.app.dinero(monto), size=13, weight=ft.FontWeight.W_700)]),
                ft.ProgressBar(value=monto / total, color=Marca.primario, bgcolor=ft.Colors.SURFACE_CONTAINER,
                               bar_height=6, border_radius=3)], spacing=4))
        caja = self.app.caja()
        estado = ft.Container(ft.Row([
            estilo.punto(estilo.VERDE if caja else estilo.GRIS),
            secundario(f"Caja abierta por {caja['usuario']}" if caja else "Caja cerrada", 12.5, expand=True),
            boton("Ir a caja", on_click=accion(self.app.ir, "caja"), tipo="fantasma", alto=28)
            if self.app.puede("caja") else ft.Container()], spacing=8), padding=ft.Padding.only(top=6))
        self.metodos.controls = (filas or [secundario("Aún no hay cobros hoy.", 12.5)]) + [estado]
        actualizar(self.metodos)

    def _pintar_top(self):
        hoy_ = self.app.hoy()
        top = ventas.mas_vendidos(self.db, hoy_ - timedelta(days=29), hoy_, 8)
        maximo = max([p["total"] for p in top] + [1])
        filas = []
        for n, p in enumerate(top, 1):
            detalle = f"{cantidad(p['cantidad'])} {p['unidad']} · {plural(p['ventas'], 'venta')}"
            if self.ver_costos:
                detalle += f" · utilidad {self.app.dinero(p['total'] - p['costo'])}"
            filas.append(ft.Container(ft.Row([
                ft.Container(ft.Text(str(n), size=12, weight=ft.FontWeight.W_700, color=Marca.primario), width=22),
                ft.Column([ft.Text(p["nombre"], size=13, weight=ft.FontWeight.W_600, max_lines=1,
                                   overflow=ft.TextOverflow.ELLIPSIS),
                           ft.ProgressBar(value=p["total"] / maximo, color=estilo.suave(Marca.primario, 0.55),
                                          bgcolor=ft.Colors.SURFACE_CONTAINER, bar_height=4, border_radius=2),
                           secundario(detalle, 11.5)], spacing=3, expand=True),
                ft.Text(self.app.dinero(p["total"]), size=13.5, weight=ft.FontWeight.W_700)], spacing=10),
                padding=ft.Padding.symmetric(vertical=7),
                border=ft.Border(bottom=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT))))
        self.top.controls = filas or [estilo.estado_vacio(ft.Icons.INSIGHTS, "Aún no hay ventas",
                                                          "Aquí verás los productos que más se venden.", alto=200)]
        actualizar(self.top)

    def _pintar_ultimas(self):
        filas = []
        for v in ventas.listar(self.db, limite=8):
            anulada = v["estado"] == "anulada"
            filas.append(ft.Container(ft.Row([
                estilo.icono_caja(ft.Icons.RECEIPT_LONG_OUTLINED, estilo.ROJO if anulada else Marca.primario, 32),
                ft.Column([ft.Text(f"{v['documento']} · {v['cliente']}", size=13, weight=ft.FontWeight.W_600,
                                   max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                           secundario(f"{fh_desde(v['fecha']):%d/%m %H:%M} · {v['usuario']} · "
                                      f"{plural(v['items'], 'producto')}" + (" · ANULADA" if anulada else ""), 11.5)],
                          spacing=0, expand=True, tight=True),
                ft.Text(self.app.dinero(v["total"]), size=14, weight=ft.FontWeight.W_700,
                        style=ft.TextStyle(decoration=ft.TextDecoration.LINE_THROUGH) if anulada else None)],
                spacing=12), padding=ft.Padding.symmetric(vertical=6), ink=True,
                on_click=accion(self._ver_venta, v),
                border=ft.Border(bottom=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT))))
        self.ultimas.controls = filas or [secundario("Las ventas aparecerán aquí al instante.", 12.5)]
        actualizar(self.ultimas)

    def _ver_venta(self, venta):
        from .ventas import DetalleVenta
        DetalleVenta(self.app, venta["id"], self.refrescar).abrir()

    def _pintar_alertas(self, bajos):
        app, db = self.app, self.db
        alertas = []
        if app.disponible("mesas"):
            r = restaurante.resumen(db)
            if r["ocupadas"] or r["para_llevar"]:
                partes = [f"{r['cuenta']} pidieron la cuenta"] if r["cuenta"] else []
                if r["listos"]:
                    partes.append(f"{plural(r['listos'], 'plato listo', 'platos listos')} para servir")
                partes.append(f"{app.dinero(r['en_mesas'])} en mesas")
                alertas.append((estilo.CIAN if not r["listos"] else estilo.AMBAR, ft.Icons.TABLE_RESTAURANT_OUTLINED,
                                f"{plural(r['ocupadas'], 'mesa ocupada', 'mesas ocupadas')}"
                                + (f" y {r['para_llevar']} para llevar o delivery" if r["para_llevar"] else ""),
                                " · ".join(partes), "mesas"))
        if sunat.activo(app.ajustes) and app.puede("electronicos"):
            r = sunat.contar(db)
            if r["con_problemas"]:
                alertas.append((estilo.ROJO, ft.Icons.GPP_BAD_OUTLINED,
                                f"{plural(r['con_problemas'], 'comprobante electrónico', 'comprobantes electrónicos')} "
                                "con problemas", "SUNAT los rechazó o no se pudieron enviar: revísalos y corrígelos.",
                                "electronicos"))
            if r["pendiente"]:
                vence = r["primer_vencimiento"]
                alertas.append((estilo.ROJO if r["vence_pronto"] else estilo.AMBAR, ft.Icons.CLOUD_UPLOAD_OUTLINED,
                                f"{plural(r['pendiente'], 'comprobante', 'comprobantes')} por enviar a SUNAT",
                                (f"El plazo del más antiguo vence el {fecha_corta(vence)}. " if vence else "")
                                + "Se envían solos cuando hay internet.", "electronicos"))
        agotados = [p for p in bajos if p["stock"] <= 0]
        if agotados:
            alertas.append((estilo.ROJO, ft.Icons.REMOVE_SHOPPING_CART_OUTLINED,
                            f"{plural(len(agotados), 'producto agotado', 'productos agotados')}",
                            ", ".join(p["nombre"] for p in agotados[:3]) + ("…" if len(agotados) > 3 else ""),
                            "inventario"))
        minimos = [p for p in bajos if p["stock"] > 0]
        if minimos:
            alertas.append((estilo.AMBAR, ft.Icons.WARNING_AMBER_ROUNDED,
                            f"{plural(len(minimos), 'producto', 'productos')} bajo el stock mínimo",
                            "Revisa el reporte «Stock bajo y reposición» para armar tu pedido.", "reportes"))
        dias = int(app.ajustes.get("dias_alerta_vencimiento") or 30)
        lotes = inventario.por_vencer(db, dias)
        vencidos = [l for l in lotes if l["dias"] < 0]
        if vencidos:
            alertas.append((estilo.ROJO, ft.Icons.EVENT_BUSY_OUTLINED,
                            f"{plural(len(vencidos), 'lote vencido', 'lotes vencidos')} con stock",
                            "Retíralos de la venta y dales de baja con un ajuste.", "inventario"))
        if len(lotes) > len(vencidos):
            alertas.append((estilo.AMBAR, ft.Icons.EVENT_NOTE_OUTLINED,
                            f"{plural(len(lotes) - len(vencidos), 'lote vence', 'lotes vencen')} en {dias} días",
                            ", ".join(f"{l['producto']} ({l['dias']} d)" for l in lotes if l["dias"] >= 0)[:90],
                            "inventario"))
        if self.ventas_visibles:
            deudas = ventas.por_cobrar(db)
            if deudas:
                total = sum(v["saldo"] for v in deudas)
                antiguas = [v for v in deudas if fh_desde(v["fecha"]).date() < app.hoy() - timedelta(days=30)]
                alertas.append((estilo.AZUL, ft.Icons.HANDSHAKE_OUTLINED, f"{app.dinero(total)} por cobrar",
                                f"{plural(len(deudas), 'venta')} al crédito" +
                                (f" · {len(antiguas)} con más de 30 días" if antiguas else ""), "clientes"))
            caja = app.caja()
            if caja and fh_desde(caja["abierta"]).date() < app.hoy():
                alertas.append((estilo.AMBAR, ft.Icons.LOCK_CLOCK, "La caja sigue abierta desde otro día",
                                f"Abierta el {fh_desde(caja['abierta']):%d/%m a las %H:%M}: ciérrala y cuadra el "
                                "efectivo.", "caja"))
        if app.puede("compras"):
            pendientes = compras.por_pagar(db)
            if pendientes:
                alertas.append((estilo.VIOLETA, ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED,
                                f"{app.dinero(sum(c['saldo'] for c in pendientes))} por pagar a proveedores",
                                f"{plural(len(pendientes), 'compra')} con saldo", "compras"))
        if self.ver_costos:
            perdida = [p for p in db.productos(activos=True) if p["precio"] and p["costo"] > p["precio"]]
            if perdida:
                alertas.append((estilo.ROJO, ft.Icons.PRICE_CHANGE_OUTLINED,
                                f"{plural(len(perdida), 'producto se vende', 'productos se venden')} bajo el costo",
                                ", ".join(p["nombre"] for p in perdida[:3]), "productos"))
        if app.puede("ajustes"):
            ultimo = db.ajuste("respaldo_externo_ultimo")
            if not db.ajuste("respaldo_carpeta"):
                alertas.append((estilo.AZUL, ft.Icons.BACKUP_OUTLINED, "Configura un respaldo externo",
                                "Una copia diaria en USB o disco externo protege tus datos.", "ajustes"))
            elif ultimo and fh_desde(ultimo) < ahora() - timedelta(days=3):
                alertas.append((estilo.AMBAR, ft.Icons.BACKUP_OUTLINED, "El respaldo externo tiene más de 3 días",
                                "¿Está conectada la unidad de respaldo?", "ajustes"))
        filas = []
        for color, icono, titulo_, detalle, destino in alertas:
            permitido = app.puede(destino)
            filas.append(ft.Container(ft.Row([
                estilo.icono_caja(icono, color, 34),
                ft.Column([ft.Text(titulo_, size=13, weight=ft.FontWeight.W_600), secundario(detalle, 12, max_lines=2)],
                          spacing=1, expand=True),
                ft.Icon(ft.Icons.CHEVRON_RIGHT, color=ft.Colors.ON_SURFACE_VARIANT, size=18) if permitido else
                ft.Container()], spacing=12), padding=10, border_radius=10,
                bgcolor=ft.Colors.SURFACE_CONTAINER_LOW, on_click=accion(app.ir, destino) if permitido else None))
        if not filas:
            filas = [ft.Container(ft.Row([estilo.icono_caja(ft.Icons.VERIFIED_OUTLINED, estilo.VERDE, 34),
                                          ft.Text("Todo en orden", size=13.5, weight=ft.FontWeight.W_600)],
                                         spacing=12), padding=10)]
        self.alertas.controls = filas
        actualizar(self.alertas)

    # ── Gráfico ──

    def _datos_grafico(self):
        hoy_ = self.app.hoy()
        desde = hoy_ - timedelta(days=DIAS_GRAFICO - 1)
        datos = ventas.por_dia(self.db, desde, hoy_)
        return [(desde + timedelta(days=i), *datos.get(str(desde + timedelta(days=i)), (0.0, 0.0, 0)))
                for i in range(DIAS_GRAFICO)]

    def _pintar_grafico(self, dias):
        maximo = max([d[1] for d in dias] + [1])
        alto = 150
        hoy_ = self.app.hoy()
        columnas = []
        for dia, total, utilidad, n in dias:
            def barra(valor, color):
                return ft.Container(width=14, height=max(3, alto * valor / maximo) if valor > 0 else 3,
                                    bgcolor=color if valor > 0 else ft.Colors.SURFACE_CONTAINER, border_radius=4)
            barras = [barra(total, Marca.primario)]
            if self.ver_costos:
                barras.append(barra(max(0, utilidad), estilo.VERDE))
            columnas.append(ft.Column([
                secundario(f"{total / 1000:.1f}k" if total >= 1000 else (f"{total:.0f}" if total else ""), 10),
                ft.Row(barras, spacing=3, vertical_alignment=ft.CrossAxisAlignment.END, height=alto,
                       alignment=ft.MainAxisAlignment.CENTER),
                ft.Text(DIAS_CORTOS[dia.weekday()], size=11.5, weight=ft.FontWeight.W_700 if dia == hoy_ else None),
                secundario(dia.strftime("%d/%m"), 10),
            ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=3, expand=True,
                tooltip=f"{dia:%d/%m}: {self.app.dinero(total)} en {plural(n, 'venta')}" +
                        (f" · utilidad {self.app.dinero(utilidad)}" if self.ver_costos else "")))
        self.grafico.content = ft.Row(columnas, spacing=2, vertical_alignment=ft.CrossAxisAlignment.END)
        actualizar(self.grafico)

    def _nuevo_producto(self):
        self.app.ir("productos")
        vista = self.app.secciones.get("productos")
        if vista:
            vista.editar(None)
