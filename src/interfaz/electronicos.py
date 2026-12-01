"""Comprobantes electrónicos (SUNAT): la cola de envío con sus estados y plazos, el detalle de cada comprobante y la
anulación de un comprobante electrónico (nota de crédito o comunicación de baja)."""

import json

import flet as ft

from nucleo import config, sunat
from nucleo.utils import coincide, fecha_corta, fh_corta, plural

from . import estilo
from .componentes import FiltroPeriodo
from .estilo import Marca, Tabla, accion, actualizar, boton, campo, celda_texto, secundario, tarjeta

COLORES = {"pendiente": estilo.AMBAR, "enviado": estilo.AZUL, "aceptado": estilo.VERDE, "observado": estilo.CIAN,
           "rechazado": estilo.ROJO, "error": estilo.ROJO, "anulado": estilo.GRIS}
ICONOS = {"pendiente": ft.Icons.SCHEDULE_SEND_OUTLINED, "enviado": ft.Icons.HOURGLASS_TOP,
          "aceptado": ft.Icons.VERIFIED_OUTLINED, "observado": ft.Icons.FACT_CHECK_OUTLINED,
          "rechazado": ft.Icons.GPP_BAD_OUTLINED, "error": ft.Icons.ERROR_OUTLINE, "anulado": ft.Icons.BLOCK}
FILTROS = [("todos", "Todos"), ("por_enviar", "Por enviar"), ("problemas", "Con problemas"),
           ("aceptados", "Aceptados"), ("bajas", "De baja")]


def insignia_estado(fila, tam=11):
    estado = fila["estado"]
    texto_ = sunat.ESTADOS.get(estado, estado)
    if fila.get("baja_estado") in ("pendiente", "enviada"):
        texto_, estado = "Baja en curso", "enviado"
    return estilo.insignia(texto_, COLORES.get(estado, estilo.GRIS), ICONOS.get(estado), tam=tam)


def estado_envio(fila, centrado=False):
    """Una línea con el estado del envío (diálogo de venta registrada, detalle de la venta)."""
    if not fila:
        return ft.Container()
    estado = fila["estado"]
    color = COLORES.get(estado, estilo.GRIS)
    titulo = {"aceptado": "Aceptado por SUNAT", "observado": "Aceptado por SUNAT con observaciones",
              "enviado": "Enviado: esperando la respuesta de SUNAT",
              "pendiente": "En cola: se enviará solo en cuanto haya conexión",
              "rechazado": "Rechazado por SUNAT", "error": "No se pudo enviar",
              "anulado": "Dado de baja ante SUNAT"}.get(estado, estado)
    if fila.get("proveedor") == "prueba" and estado == "aceptado":
        titulo = "Aceptado en modo de prueba (no se envió a SUNAT)"
    textos = [ft.Text(titulo, size=13, weight=ft.FontWeight.W_600, color=color)]
    if fila.get("mensaje") and estado not in ("aceptado",):
        textos.append(secundario(fila["mensaje"], 11.5, max_lines=3, overflow=ft.TextOverflow.ELLIPSIS))
    return ft.Container(ft.Row([ft.Icon(ICONOS.get(estado, ft.Icons.INFO_OUTLINE), color=color, size=20),
                                ft.Column(textos, spacing=1, tight=True, expand=not centrado)], spacing=10,
                               alignment=ft.MainAxisAlignment.CENTER if centrado else ft.MainAxisAlignment.START),
                        bgcolor=estilo.suave(color, 0.08), border_radius=10,
                        padding=ft.Padding.symmetric(horizontal=12, vertical=10))


def enviar_en_segundo_plano(app, cpe_id, al_terminar=None):
    def terminado(fila):
        app.actualizar_estado()
        app.invalidar("electronicos", "ventas")
        vista = app.seccion_viva("electronicos")
        if vista:
            vista.refrescar()
        if al_terminar:
            al_terminar(fila)
    app.en_segundo_plano(lambda: sunat.enviar(app.db, cpe_id, app.ajustes), terminado)


class Electronicos:
    def __init__(self, app):
        self.app = app
        self.db = app.db
        self.lista = []
        self.subtitulo = secundario("", 13)
        self.aviso = ft.Container()
        self.periodo = FiltroPeriodo(app, self.refrescar, "mes")
        self.buscar = campo(None, pista="Comprobante, cliente o mensaje de SUNAT", icono=ft.Icons.SEARCH, expand=True,
                            on_change=estilo.con_evento(lambda e: self.pintar()))
        self.filtro = estilo.segmentos(FILTROS, "todos", lambda e: self.pintar())
        self.kpis = {
            "aceptados": estilo.kpi("Aceptados", "—", ft.Icons.VERIFIED_OUTLINED, estilo.VERDE),
            "por_enviar": estilo.kpi("Por enviar", "—", ft.Icons.SCHEDULE_SEND_OUTLINED, estilo.AMBAR),
            "problemas": estilo.kpi("Con problemas", "—", ft.Icons.ERROR_OUTLINE, estilo.ROJO),
            "plazo": estilo.kpi("Próximo vencimiento", "—", ft.Icons.EVENT_OUTLINED, estilo.AZUL),
        }
        self.tabla = Tabla([("Comprobante", 170), ("Fecha", 130), ("Cliente", None), ("Total", 110, "der"),
                            ("Estado", 190, "centro"), ("Plazo / respuesta", 230)], al_tocar=self.detalle,
                           alto_fila=52,
                           vacio=estilo.estado_vacio(ft.Icons.CLOUD_DONE_OUTLINED, "Sin comprobantes electrónicos",
                                                     "Las boletas y facturas electrónicas del período aparecerán aquí "
                                                     "con su estado ante SUNAT."))
        acciones = [boton("Enviar pendientes ahora", ft.Icons.CLOUD_UPLOAD_OUTLINED, accion(self.enviar_todo),
                          "primario")]
        if app.puede("ajustes"):
            acciones.insert(0, boton("Configurar", ft.Icons.SETTINGS_OUTLINED, accion(self._configurar)))
        self.zonas = {}

        def z(clave, control):
            return estilo.zona(self.zonas, clave, control)
        self.control = ft.Container(ft.Column([
            estilo.encabezado("Comprobantes SUNAT", self.subtitulo, [z("acciones", ft.Row(acciones, spacing=8))]),
            self.aviso,
            z("kpis", ft.Row(list(self.kpis.values()), spacing=14)),
            z("periodo", self.periodo.control),
            z("filtros", ft.Row([self.buscar, self.filtro], spacing=10)),
            z("tabla", self.tabla.control),
        ], spacing=14, expand=True), padding=ft.Padding.symmetric(horizontal=28, vertical=24), expand=True)

    def al_mostrar(self):
        self.refrescar()

    def _configurar(self):
        self.app.ir("ajustes")
        vista = self.app.secciones.get("ajustes")
        if vista:
            vista.mostrar("facturacion")

    def refrescar(self):
        ajustes = self.app.ajustes
        if not sunat.activo(ajustes):
            self.aviso.content = estilo.aviso_caja(
                "La facturación electrónica está desactivada: las boletas y facturas se emiten como documentos "
                "internos. Actívala en Ajustes › Facturación electrónica.", estilo.AMBAR, ft.Icons.INFO_OUTLINE)
        elif ajustes.get("sunat_proveedor") == "prueba":
            self.aviso.content = estilo.aviso_caja(
                "Modo de prueba: los comprobantes se simulan y NO se envían a SUNAT. Cuando tengas tu cuenta del "
                "proveedor, cámbialo en Ajustes › Facturación electrónica.", estilo.AMBAR, ft.Icons.SCIENCE_OUTLINED)
        else:
            self.aviso.content = None
        desde, hasta = self.periodo.rango
        self.lista = sunat.listar(self.db, desde, hasta)
        resumen = sunat.contar(self.db)
        aceptados = sum(1 for f in self.lista if f["estado"] in ("aceptado", "observado"))
        estilo.fijar_kpi(self.kpis["aceptados"], aceptados, "En el período")
        estilo.fijar_kpi(self.kpis["por_enviar"], resumen["por_enviar"],
                         f"{resumen['vence_pronto']} vencen pronto" if resumen["vence_pronto"] else "En cola")
        estilo.fijar_kpi(self.kpis["problemas"], resumen["con_problemas"],
                         "Errores y rechazos" if resumen["con_problemas"] else "Todo en orden")
        vence = resumen["primer_vencimiento"]
        estilo.fijar_kpi(self.kpis["plazo"], fecha_corta(vence) if vence else "—",
                         "Último día para enviar" if vence else "Nada pendiente")
        actualizar(self.aviso, *self.kpis.values())
        self.pintar()

    def _filtrar(self, f):
        filtro = self.filtro.selected[0]
        return (filtro == "todos" or filtro == "por_enviar" and f["estado"] in ("pendiente", "enviado")
                or filtro == "problemas" and f["estado"] in ("error", "rechazado")
                or filtro == "aceptados" and f["estado"] in ("aceptado", "observado")
                or filtro == "bajas" and (f["estado"] == "anulado" or f["baja_estado"]))

    def pintar(self):
        texto_ = self.buscar.value or ""
        filas = []
        hoy = self.app.hoy()
        for f in self.lista:
            if not self._filtrar(f) or texto_ and not coincide(texto_, f["documento"], f["cliente"], f["mensaje"]):
                continue
            if f["estado"] in ("pendiente", "error"):
                limite = sunat.fecha_limite(f)
                dias = (limite - hoy).days
                plazo = celda_texto(f"Enviar hasta el {fecha_corta(limite)}" + (" (¡hoy!)" if dias <= 0 else ""),
                                    color=estilo.ROJO if dias <= 1 else estilo.AMBAR)
            else:
                plazo = celda_texto(f["mensaje"] or "—", secundario_=True)
            tipo_ = sunat.TIPOS[f["tipo"]][1].replace(" electrónica", "")
            filas.append((f, [
                ft.Column([ft.Text(f["documento"], size=13, weight=ft.FontWeight.W_600),
                           secundario(tipo_ + (f" · modifica {f['referencia']}" if f.get("referencia") else ""), 11)],
                          spacing=0, tight=True),
                celda_texto(fh_corta(f["fecha"]), secundario_=True), celda_texto(f["cliente"] or "—"),
                ft.Text(self.app.dinero(f["total"] or 0), size=13, weight=ft.FontWeight.W_700),
                insignia_estado(f), plazo]))
        self.subtitulo.value = (plural(len(filas), "comprobante electrónico", "comprobantes electrónicos")
                                + " en la lista")
        actualizar(self.subtitulo)
        self.tabla.filas(filas)

    def enviar_todo(self):
        app = self.app
        if not sunat.activo(app.ajustes):
            app.aviso("Activa la facturación electrónica en Ajustes", tipo="aviso")
            return
        sunat.reintentar_todos(self.db)
        app.aviso("Enviando los comprobantes pendientes…", tipo="info")

        def terminado(resumen):
            app.actualizar_estado()
            self.refrescar()
            pendientes = resumen.get("pendiente", 0)
            app.aviso("Comprobantes enviados" if not pendientes else
                      f"Quedan {plural(pendientes, 'comprobante')} por enviar (¿hay conexión a internet?)",
                      tipo="ok" if not pendientes else "aviso")
        app.en_segundo_plano(lambda: sunat.procesar(self.db, app.ajustes), terminado)

    def detalle(self, fila):
        DetalleCpe(self.app, fila["id"], self.refrescar).abrir()


class DetalleCpe:
    """Ficha de un comprobante electrónico: estado, respuesta de SUNAT, enlaces y acciones."""

    def __init__(self, app, cpe_id, al_cambiar=None):
        self.app = app
        self.cpe_id = cpe_id
        self.al_cambiar = al_cambiar

    def abrir(self):
        app = self.app
        f = sunat.obtener(app.db, self.cpe_id)
        self.fila = f
        datos = [("Tipo", sunat.TIPOS[f["tipo"]][1]), ("Emitido", fh_corta(f["fecha"])),
                 ("Cliente", f["cliente"] or "—"), ("Total", app.dinero(f["total"] or 0))]
        if f.get("referencia"):
            datos.append(("Modifica a", f["referencia"]))
        if f["estado"] in ("pendiente", "error"):
            datos.append(("Plazo para enviar", f"hasta el {fecha_corta(sunat.fecha_limite(f))}"))
        if f["codigo"]:
            datos.append(("Código de respuesta", f["codigo"]))
        if f["hash"]:
            datos.append(("Valor resumen", f["hash"]))
        if f["intentos"]:
            datos.append(("Intentos de envío", f"{f['intentos']}" + (f" · último {fh_corta(f['ultimo_intento'])}"
                                                                     if f["ultimo_intento"] else "")))
        if f["baja_estado"]:
            datos.append(("Comunicación de baja", {"pendiente": "En cola", "enviada": "Enviada, esperando a SUNAT",
                                                   "aceptada": "Aceptada", "rechazada": "No aceptada"}
                          .get(f["baja_estado"], f["baja_estado"]) + (f" · {f['baja_motivo']}"
                                                                      if f["baja_motivo"] else "")))
        filas = [ft.Row([ft.Text(e, size=12.5, color=ft.Colors.ON_SURFACE_VARIANT, width=150),
                         ft.Text(v, size=13, expand=True, selectable=True)]) for e, v in datos]
        for anterior in json.loads(f["historial"] or "[]"):
            filas.append(estilo.aviso_caja(f"Antes se emitió como {anterior['documento']} y SUNAT lo rechazó: "
                                           f"{anterior['mensaje']}", estilo.GRIS, ft.Icons.HISTORY, 11.5))
        enlaces = []
        for clave, texto_, icono in (("enlace", "Ver en el proveedor", ft.Icons.OPEN_IN_NEW),
                                     ("enlace_pdf", "PDF", ft.Icons.PICTURE_AS_PDF_OUTLINED),
                                     ("enlace_xml", "XML", ft.Icons.CODE), ("enlace_cdr", "CDR", ft.Icons.TASK_OUTLINED)):
            if f[clave]:
                enlaces.append(boton(texto_, icono, estilo.tarea(app.abrir_enlace, f[clave]), "fantasma", alto=32))
        acciones = [boton("Imprimir", ft.Icons.PRINT_OUTLINED, accion(self._imprimir))]
        venta_viva = f.get("venta_estado") != "anulada"
        if f["estado"] == "error":
            acciones.append(boton("Reintentar envío", ft.Icons.REFRESH, accion(self._reintentar), "tonal"))
        elif f["estado"] == "pendiente":
            acciones.append(boton("Enviar ahora", ft.Icons.CLOUD_UPLOAD_OUTLINED, accion(self._enviar), "tonal"))
        elif f["estado"] == "enviado":
            acciones.append(boton("Consultar estado", ft.Icons.SYNC, accion(self._enviar), "tonal"))
        elif f["estado"] == "rechazado" and f["origen"] == "venta" and venta_viva and app.puede("anular"):
            acciones.append(boton("Emitir con nuevo número", ft.Icons.RESTART_ALT, accion(self._reemitir), "tonal"))
        if f["origen"] == "venta" and app.puede("ventas"):
            acciones.append(boton("Ver la venta", ft.Icons.RECEIPT_LONG_OUTLINED, accion(self._ver_venta), "fantasma"))
        acciones.append(boton("Cerrar", on_click=accion(app.cerrar_dialogo), tipo="primario"))
        app.dialogo(f"{sunat.TIPOS[f['tipo']][1]} {f['documento']}", ft.Column([
            estado_envio(f), ft.Column(filas, spacing=6),
            ft.Row(enlaces, spacing=4, wrap=True) if enlaces else ft.Container(),
        ], tight=True, spacing=14), acciones, ancho=600, icono=ICONOS.get(f["estado"], ft.Icons.RECEIPT_LONG),
            color_icono=COLORES.get(f["estado"]))

    def _cambio(self, *_):
        if self.al_cambiar:
            self.al_cambiar()

    def _imprimir(self):
        from nucleo import ventas
        app, f = self.app, self.fila
        venta = ventas.obtener(app.db, f["venta_id"])
        nota = None
        if f["origen"] == "nota":
            nota = next((n for n in sunat.notas_de_venta(app.db, f["venta_id"]) if n["id"] == f["origen_id"]), None)
        app.imprimir_venta(venta, nota=nota)

    def _reintentar(self):
        sunat.reintentar(self.app.db, self.cpe_id)
        self._enviar()

    def _enviar(self):
        app = self.app
        app.cerrar_dialogo()
        app.aviso("Enviando a SUNAT…", tipo="info", duracion=2500)

        def listo(fila):
            self._cambio()
            app.aviso(f"{fila['documento']}: {sunat.ESTADOS.get(fila['estado'], fila['estado']).lower()}",
                      tipo="ok" if fila["estado"] in ("aceptado", "observado") else "aviso")
        enviar_en_segundo_plano(app, self.cpe_id, listo)

    def _reemitir(self):
        app, f = self.app, self.fila

        def reemitir():
            try:
                nuevo = sunat.reemitir(app.db, f["venta_id"])
            except ValueError as e:
                app.aviso(str(e), tipo="aviso")
                return
            app.evento("sunat.reemitir", f"{f['documento']} → {nuevo}")
            app.aviso(f"La venta ahora es {nuevo}; se está enviando a SUNAT", tipo="info")
            enviar_en_segundo_plano(app, self.cpe_id, self._cambio)
        app.cerrar_dialogo()
        app.confirmar("¿Emitir con un número nuevo?",
                      f"SUNAT rechazó {f['documento']}: ese número ya no se puede usar. La venta recibirá el siguiente "
                      "número de la serie y se enviará otra vez. Antes, corrige lo que causó el rechazo (por ejemplo "
                      "el RUC del cliente en Clientes).", "Emitir de nuevo", reemitir, peligro=False,
                      icono=ft.Icons.RESTART_ALT)

    def _ver_venta(self):
        from .ventas import DetalleVenta
        self.app.cerrar_dialogo()
        DetalleVenta(self.app, self.fila["venta_id"], self._cambio).abrir()


def dialogo_anular_electronico(app, venta, al_terminar=None):
    """Anula un comprobante electrónico: nota de crédito (si ya se entregó) o comunicación de baja (si no llegó al
    cliente y no pasaron 7 días). En ambos casos el stock vuelve y los pagos se anulan."""
    fila = sunat.de_venta(app.db, venta["id"])
    puede_baja = sunat.baja_posible(fila)
    modo = {"valor": "nota"}
    motivo = estilo.desplegable("Motivo (catálogo SUNAT)", list(config.MOTIVOS_NOTA_CREDITO.items()), "01",
                                expand=True)
    descripcion = campo("Descripción del motivo *", max_length=200, multiline=True, min_lines=2, max_lines=3,
                        autofocus=True)
    error = ft.Text("", size=12.5, color=estilo.ROJO, visible=False)
    explicacion = secundario("", 12.5)
    serie_nc = app.ajustes.get("serie_nc_factura" if venta["tipo"] == "factura" else "serie_nc_boleta")

    def pintar():
        if modo["valor"] == "nota":
            explicacion.value = (f"Se emitirá una nota de crédito electrónica (serie {serie_nc}) por el total de "
                                 f"{venta['documento']}. Úsala cuando el cliente ya recibió el comprobante.")
            motivo.visible = True
        else:
            explicacion.value = ("Se comunicará la baja de " f"{venta['documento']} a SUNAT. Solo si el comprobante "
                                 "NO llegó al cliente y dentro de los 7 días de su emisión.")
            motivo.visible = False
        actualizar(explicacion, motivo)

    async def cambiar(e):
        modo["valor"] = e.control.selected[0]
        pintar()

    opciones = [("nota", "Nota de crédito")] + ([("baja", "Comunicación de baja")] if puede_baja else [])
    selector = estilo.segmentos(opciones, "nota", None)
    selector.on_change = estilo.seguro(cambiar)

    async def confirmar(_=None):
        texto_ = (descripcion.value or "").strip()
        try:
            if modo["valor"] == "nota":
                nota_id = sunat.emitir_nota_credito(app.db, venta["id"], motivo.value, texto_,
                                                    app.usuario["usuario"], app.caja(), app.ajustes)
                cpe_id = app.db._valor("SELECT id FROM cpe WHERE origen = 'nota' AND origen_id = ?", (nota_id,))
                app.evento("sunat.nota_credito", f"{venta['documento']} · {texto_}")
                aviso = "Nota de crédito emitida: el stock volvió al inventario"
            else:
                cpe_id = sunat.comunicar_baja(app.db, venta["id"], texto_, app.usuario["usuario"], app.caja())
                app.evento("sunat.baja", f"{venta['documento']} · {texto_}")
                aviso = "Baja comunicada: el stock volvió al inventario"
        except ValueError as e:
            error.value, error.visible = str(e), True
            actualizar(error)
            return
        app.cerrar_dialogo()
        app.aviso(aviso, tipo="ok")
        app.actualizar_estado()
        app.invalidar("panel", "caja", "productos", "inventario", "clientes", "electronicos", "ventas")
        if modo["valor"] == "nota":
            enviar_en_segundo_plano(app, cpe_id)
        else:
            app.en_segundo_plano(lambda: sunat.procesar(app.db, app.ajustes), lambda _: app.actualizar_estado())
        if al_terminar:
            al_terminar()

    pintar()
    aviso_plazo = [] if puede_baja else [secundario(
        "La comunicación de baja ya no está disponible (pasaron más de 7 días o el comprobante no está informado).",
        11.5)]
    app.dialogo(f"Anular {venta['documento']}", ft.Column([
        estilo.aviso_caja("Es un comprobante electrónico: no se borra. SUNAT lo revierte con una nota de crédito o una "
                          "comunicación de baja. Los productos vuelven al stock y los pagos se anulan.", Marca.primario,
                          ft.Icons.INFO_OUTLINE, 12),
        selector, explicacion, *aviso_plazo, motivo, descripcion, error,
    ], tight=True, spacing=12), [
        boton("Cancelar", on_click=accion(app.cerrar_dialogo), tipo="fantasma"),
        boton("Anular", ft.Icons.BLOCK, estilo.tarea(confirmar), "peligro"),
    ], ancho=540, icono=ft.Icons.BLOCK, color_icono=estilo.ROJO)


def tarjeta_sunat(app, venta, al_cambiar=None):
    """Bloque del detalle de la venta: estado ante SUNAT y notas de crédito emitidas."""
    fila = sunat.de_venta(app.db, venta["id"])
    if not fila:
        return None
    controles = [ft.Row([ft.Text("Comprobante electrónico", size=13.5, weight=ft.FontWeight.W_700, expand=True),
                         boton("Ver envío", ft.Icons.CLOUD_OUTLINED,
                               accion(lambda: (app.cerrar_dialogo(), DetalleCpe(app, fila["id"], al_cambiar).abrir())),
                               "fantasma", alto=30)]),
                 estado_envio(fila)]
    for nota in sunat.notas_de_venta(app.db, venta["id"]):
        controles.append(ft.Row([
            ft.Icon(ft.Icons.RECEIPT_OUTLINED, size=18, color=ft.Colors.ON_SURFACE_VARIANT),
            ft.Text(f"Nota de crédito {nota['documento']} · {config.MOTIVOS_NOTA_CREDITO.get(nota['motivo'], '')}",
                    size=12.5, expand=True),
            insignia_estado({"estado": nota["estado"] or "pendiente"}, 10.5),
            estilo.boton_icono(ft.Icons.PRINT_OUTLINED, "Imprimir la nota de crédito",
                               accion(app.imprimir_venta, venta, None, nota), 17)], spacing=8))
    return tarjeta(ft.Column(controles, spacing=8), padding=12, bgcolor=ft.Colors.SURFACE_CONTAINER_LOW)
