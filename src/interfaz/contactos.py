"""Clientes (con sus ventas al crédito y cobros) y proveedores (con sus compras por pagar)."""

import re

import flet as ft

from nucleo import compras, config, ventas
from nucleo.basedatos import NoPermitido
from nucleo.utils import coincide, fh_corta, numero, plural, ruc_valido

from . import estilo
from .estilo import Tabla, accion, actualizar, boton, campo, celda_persona, celda_texto, con_evento, secundario, tarea


# ── Fichas ──

class FichaCliente:
    def __init__(self, app, cliente, al_guardar=None):
        self.app = app
        self.cliente = cliente
        self.al_guardar = al_guardar
        c = cliente or {}
        self.tipo_doc = estilo.desplegable("Documento", list(config.TIPOS_DOC_CLIENTE.items()),
                                           c.get("tipo_doc") or "DNI", ancho=200)
        self.num_doc = campo("Número", c.get("num_doc") or "", expand=True, max_length=15,
                             input_filter=ft.InputFilter(regex_string=r"^[0-9A-Za-z-]*$"))
        self.nombre = campo("Nombre o razón social *", c.get("nombre") or "", max_length=120, autofocus=True,
                            capitalization=ft.TextCapitalization.WORDS)
        self.direccion = campo("Dirección", c.get("direccion") or "", max_length=150)
        self.telefono = campo("Teléfono / celular", c.get("telefono") or "", expand=True, max_length=30)
        self.correo = campo("Correo", c.get("correo") or "", expand=True, max_length=80)
        self.limite = estilo.campo_numero(f"Límite de crédito ({app.moneda})", c.get("limite_credito") or "", 2,
                                          ancho=220, helper="0 o vacío = sin límite")
        self.notas = campo("Notas", c.get("notas") or "", max_length=300, multiline=True, min_lines=1, max_lines=3)
        self.error = ft.Text("", size=12.5, color=estilo.ROJO, visible=False)
        self.lista = None
        if "listas" in config.modulos_activos(app.ajustes):     # distribuidora: lista de precios del cliente
            from nucleo import rubros
            opciones = [("", "Precio normal")] + [(str(l["id"]), l["nombre"]) for l in rubros.listas(app.db)]
            self.lista = estilo.desplegable("Lista de precios", opciones, str(c.get("lista_id") or ""), expand=True)

    def abrir(self):
        app = self.app
        self.nombre.on_submit = tarea(self._guardar)
        app.dialogo("Nuevo cliente" if not self.cliente else "Editar cliente", ft.Column([
            ft.Row([self.tipo_doc, self.num_doc], spacing=10), self.nombre, self.direccion,
            ft.Row([self.telefono, self.correo], spacing=10),
            ft.Row([self.limite, self.lista], spacing=10) if self.lista else self.limite, self.notas, self.error,
        ], tight=True, spacing=12), [
            boton("Cancelar", on_click=accion(app.cerrar_dialogo), tipo="fantasma"),
            boton("Guardar", ft.Icons.CHECK, tarea(self._guardar), "primario")], ancho=520,
            icono=ft.Icons.PERSON_OUTLINE)

    async def _guardar(self, _=None):
        tipo, doc = self.tipo_doc.value or "DNI", (self.num_doc.value or "").strip().upper()
        correo = (self.correo.value or "").strip()
        problema = None
        if tipo == "DNI" and doc and not re.fullmatch(r"\d{8}", doc):
            problema = "El DNI tiene 8 dígitos"
        elif tipo == "RUC" and not ruc_valido(doc):
            problema = "El RUC no es válido (11 dígitos)"
        elif correo and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", correo):
            problema = "El correo no es válido"
        if problema:
            self.error.value, self.error.visible = problema, True
            actualizar(self.error)
            return
        datos = {"tipo_doc": tipo, "num_doc": "" if tipo == "-" else doc, "nombre": " ".join(
            (self.nombre.value or "").split()), "direccion": (self.direccion.value or "").strip(),
            "telefono": (self.telefono.value or "").strip(), "correo": correo,
            "limite_credito": numero(self.limite.value, 0) or 0, "notas": (self.notas.value or "").strip()}
        if self.lista is not None:
            datos["lista_id"] = int(self.lista.value) if self.lista.value else None
        try:
            cliente_id = self.app.db.guardar_cliente(datos, self.cliente["id"] if self.cliente else None)
        except ValueError as e:
            self.error.value, self.error.visible = str(e), True
            actualizar(self.error)
            return
        self.app.evento("cliente.editar" if self.cliente else "cliente.crear", datos["nombre"])
        self.app.cerrar_dialogo()
        self.app.aviso("Cliente guardado", tipo="ok")
        self.app.invalidar("clientes")
        if self.al_guardar:
            self.al_guardar(cliente_id)


class FichaProveedor:
    def __init__(self, app, proveedor, al_guardar=None):
        self.app = app
        self.proveedor = proveedor
        self.al_guardar = al_guardar
        p = proveedor or {}
        self.ruc = campo("RUC", p.get("ruc") or "", ancho=180, max_length=11, input_filter=ft.NumbersOnlyInputFilter())
        self.nombre = campo("Razón social o nombre *", p.get("nombre") or "", expand=True, max_length=120,
                            autofocus=True)
        self.contacto = campo("Persona de contacto", p.get("contacto") or "", expand=True, max_length=80)
        self.telefono = campo("Teléfono", p.get("telefono") or "", expand=True, max_length=30)
        self.correo = campo("Correo", p.get("correo") or "", expand=True, max_length=80)
        self.direccion = campo("Dirección", p.get("direccion") or "", max_length=150)
        self.notas = campo("Notas (días de visita, condiciones…)", p.get("notas") or "", max_length=300,
                           multiline=True, min_lines=1, max_lines=3)
        self.error = ft.Text("", size=12.5, color=estilo.ROJO, visible=False)

    def abrir(self):
        app = self.app
        app.dialogo("Nuevo proveedor" if not self.proveedor else "Editar proveedor", ft.Column([
            ft.Row([self.ruc, self.nombre], spacing=10), ft.Row([self.contacto, self.telefono], spacing=10),
            self.correo, self.direccion, self.notas, self.error], tight=True, spacing=12), [
            boton("Cancelar", on_click=accion(app.cerrar_dialogo), tipo="fantasma"),
            boton("Guardar", ft.Icons.CHECK, tarea(self._guardar), "primario")], ancho=540,
            icono=ft.Icons.LOCAL_SHIPPING_OUTLINED)

    async def _guardar(self, _=None):
        ruc = (self.ruc.value or "").strip()
        if ruc and not ruc_valido(ruc):
            self.error.value, self.error.visible = "El RUC no es válido (11 dígitos)", True
            actualizar(self.error)
            return
        datos = {"ruc": ruc, "nombre": " ".join((self.nombre.value or "").split()),
                 "contacto": (self.contacto.value or "").strip(), "telefono": (self.telefono.value or "").strip(),
                 "correo": (self.correo.value or "").strip(), "direccion": (self.direccion.value or "").strip(),
                 "notas": (self.notas.value or "").strip()}
        try:
            proveedor_id = self.app.db.guardar_proveedor(datos, self.proveedor["id"] if self.proveedor else None)
        except ValueError as e:
            self.error.value, self.error.visible = str(e), True
            actualizar(self.error)
            return
        self.app.evento("proveedor.editar" if self.proveedor else "proveedor.crear", datos["nombre"])
        self.app.cerrar_dialogo()
        self.app.aviso("Proveedor guardado", tipo="ok")
        self.app.invalidar("proveedores", "compras")
        if self.al_guardar:
            self.al_guardar(proveedor_id)


def dialogo_cobro(app, cliente, venta=None, al_terminar=None):
    """Cobro de la deuda de un cliente (o del saldo de una venta)."""
    deuda = venta["saldo"] if venta else cliente["saldo"]
    metodos = [(k, v) for k, v in config.METODOS_PAGO.items() if k != "credito"]
    metodo = estilo.segmentos(metodos, "efectivo")
    monto = estilo.campo_numero(f"Monto ({app.moneda})", round(deuda, 2), 2, autofocus=True, text_size=18)
    referencia = campo("N.° de operación (opcional)", max_length=40)
    error = ft.Text("", size=12.5, color=estilo.ROJO, visible=False)

    async def cobrar(_=None):
        valor = numero(monto.value, 0) or 0
        elegido = metodo.selected[0]
        caja = app.caja()
        if elegido == "efectivo" and not caja and app.ajustes.get("exigir_caja_abierta"):
            error.value, error.visible = "Abre la caja para recibir efectivo", True
            actualizar(error)
            return
        try:
            ventas.cobrar(app.db, cliente["id"], valor, elegido, app.usuario["usuario"],
                          caja["id"] if caja else None, referencia.value or "", venta["id"] if venta else None)
        except ValueError as e:
            error.value, error.visible = str(e), True
            actualizar(error)
            return
        app.evento("cliente.cobro", f"{cliente['nombre']} · {valor:.2f} · {elegido}")
        app.cerrar_dialogo()
        app.aviso(f"Cobro de {app.dinero(valor)} registrado", tipo="ok")
        app.invalidar("clientes", "caja", "panel", "ventas")
        app.actualizar_estado()
        if al_terminar:
            al_terminar()

    monto.on_submit = tarea(cobrar)
    texto_ = (f"Saldo de {venta['documento']}: {app.dinero(deuda)}." if venta else
              f"{cliente['nombre']} debe {app.dinero(deuda)}. El pago se aplica a sus ventas más antiguas.")
    app.dialogo("Registrar cobro", ft.Column([secundario(texto_, 12.5), metodo, monto, referencia, error], tight=True,
                                             spacing=12), [
        boton("Cancelar", on_click=accion(app.cerrar_dialogo), tipo="fantasma"),
        boton("Cobrar", ft.Icons.CHECK, tarea(cobrar), "primario")], ancho=560, icono=ft.Icons.PAYMENTS_OUTLINED)


# ── Secciones ──

class Clientes:
    def __init__(self, app):
        self.app = app
        self.db = app.db
        self.lista = []
        self.subtitulo = secundario("", 13)
        self.buscar = campo(None, pista="Nombre, DNI, RUC o teléfono", icono=ft.Icons.SEARCH, expand=True,
                            on_change=con_evento(lambda e: self.pintar()))
        self.filtro = estilo.segmentos([("activos", "Activos"), ("deuda", "Con deuda"), ("inactivos", "Inactivos"),
                                        ("todos", "Todos")], "activos", lambda e: self.pintar())
        self.tabla = Tabla([("Cliente", None), ("Teléfono", 130), ("Compras", 150, "der"), ("Última compra", 130),
                            ("Debe", 120, "der"), ("", 44, "centro")], al_tocar=self._abrir, alto_fila=54,
                           vacio=estilo.estado_vacio(ft.Icons.PEOPLE_OUTLINE, "Sin clientes",
                                                     "Registra a tus clientes frecuentes para venderles al crédito y "
                                                     "emitirles boletas o facturas."))
        self.zonas = {}
        self.control = ft.Container(ft.Column([
            estilo.encabezado("Clientes", self.subtitulo, [estilo.zona(self.zonas, "acciones", boton(
                "Nuevo cliente", ft.Icons.PERSON_ADD_ALT, accion(self._editar, None), "primario"))]),
            estilo.zona(self.zonas, "filtros", ft.Row([self.buscar, self.filtro], spacing=10)),
            estilo.zona(self.zonas, "tabla", self.tabla.control),
        ], spacing=16, expand=True), padding=ft.Padding.symmetric(horizontal=28, vertical=24), expand=True)

    def al_mostrar(self):
        self.refrescar()

    def refrescar(self):
        self.lista = self.db.clientes()
        deuda = sum(c["saldo"] for c in self.lista)
        con_deuda = sum(1 for c in self.lista if c["saldo"] > 0.004)
        self.subtitulo.value = (f"{plural(sum(1 for c in self.lista if c['activo']) - 1, 'cliente')}" +
                                (f" · {con_deuda} con deuda por {self.app.dinero(deuda)}" if con_deuda else ""))
        actualizar(self.subtitulo)
        self.pintar()

    def pintar(self):
        texto_ = self.buscar.value or ""
        filtro = self.filtro.selected[0]
        filas = []
        for c in self.lista:
            if filtro == "activos" and not c["activo"] or filtro == "inactivos" and c["activo"]:
                continue
            if filtro == "deuda" and c["saldo"] <= 0.004:
                continue
            if texto_ and not coincide(texto_, c["nombre"], c["num_doc"], c["telefono"], c["correo"]):
                continue
            varios = c["id"] == config.CLIENTE_VARIOS
            documento = f"{config.TIPOS_DOC_CLIENTE.get(c['tipo_doc'], '')} {c['num_doc']}".strip()
            menu = ft.Container() if varios else ft.PopupMenuButton(
                icon=ft.Icons.MORE_VERT, icon_size=18, tooltip="Acciones", items=[
                    ft.PopupMenuItem(content="Editar", icon=ft.Icons.EDIT_OUTLINED, on_click=accion(self._editar, c)),
                    ft.PopupMenuItem(content="Estado de cuenta", icon=ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED,
                                     on_click=accion(self._abrir, c)),
                    ft.PopupMenuItem(content="Desactivar" if c["activo"] else "Activar",
                                     icon=ft.Icons.PERSON_OFF_OUTLINED if c["activo"] else ft.Icons.PERSON_OUTLINE,
                                     on_click=accion(self._alternar, c)),
                    ft.PopupMenuItem(content="Eliminar", icon=ft.Icons.DELETE_OUTLINE, on_click=accion(self._eliminar,
                                                                                                       c)),
                ])
            filas.append((c, [
                celda_persona(c["nombre"], "Cliente genérico de mostrador" if varios else (documento or "Sin documento"),
                              color=estilo.GRIS if varios else None),
                celda_texto(c["telefono"], secundario_=True),
                ft.Column([ft.Text(self.app.dinero(c["comprado"]), size=13, weight=ft.FontWeight.W_600),
                           secundario(plural(c["ventas"], "venta"), 11)], spacing=0, tight=True,
                          horizontal_alignment=ft.CrossAxisAlignment.END),
                celda_texto(fh_corta(c["ultima"]) if c["ultima"] else "—", secundario_=True),
                estilo.insignia(self.app.dinero(c["saldo"]), estilo.AMBAR) if c["saldo"] > 0.004 else celda_texto("—"),
                menu]))
        self.tabla.filas(filas)

    def _editar(self, cliente):
        if cliente and cliente["id"] == config.CLIENTE_VARIOS:
            return
        FichaCliente(self.app, cliente, lambda _id: self.refrescar()).abrir()

    def _alternar(self, cliente):
        self.db.guardar_cliente({"nombre": cliente["nombre"], "activo": 0 if cliente["activo"] else 1}, cliente["id"])
        self.app.evento("cliente.estado", f"{cliente['nombre']}: {'inactivo' if cliente['activo'] else 'activo'}")
        self.refrescar()

    def _eliminar(self, cliente):
        def borrar():
            try:
                self.db.borrar_cliente(cliente["id"])
            except NoPermitido as e:
                self.app.aviso(str(e), tipo="aviso")
                return
            self.app.evento("cliente.borrar", cliente["nombre"])
            self.refrescar()
            self.app.aviso("Cliente eliminado", tipo="ok")
        self.app.confirmar("¿Eliminar al cliente?", f"Se borra la ficha de {cliente['nombre']}. Si tiene ventas, solo "
                           "podrás desactivarlo.", "Eliminar", borrar, icono=ft.Icons.DELETE_OUTLINE)

    def _abrir(self, cliente):
        if cliente["id"] == config.CLIENTE_VARIOS:
            self.app.aviso("«Clientes varios» agrupa las ventas de mostrador sin cliente identificado", tipo="info")
            return
        app = self.app
        cliente = self.db.cliente(cliente["id"])
        movimientos = ventas.estado_de_cuenta(self.db, cliente["id"])
        filas = [ft.Container(ft.Row([
            secundario(fh_corta(m["fecha"]), 11.5, width=110), ft.Text(m["concepto"], size=12.5, expand=True),
            ft.Text(f"{m['cargo']:,.2f}" if m["cargo"] else "", size=12.5, width=80, text_align=ft.TextAlign.RIGHT),
            ft.Text(f"{m['abono']:,.2f}" if m["abono"] else "", size=12.5, width=80, text_align=ft.TextAlign.RIGHT,
                    color=estilo.VERDE),
            ft.Text(f"{m['saldo']:,.2f}", size=12.5, width=84, text_align=ft.TextAlign.RIGHT,
                    weight=ft.FontWeight.W_600)], spacing=8),
            padding=ft.Padding.symmetric(vertical=5), border=ft.Border(bottom=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT)))
            for m in movimientos[-200:]]
        encabezado = ft.Row([secundario("Fecha", 11.5, width=110), secundario("Concepto", 11.5, expand=True),
                             secundario("Cargo", 11.5, width=80, text_align=ft.TextAlign.RIGHT),
                             secundario("Abono", 11.5, width=80, text_align=ft.TextAlign.RIGHT),
                             secundario("Saldo", 11.5, width=84, text_align=ft.TextAlign.RIGHT)], spacing=8)
        datos = " · ".join(p for p in (f"{config.TIPOS_DOC_CLIENTE.get(cliente['tipo_doc'], '')} {cliente['num_doc']}"
                                       .strip(), cliente["telefono"], cliente["direccion"]) if p)
        acciones = [boton("Editar", ft.Icons.EDIT_OUTLINED, accion(self._editar_desde_cuenta, cliente))]
        if cliente["saldo"] > 0.004:
            acciones.append(boton("Registrar cobro", ft.Icons.PAYMENTS_OUTLINED,
                                  accion(self._cobrar, cliente), "primario"))
        acciones.append(boton("Cerrar", on_click=accion(app.cerrar_dialogo), tipo="fantasma"))
        app.dialogo(cliente["nombre"], ft.Column([
            secundario(datos or "Sin datos de contacto", 12.5),
            ft.Row([estilo.kpi("Compró", app.dinero(cliente["comprado"]), ft.Icons.SHOPPING_BAG_OUTLINED, estilo.AZUL,
                               plural(cliente["ventas"], "venta")),
                    estilo.kpi("Debe", app.dinero(cliente["saldo"]), ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED,
                               estilo.AMBAR if cliente["saldo"] > 0.004 else estilo.VERDE,
                               f"Límite {app.dinero(cliente['limite_credito'])}" if cliente["limite_credito"]
                               else "Sin límite de crédito")], spacing=10),
            estilo.etiqueta("Estado de cuenta"), encabezado,
            ft.Container(ft.Column(filas or [secundario("Sin movimientos", 12.5)], spacing=0,
                                   scroll=ft.ScrollMode.AUTO), height=280),
        ], tight=True, spacing=10), acciones, ancho=680, icono=ft.Icons.PERSON_OUTLINE)

    def _editar_desde_cuenta(self, cliente):
        self.app.cerrar_dialogo()
        self._editar(cliente)

    def _cobrar(self, cliente):
        self.app.cerrar_dialogo()
        dialogo_cobro(self.app, cliente, None, self.refrescar)


class Proveedores:
    def __init__(self, app):
        self.app = app
        self.db = app.db
        self.lista = []
        self.subtitulo = secundario("", 13)
        self.buscar = campo(None, pista="Razón social, RUC o contacto", icono=ft.Icons.SEARCH, expand=True,
                            on_change=con_evento(lambda e: self.pintar()))
        self.filtro = estilo.segmentos([("activos", "Activos"), ("deuda", "Por pagar"), ("inactivos", "Inactivos"),
                                        ("todos", "Todos")], "activos", lambda e: self.pintar())
        self.tabla = Tabla([("Proveedor", None), ("Contacto", 170), ("Teléfono", 120), ("Compras", 150, "der"),
                            ("Última compra", 110), ("Por pagar", 120, "der"), ("", 44, "centro")],
                           al_tocar=self._abrir, alto_fila=54,
                           vacio=estilo.estado_vacio(ft.Icons.LOCAL_SHIPPING_OUTLINED, "Sin proveedores",
                                                     "Registra a quienes te venden la mercadería para llevar tus "
                                                     "compras y lo que les debes.",
                                                     [boton("Nuevo proveedor", ft.Icons.ADD, accion(self._editar, None),
                                                            "primario")]))
        self.zonas = {}
        self.control = ft.Container(ft.Column([
            estilo.encabezado("Proveedores", self.subtitulo, [estilo.zona(self.zonas, "acciones", boton(
                "Nuevo proveedor", ft.Icons.ADD, accion(self._editar, None), "primario"))]),
            estilo.zona(self.zonas, "filtros", ft.Row([self.buscar, self.filtro], spacing=10)),
            estilo.zona(self.zonas, "tabla", self.tabla.control),
        ], spacing=16, expand=True), padding=ft.Padding.symmetric(horizontal=28, vertical=24), expand=True)

    def al_mostrar(self):
        self.refrescar()

    def refrescar(self):
        self.lista = self.db.proveedores()
        deuda = sum(p["saldo"] for p in self.lista)
        self.subtitulo.value = plural(sum(1 for p in self.lista if p["activo"]), "proveedor", "proveedores") + (
            f" · por pagar {self.app.dinero(deuda)}" if deuda > 0.004 else "")
        actualizar(self.subtitulo)
        self.pintar()

    def pintar(self):
        texto_ = self.buscar.value or ""
        filtro = self.filtro.selected[0]
        filas = []
        for p in self.lista:
            if filtro == "activos" and not p["activo"] or filtro == "inactivos" and p["activo"]:
                continue
            if filtro == "deuda" and p["saldo"] <= 0.004:
                continue
            if texto_ and not coincide(texto_, p["nombre"], p["ruc"], p["contacto"], p["telefono"]):
                continue
            menu = ft.PopupMenuButton(icon=ft.Icons.MORE_VERT, icon_size=18, tooltip="Acciones", items=[
                ft.PopupMenuItem(content="Editar", icon=ft.Icons.EDIT_OUTLINED, on_click=accion(self._editar, p)),
                ft.PopupMenuItem(content="Nueva compra", icon=ft.Icons.ADD_SHOPPING_CART,
                                 on_click=accion(self._nueva_compra, p)),
                ft.PopupMenuItem(content="Desactivar" if p["activo"] else "Activar", icon=ft.Icons.BLOCK,
                                 on_click=accion(self._alternar, p)),
                ft.PopupMenuItem(content="Eliminar", icon=ft.Icons.DELETE_OUTLINE, on_click=accion(self._eliminar, p)),
            ])
            filas.append((p, [
                celda_persona(p["nombre"], f"RUC {p['ruc']}" if p["ruc"] else "Sin RUC"),
                celda_texto(p["contacto"]), celda_texto(p["telefono"], secundario_=True),
                ft.Column([ft.Text(self.app.dinero(p["comprado"]), size=13, weight=ft.FontWeight.W_600),
                           secundario(plural(p["compras"], "compra"), 11)], spacing=0, tight=True,
                          horizontal_alignment=ft.CrossAxisAlignment.END),
                celda_texto(fh_corta(p["ultima"])[:10] if p["ultima"] else "—", secundario_=True),
                estilo.insignia(self.app.dinero(p["saldo"]), estilo.AMBAR) if p["saldo"] > 0.004 else celda_texto("—"),
                menu]))
        self.tabla.filas(filas)

    def _editar(self, proveedor):
        FichaProveedor(self.app, proveedor, lambda _id: self.refrescar()).abrir()

    def _nueva_compra(self, proveedor):
        self.app.ir("compras")
        vista = self.app.secciones.get("compras")
        if vista:
            vista.nueva(proveedor["id"])

    def _alternar(self, proveedor):
        self.db.guardar_proveedor({"nombre": proveedor["nombre"], "activo": 0 if proveedor["activo"] else 1},
                                  proveedor["id"])
        self.refrescar()

    def _eliminar(self, proveedor):
        def borrar():
            try:
                self.db.borrar_proveedor(proveedor["id"])
            except NoPermitido as e:
                self.app.aviso(str(e), tipo="aviso")
                return
            self.app.evento("proveedor.borrar", proveedor["nombre"])
            self.refrescar()
        self.app.confirmar("¿Eliminar al proveedor?", f"Se borra la ficha de {proveedor['nombre']}.", "Eliminar",
                           borrar, icono=ft.Icons.DELETE_OUTLINE)

    def _abrir(self, proveedor):
        app = self.app
        lista = compras.listar(self.db, proveedor_id=proveedor["id"], limite=100)
        filas = []
        for c in lista:
            anulada = c["estado"] == "anulada"
            filas.append(ft.Container(ft.Row([
                secundario(fh_corta(c["fecha"])[:10], 11.5, width=80),
                ft.Text(c["documento"], size=12.5, expand=True),
                ft.Text(app.dinero(c["total"]), size=12.5, width=100, text_align=ft.TextAlign.RIGHT,
                        style=ft.TextStyle(decoration=ft.TextDecoration.LINE_THROUGH) if anulada else None),
                estilo.insignia("Anulada", estilo.ROJO, tam=10.5) if anulada else
                estilo.insignia(f"Debe {c['saldo']:,.2f}", estilo.AMBAR, tam=10.5) if c["saldo"] > 0.004 else
                estilo.insignia("Pagada", estilo.VERDE, tam=10.5)], spacing=8),
                padding=ft.Padding.symmetric(vertical=6), ink=True, on_click=accion(self._ver_compra, c),
                border=ft.Border(bottom=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT))))
        datos = " · ".join(x for x in (f"RUC {proveedor['ruc']}" if proveedor["ruc"] else "", proveedor["contacto"],
                                        proveedor["telefono"], proveedor["correo"]) if x)
        app.dialogo(proveedor["nombre"], ft.Column([
            secundario(datos or "Sin datos de contacto", 12.5),
            secundario(proveedor["notas"], 12) if proveedor.get("notas") else ft.Container(),
            ft.Row([estilo.kpi("Comprado", app.dinero(proveedor["comprado"]), ft.Icons.SHOPPING_CART_OUTLINED,
                               estilo.AZUL, plural(proveedor["compras"], "compra")),
                    estilo.kpi("Por pagar", app.dinero(proveedor["saldo"]), ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED,
                               estilo.AMBAR if proveedor["saldo"] > 0.004 else estilo.VERDE)], spacing=10),
            estilo.etiqueta("Compras (toca una para ver el detalle o pagarla)"),
            ft.Container(ft.Column(filas or [secundario("Sin compras registradas", 12.5)], spacing=0,
                                   scroll=ft.ScrollMode.AUTO), height=260),
        ], tight=True, spacing=10), [
            boton("Nueva compra", ft.Icons.ADD_SHOPPING_CART, accion(self._compra_desde_ficha, proveedor)),
            boton("Cerrar", on_click=accion(app.cerrar_dialogo), tipo="primario")], ancho=620,
            icono=ft.Icons.LOCAL_SHIPPING_OUTLINED)

    def _compra_desde_ficha(self, proveedor):
        self.app.cerrar_dialogo()
        self._nueva_compra(proveedor)

    def _ver_compra(self, compra):
        from .compras import DetalleCompra
        self.app.cerrar_dialogo()
        DetalleCompra(self.app, compra["id"], self.refrescar).abrir()
