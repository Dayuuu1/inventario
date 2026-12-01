"""Ventas: historial con filtros, detalle del comprobante, reimpresión, cobro de saldos y anulación."""

import flet as ft

from nucleo import config, sunat
from nucleo import ventas as nv
from nucleo.utils import cantidad, coincide, fh_corta, plural

from . import estilo
from .componentes import FiltroPeriodo
from .estilo import Marca, Tabla, accion, actualizar, boton, campo, celda_texto, con_evento, secundario


class Ventas:
    def __init__(self, app):
        self.app = app
        self.db = app.db
        self.lista = []
        self.pendiente = True
        self.subtitulo = secundario("", 13)
        self.periodo = FiltroPeriodo(app, self.refrescar, "hoy")
        self.buscar = campo(None, pista="Comprobante, cliente o vendedor", icono=ft.Icons.SEARCH, expand=True,
                            on_change=con_evento(lambda e: self.pintar()))
        self.estado = estilo.segmentos([("todas", "Todas"), ("emitida", "Emitidas"), ("credito", "Con saldo"),
                                        ("anulada", "Anuladas")], "todas", lambda e: self.pintar())
        self.kpis = {
            "total": estilo.kpi("Total vendido", "—", ft.Icons.POINT_OF_SALE_OUTLINED, Marca.primario),
            "n": estilo.kpi("Comprobantes", "—", ft.Icons.RECEIPT_LONG_OUTLINED, estilo.AZUL),
            "promedio": estilo.kpi("Ticket promedio", "—", ft.Icons.SHOPPING_BAG_OUTLINED, estilo.CIAN),
            "utilidad" if app.puede("ver_costos") else "credito":
                estilo.kpi("Utilidad bruta", "—", ft.Icons.TRENDING_UP, estilo.VERDE) if app.puede("ver_costos")
                else estilo.kpi("Al crédito", "—", ft.Icons.HANDSHAKE_OUTLINED, estilo.AMBAR),
        }
        self.tabla = Tabla([("Comprobante", 150), ("Fecha", 130), ("Cliente", None), ("Vendedor", 100),
                            ("Pago", 140), ("Total", 110, "der"), ("Saldo", 100, "der"), ("Estado", 96, "centro"),
                            ("SUNAT", 46, "centro")],
                           al_tocar=self.detalle, alto_fila=50,
                           vacio=estilo.estado_vacio(ft.Icons.RECEIPT_LONG_OUTLINED, "Sin ventas",
                                                     "No hay ventas en el período elegido.",
                                                     [boton("Nueva venta", ft.Icons.ADD_SHOPPING_CART,
                                                            accion(app.ir, "vender"), "primario")]
                                                     if app.puede("vender") else None))
        acciones = [boton("Nueva venta", ft.Icons.ADD_SHOPPING_CART, accion(app.ir, "vender"), "primario")] \
            if app.puede("vender") else []
        self.zonas = {}

        def z(clave, control):
            return estilo.zona(self.zonas, clave, control)
        self.control = ft.Container(ft.Column([
            estilo.encabezado("Ventas", self.subtitulo, [z("acciones", ft.Row(acciones, spacing=8))] if acciones
                              else []),
            z("kpis", ft.Row(list(self.kpis.values()), spacing=14)),
            z("periodo", self.periodo.control),
            z("filtros", ft.Row([self.buscar, self.estado], spacing=10)),
            z("tabla", self.tabla.control),
        ], spacing=14, expand=True), padding=ft.Padding.symmetric(horizontal=28, vertical=24), expand=True)

    def al_mostrar(self):
        self.refrescar()

    def refrescar(self):
        desde, hasta = self.periodo.rango
        self.lista = nv.listar(self.db, desde, hasta)
        r = nv.resumen(self.db, desde, hasta)
        estilo.fijar_kpi(self.kpis["total"], self.app.dinero(r["total"]),
                         f"Impuesto {self.app.dinero(r['impuesto'])}" if r["impuesto"] else "En el período")
        estilo.fijar_kpi(self.kpis["n"], r["n"], f"{r['anuladas']} anuladas" if r["anuladas"] else "Sin anulaciones")
        estilo.fijar_kpi(self.kpis["promedio"], self.app.dinero(r["promedio"]), "Por comprobante")
        if "utilidad" in self.kpis:
            estilo.fijar_kpi(self.kpis["utilidad"], self.app.dinero(r["utilidad"]), f"Margen {r['margen']:.1f} %")
        else:
            estilo.fijar_kpi(self.kpis["credito"], self.app.dinero(r["credito"]), "Pendiente de cobro")
        actualizar(*self.kpis.values())
        self.pintar()

    def pintar(self):
        texto_ = self.buscar.value or ""
        filtro = self.estado.selected[0]
        filas = []
        for v in self.lista:
            if filtro == "emitida" and v["estado"] != "emitida" or filtro == "anulada" and v["estado"] != "anulada":
                continue
            if filtro == "credito" and (v["estado"] != "emitida" or v["saldo"] <= 0.004):
                continue
            if texto_ and not coincide(texto_, v["documento"], v["cliente"], v["cliente_doc"], v["usuario"]):
                continue
            anulada = v["estado"] == "anulada"
            metodos = [config.METODOS_PAGO.get(m, m) for m in (v["metodos"] or "").split(",") if m]
            if v["saldo"] > 0.004 and not anulada:
                metodos.append("Crédito")
            filas.append((v, [
                ft.Column([ft.Text(v["documento"], size=13, weight=ft.FontWeight.W_600),
                           secundario(config.COMPROBANTES.get(v["tipo"], ""), 11)], spacing=0, tight=True),
                celda_texto(fh_corta(v["fecha"]), secundario_=True), celda_texto(v["cliente"]),
                celda_texto(v["usuario"]), celda_texto(", ".join(metodos) or "—"),
                ft.Text(self.app.dinero(v["total"]), size=13, weight=ft.FontWeight.W_700,
                        style=ft.TextStyle(decoration=ft.TextDecoration.LINE_THROUGH) if anulada else None),
                celda_texto(self.app.dinero(v["saldo"]) if v["saldo"] > 0.004 else "—",
                            color=estilo.AMBAR if v["saldo"] > 0.004 else None),
                estilo.insignia("Anulada" if anulada else "Emitida", estilo.ROJO if anulada else estilo.VERDE),
                self._icono_sunat(v)]))
        self.subtitulo.value = plural(len(filas), "comprobante") + " en la lista"
        actualizar(self.subtitulo)
        self.tabla.filas(filas)

    @staticmethod
    def _icono_sunat(venta):
        """Estado del comprobante electrónico en la lista (vacío si es un documento interno)."""
        from .electronicos import COLORES, ICONOS
        estado = venta.get("sunat_estado")
        if not estado:
            return ft.Container()
        if venta.get("sunat_baja") in ("pendiente", "enviada"):
            estado = "enviado"
        return ft.Icon(ICONOS.get(estado, ft.Icons.CLOUD_OUTLINED), size=18, color=COLORES.get(estado),
                       tooltip=f"SUNAT: {sunat.ESTADOS.get(estado, estado)}")

    def detalle(self, venta):
        DetalleVenta(self.app, venta["id"], self.refrescar).abrir()


class DetalleVenta:
    def __init__(self, app, venta_id, al_cambiar=None):
        self.app = app
        self.venta = nv.obtener(app.db, venta_id)
        self.al_cambiar = al_cambiar

    def abrir(self):
        app, v = self.app, self.venta
        moneda = app.moneda
        anulada = v["estado"] == "anulada"
        items = [ft.Container(ft.Row([
            ft.Column([ft.Text(i["descripcion"], size=13, weight=ft.FontWeight.W_600, max_lines=2),
                       secundario(f"{cantidad(i['cantidad'])} {i['unidad']} × {moneda} {i['precio']:,.2f}"
                                  + (f" · desc. {i['descuento']:,.2f}" if i["descuento"] else "")
                                  + (f" · costo {i['costo'] * i['factor']:,.2f}" if app.puede("ver_costos") else ""),
                                  11.5)], spacing=0, expand=True),
            ft.Text(f"{i['total']:,.2f}", size=13.5, weight=ft.FontWeight.W_700)]),
            padding=ft.Padding.symmetric(vertical=6), border=ft.Border(bottom=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT)))
            for i in v["items"]]
        totales = [("Subtotal", v["subtotal"]), ("Descuento", -v["descuento"]) if v["descuento"] else None,
                   ("Op. gravada", v["gravado"]) if v["impuesto"] else None,
                   (app.ajustes.get("impuesto_nombre") or "IGV", v["impuesto"]) if v["impuesto"] else None,
                   ("Total", v["total"])]
        filas_totales = [ft.Row([ft.Text(e, size=13 if e != "Total" else 15, expand=True,
                                         weight=ft.FontWeight.W_700 if e == "Total" else None),
                                 ft.Text(app.dinero(val), size=13 if e != "Total" else 16,
                                         weight=ft.FontWeight.W_700)]) for e, val in filter(None, totales)]
        pagos = []
        for p in v["pagos"]:
            texto_ = (f"{'Pago' if p['tipo'] == 'venta' else 'Abono'} · {config.METODOS_PAGO.get(p['metodo'], '')}"
                      f" · {fh_corta(p['fecha'])}" + (f" · op. {p['referencia']}" if p["referencia"] else "")
                      + (" · ANULADO" if p["anulado"] else ""))
            pagos.append(ft.Row([secundario(texto_, 12, expand=True),
                                 ft.Text(app.dinero(p["monto"]), size=12.5, weight=ft.FontWeight.W_600)]))
        if v["vuelto"]:
            pagos.append(ft.Row([secundario("Vuelto entregado", 12, expand=True),
                                 ft.Text(app.dinero(v["vuelto"]), size=12.5)]))
        if v["saldo"] > 0.004:
            pagos.append(ft.Row([ft.Text("Saldo pendiente", size=13, weight=ft.FontWeight.W_700, color=estilo.AMBAR,
                                         expand=True),
                                 ft.Text(app.dinero(v["saldo"]), size=13.5, weight=ft.FontWeight.W_700,
                                         color=estilo.AMBAR)]))
        cabecera = [secundario(f"{fh_corta(v['fecha'])} · {v['cliente']}"
                               + (f" ({v['cliente_doc']})" if v["cliente_doc"] else "") + f" · atendió {v['usuario']}",
                               12.5)]
        if app.puede("ver_costos") and not anulada:
            utilidad = v["total"] - v["costo"]
            cabecera.append(secundario(f"Costo {app.dinero(v['costo'])} · utilidad {app.dinero(utilidad)}", 12))
        if anulada:
            cabecera.append(estilo.aviso_caja(f"Anulada por {v['anulada_por']} el {fh_corta(v['anulada'])}: "
                                              f"{v['motivo_anulacion']}", estilo.ROJO, ft.Icons.BLOCK))
        if v.get("notas"):
            cabecera.append(secundario(f"Nota: {v['notas']}", 12))
        from .electronicos import tarjeta_sunat
        bloque_sunat = tarjeta_sunat(app, v, self._cambio)
        if bloque_sunat:
            cabecera.append(bloque_sunat)
        acciones = [boton("Ticket", ft.Icons.PRINT_OUTLINED, accion(self._imprimir, "ticket")),
                    boton("PDF A4", ft.Icons.PICTURE_AS_PDF_OUTLINED, accion(self._imprimir, "a4"))]
        if v["saldo"] > 0.004 and not anulada and app.puede("clientes"):
            acciones.append(boton("Cobrar saldo", ft.Icons.PAYMENTS_OUTLINED, accion(self._cobrar), "tonal"))
        if not anulada and app.puede("anular"):
            acciones.append(boton("Anular", ft.Icons.BLOCK, accion(self._anular), "fantasma"))
        acciones.append(boton("Cerrar", on_click=accion(app.cerrar_dialogo), tipo="primario"))
        app.dialogo(f"{config.COMPROBANTES.get(v['tipo'], '')} {v['documento']}", ft.Column([
            *cabecera, ft.Column(items, spacing=0), ft.Column(filas_totales, spacing=3),
            estilo.separador() if pagos else ft.Container(), ft.Column(pagos, spacing=3),
        ], tight=True, spacing=10, scroll=ft.ScrollMode.AUTO if len(items) + len(pagos) > 9 else None), acciones,
            ancho=560,
            icono=ft.Icons.RECEIPT_LONG_OUTLINED, color_icono=estilo.ROJO if anulada else None)

    def _imprimir(self, formato):
        self.app.imprimir_venta(self.venta, formato)

    def _cobrar(self):
        from .contactos import dialogo_cobro
        self.app.cerrar_dialogo()
        dialogo_cobro(self.app, self.app.db.cliente(self.venta["cliente_id"]), self.venta, self._cambio)

    def _anular(self):
        v = self.venta
        app = self.app
        if v.get("sunat_estado") in ("pendiente", "enviado", "aceptado", "observado"):
            from .electronicos import dialogo_anular_electronico
            app.cerrar_dialogo()
            dialogo_anular_electronico(app, v, self._cambio)
            return

        def anular(motivo):
            nv.anular_venta(app.db, v["id"], app.usuario["usuario"], motivo, app.caja())
            app.evento("venta.anular", f"{v['documento']} · {v['total']:.2f} · {motivo}")
            app.aviso(f"{v['documento']} anulada: el stock volvió al inventario", tipo="ok")
            self._cambio()

        app.cerrar_dialogo()
        efectivo = sum(p["monto"] for p in v["pagos"] if p["metodo"] == "efectivo" and not p["anulado"])
        caja = app.caja()
        nota = ""
        if efectivo and (not caja or caja["id"] != v["caja_id"]):
            nota = (f" Se cobraron {app.dinero(efectivo)} en efectivo en una caja ya cerrada: "
                    + ("se registrará su devolución como egreso de la caja abierta." if caja else
                       "no hay caja abierta para registrar la devolución."))
        app.pedir_motivo(f"Anular {v['documento']}", "Los productos vuelven al stock con su mismo costo y los pagos "
                         "se anulan. La venta queda en el historial marcada como anulada." + nota, anular, "Anular venta")

    def _cambio(self):
        self.app.invalidar("panel", "caja", "clientes", "productos", "inventario")
        self.app.actualizar_estado()
        if self.al_cambiar:
            self.al_cambiar()
