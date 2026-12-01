"""Documentos en PDF: comprobante de venta (ticket térmico de 80/58 mm o A4), cotización, cierre de caja y
etiquetas con código de barras.

Los comprobantes electrónicos (sunat.datos_impresion) agregan la representación impresa que pide SUNAT: código QR
(nivel Q), valor resumen, leyendas (Amazonía), forma de pago y, en las notas de crédito, el documento que modifican."""

import io
import json
import os

from . import codigos, config
from .utils import cantidad, fecha_corta, fh_corta, redondear

FUENTES = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "Fonts")
MONEDAS = {"S/": "SOLES", "$": "DÓLARES", "US$": "DÓLARES AMERICANOS", "€": "EUROS", "Bs": "BOLIVIANOS",
           "Q": "QUETZALES", "L": "LEMPIRAS", "₡": "COLONES", "C$": "CÓRDOBAS", "Gs": "GUARANÍES"}
FORMATOS_ETIQUETA = {
    "chica": ("Chica · 4 × 11 por hoja (48 × 25 mm)", 4, 11, 48.5, 25.4),
    "mediana": ("Mediana · 3 × 8 por hoja (64 × 34 mm)", 3, 8, 63.5, 33.9),
    "grande": ("Grande · 2 × 7 por hoja (99 × 38 mm)", 2, 7, 99.1, 38.1),
}


# ── Importe en letras ──

_ESPECIALES = ["", "UNO", "DOS", "TRES", "CUATRO", "CINCO", "SEIS", "SIETE", "OCHO", "NUEVE", "DIEZ", "ONCE", "DOCE",
               "TRECE", "CATORCE", "QUINCE", "DIECISÉIS", "DIECISIETE", "DIECIOCHO", "DIECINUEVE", "VEINTE",
               "VEINTIUNO", "VEINTIDÓS", "VEINTITRÉS", "VEINTICUATRO", "VEINTICINCO", "VEINTISÉIS", "VEINTISIETE",
               "VEINTIOCHO", "VEINTINUEVE"]
_DECENAS = ["", "", "", "TREINTA", "CUARENTA", "CINCUENTA", "SESENTA", "SETENTA", "OCHENTA", "NOVENTA"]
_CENTENAS = ["", "CIENTO", "DOSCIENTOS", "TRESCIENTOS", "CUATROCIENTOS", "QUINIENTOS", "SEISCIENTOS", "SETECIENTOS",
             "OCHOCIENTOS", "NOVECIENTOS"]


def _hasta_999(n, apocope=False):
    if n == 0:
        return ""
    if n == 100:
        return "CIEN"
    c, resto = divmod(n, 100)
    if resto < 30:
        decenas = _ESPECIALES[resto]
    else:
        d, u = divmod(resto, 10)
        decenas = _DECENAS[d] + (f" Y {_ESPECIALES[u]}" if u else "")
    texto = " ".join(p for p in (_CENTENAS[c], decenas) if p)
    if apocope and texto.endswith("UNO"):
        texto = texto[:-3] + ("ÚN" if texto.endswith("VEINTIUNO") else "UN")
    return texto


def en_letras(monto, moneda="S/"):
    """128.5 → «CIENTO VEINTIOCHO CON 50/100 SOLES»."""
    monto = redondear(abs(monto))
    entero, centimos = int(monto), int(round((monto - int(monto)) * 100))
    millones, resto = divmod(entero, 1_000_000)
    miles, unidades = divmod(resto, 1000)
    partes = []
    if millones:
        partes.append("UN MILLÓN" if millones == 1 else _hasta_999(millones, True) + " MILLONES")
    if miles:
        partes.append("MIL" if miles == 1 else _hasta_999(miles, True) + " MIL")
    if unidades:
        partes.append(_hasta_999(unidades))
    texto = " ".join(partes) or "CERO"
    return f"{texto} CON {centimos:02d}/100 {MONEDAS.get(moneda, '')}".strip()


# ── Utilidades de fpdf ──

def _preparar(pdf):
    """Arial de Windows (con tildes y símbolos) o Helvetica si no está. Devuelve (fuente, limpiar)."""
    arial, negrita = os.path.join(FUENTES, "arial.ttf"), os.path.join(FUENTES, "arialbd.ttf")
    if os.path.exists(arial) and os.path.exists(negrita):
        pdf.add_font("Arial", "", arial)
        pdf.add_font("Arial", "B", negrita)
        return "Arial", lambda t: "" if t is None else str(t)

    def limpio(texto):
        texto = "" if texto is None else str(texto)
        for a, b in (("–", "-"), ("—", "-"), ("…", "..."), ("·", "-"), ("“", '"'), ("”", '"'), ("’", "'"),
                     ("×", "x"), ("€", "EUR"), ("₡", "C")):
            texto = texto.replace(a, b)
        return texto.encode("latin-1", "replace").decode("latin-1")
    return "helvetica", limpio


def _dinero(valor):
    return f"{redondear(valor):,.2f}"


def _empresa_lineas(empresa):
    lineas = []
    if empresa.get("empresa_ruc"):
        lineas.append(f"RUC {empresa['empresa_ruc']}")
    if empresa.get("empresa_direccion"):
        lineas.append(empresa["empresa_direccion"])
    contacto = " · ".join(p for p in (empresa.get("empresa_telefono"), empresa.get("empresa_correo")) if p)
    if contacto:
        lineas.append(contacto)
    return lineas


def dibujar_barras(pdf, codigo, x, y, ancho, alto):
    """Dibuja `codigo` centrado en la caja (EAN-13 si es válido, si no Code 39). False si no se puede."""
    codigo = (codigo or "").strip()
    pdf.set_fill_color(0, 0, 0)
    if codigos.es_ean13(codigo):
        modulos = codigos.barras_ean13(codigo)
        m = min(0.33, ancho / 95)
        x0 = x + (ancho - 95 * m) / 2
        i = 0
        while i < len(modulos):
            if modulos[i] == "1":
                j = i
                while j < len(modulos) and modulos[j] == "1":
                    j += 1
                pdf.rect(x0 + i * m, y, (j - i) * m, alto, "F")
                i = j
            else:
                i += 1
        return True
    if codigos.apto_code39(codigo):
        texto = f"*{codigo.upper()}*"
        por_caracter = 5 + 1 / 3
        w = min(0.9, ancho / (len(texto) * por_caracter))
        total = len(texto) * por_caracter * w - w / 3
        pdf.code39(texto, x + (ancho - total) / 2, y, w=w, h=alto)
        return True
    return False


# ── Ticket (impresora térmica) ──

class _Ticket:
    """Dibuja un ticket angosto en dos pasadas: la primera mide el alto y la segunda usa ese alto exacto."""

    def __init__(self, ancho, alto):
        from fpdf import FPDF
        self.ancho = ancho
        self.pdf = FPDF(unit="mm", format=(ancho, alto))
        self.fuente, self.limpio = _preparar(self.pdf)
        margen = 3 if ancho < 70 else 4
        self.pdf.set_margins(margen, 4, margen)
        self.pdf.set_auto_page_break(False)
        self.pdf.add_page()
        self.util = ancho - 2 * margen
        self.base = 7.5 if ancho < 70 else 8.5

    def tam(self, delta=0, negrita=False):
        self.pdf.set_font(self.fuente, "B" if negrita else "", self.base + delta)

    def centrado(self, texto, delta=0, negrita=False, alto=None):
        self.tam(delta, negrita)
        self.pdf.multi_cell(self.util, alto or (self.base + delta) * 0.48, self.limpio(texto), align="C",
                            new_x="LMARGIN", new_y="NEXT")

    def texto(self, texto, delta=0, negrita=False):
        self.tam(delta, negrita)
        self.pdf.multi_cell(self.util, (self.base + delta) * 0.48, self.limpio(texto), align="L",
                            new_x="LMARGIN", new_y="NEXT")

    def par(self, izquierda, derecha, delta=0, negrita=False):
        self.tam(delta, negrita)
        alto = (self.base + delta) * 0.5
        ancho_der = min(self.util * 0.5, self.pdf.get_string_width(self.limpio(derecha)) + 2)
        self.pdf.cell(self.util - ancho_der, alto, self.limpio(izquierda))
        self.pdf.cell(ancho_der, alto, self.limpio(derecha), align="R", new_x="LMARGIN", new_y="NEXT")

    def linea(self, punteada=True):
        y = self.pdf.get_y() + 1.2
        self.pdf.set_draw_color(90, 90, 90)
        self.pdf.set_line_width(0.2)
        if punteada:
            self.pdf.set_dash_pattern(dash=0.8, gap=0.6)
        self.pdf.line(self.pdf.l_margin, y, self.pdf.l_margin + self.util, y)
        self.pdf.set_dash_pattern()
        self.pdf.set_y(y + 1.4)

    def espacio(self, mm=1.5):
        self.pdf.set_y(self.pdf.get_y() + mm)

    def imagen(self, png, ancho_mm):
        self.pdf.image(io.BytesIO(png), x=(self.ancho - ancho_mm) / 2, y=self.pdf.get_y(), w=ancho_mm, h=ancho_mm)
        self.pdf.set_y(self.pdf.get_y() + ancho_mm + 1)

    def logo(self, logo, alto=16):
        try:
            from PIL import Image
            imagen = Image.open(io.BytesIO(logo))
            ancho = min(self.util * 0.6, alto * imagen.width / max(1, imagen.height))
            alto = ancho * imagen.height / max(1, imagen.width)
            self.pdf.image(io.BytesIO(logo), x=(self.ancho - ancho) / 2, y=self.pdf.get_y(), w=ancho, h=alto)
            self.pdf.set_y(self.pdf.get_y() + alto + 1.5)
        except Exception:
            pass


def _renderizar_ticket(ancho, dibujar):
    medida = _Ticket(ancho, 3000)
    dibujar(medida)
    alto = medida.pdf.get_y() + 6
    final = _Ticket(ancho, max(alto, 60))
    dibujar(final)
    return bytes(final.pdf.output())


def _encabezado_ticket(t, empresa, logo):
    if logo:
        t.logo(logo)
    t.centrado(empresa.get("empresa_nombre") or config.APP_NOMBRE, 2.5, True)
    for linea in _empresa_lineas(empresa):
        t.centrado(linea, -0.5)


def _qr_png(texto, escala=5):
    """Código QR (nivel de corrección Q, como pide SUNAT) en PNG."""
    import segno
    buffer = io.BytesIO()
    segno.make(texto, error="q", micro=False).save(buffer, kind="png", scale=escala, border=1)
    return buffer.getvalue()


def _lineas_totales(venta, empresa, electronico):
    """(etiqueta, monto) de los totales: los del comprobante electrónico si lo es (cuadran con el XML)."""
    moneda_pct = float(empresa.get("impuesto_pct") or 0)
    nombre_impuesto = empresa.get("impuesto_nombre") or "IGV"
    lineas = []
    if venta.get("descuento") and not electronico:
        lineas += [("Subtotal", venta["subtotal"]), ("Descuento", -venta["descuento"])]
    if electronico:
        t = electronico["totales"]
        if t["gravada"]:
            lineas.append(("Op. gravada", t["gravada"]))
        if t["exonerada"]:
            lineas.append(("Op. exonerada", t["exonerada"]))
        if t["inafecta"]:
            lineas.append(("Op. inafecta", t["inafecta"]))
        lineas.append((f"{nombre_impuesto} ({moneda_pct:g} %)" if t["igv"] else nombre_impuesto, t["igv"]))
        if t["icbper"]:
            lineas.append(("ICBPER (bolsas)", t["icbper"]))
        return lineas
    if moneda_pct and venta["impuesto"]:
        lineas.append(("Op. gravada", venta["gravado"]))
    if moneda_pct and venta["exonerado"]:
        lineas.append(("Op. exonerada", venta["exonerado"]))
    if moneda_pct and venta["impuesto"]:
        lineas.append((f"{nombre_impuesto} ({moneda_pct:g} %)", venta["impuesto"]))
    if venta.get("icbper"):
        lineas.append(("ICBPER (bolsas)", venta["icbper"]))
    return lineas


def ticket(venta, empresa, logo=None, ancho=80, electronico=None, nota=None):
    """Comprobante de una venta registrada (ventas.obtener) para impresora térmica.

    `electronico`: sunat.datos_impresion() si es un comprobante electrónico (agrega QR, resumen y leyendas).
    `nota`: la nota de crédito (fila de notas_credito con «documento») cuando se imprime la nota y no la venta."""
    moneda = empresa.get("moneda") or "S/"

    def dibujar(t):
        _encabezado_ticket(t, empresa, logo)
        t.linea()
        if electronico:
            t.centrado(electronico["titulo"].upper(), 0.5, True)
            if electronico.get("prueba"):
                t.centrado("MODO DE PRUEBA - SIN VALOR TRIBUTARIO", -1, True)
        else:
            t.centrado(config.COMPROBANTES.get(venta["tipo"], "Comprobante").upper(), 1, True)
        t.centrado(nota["documento"] if nota else venta["documento"], 2, True)
        if venta["estado"] == "anulada" and not nota:
            t.centrado("*** ANULADA ***", 2, True)
        t.espacio(1)
        t.par("Fecha:", fh_corta(nota["fecha"] if nota else venta["fecha"]), -0.5)
        if nota:
            t.par("Modifica a:", venta["documento"], -0.5, True)
            t.texto(f"Motivo: {electronico.get('motivo') if electronico else nota['motivo']} - "
                    f"{nota['descripcion']}", -0.5)
        if venta.get("usuario"):
            t.par("Atendido por:", venta["usuario"], -0.5)
        cliente = venta.get("cliente_datos") or {}
        if venta["cliente_id"] != config.CLIENTE_VARIOS:
            t.texto(f"Cliente: {venta['cliente']}", -0.5)
            if cliente.get("num_doc"):
                t.texto(f"{config.TIPOS_DOC_CLIENTE.get(cliente.get('tipo_doc'), 'Doc.')}: {cliente['num_doc']}", -0.5)
            if venta["tipo"] == "factura" and cliente.get("direccion"):
                t.texto(f"Dirección: {cliente['direccion']}", -0.5)
        else:
            t.texto("Cliente: Clientes varios", -0.5)
        t.linea()
        t.par("Descripción", "Importe", -0.5, True)
        for item in venta["items"]:
            t.texto(item["descripcion"], -0.5)
            if item.get("series"):
                t.texto(f"  S/N: {item['series']}", -1.5)
            detalle = f"  {cantidad(item['cantidad'])} {item['unidad']} x {_dinero(item['precio'])}"
            if item["descuento"]:
                detalle += f"  (desc. {_dinero(item['descuento'])})"
            t.par(detalle, _dinero(item["total"]), -0.5)
        t.linea()
        for etiqueta, monto in _lineas_totales(venta, empresa, electronico):
            t.par(etiqueta, f"-{moneda} {_dinero(-monto)}" if monto < 0 else f"{moneda} {_dinero(monto)}", -0.5)
        total = electronico["totales"]["total"] if electronico else venta["total"]
        t.par("TOTAL", f"{moneda} {_dinero(total)}", 3, True)
        t.texto(f"SON: {en_letras(total, moneda)}", -1.5)
        t.espacio(1)
        if electronico and not nota and venta["tipo"] == "factura":
            t.par("Forma de pago:", electronico["forma_pago"], -0.5, True)
            for cuota in electronico["cuotas"]:
                t.par(f"  Cuota {cuota['numero']} · vence {fecha_corta(cuota['fecha'])}",
                      f"{moneda} {_dinero(cuota['importe'])}", -1)
        for pago in [] if nota else [p for p in venta["pagos"] if p["tipo"] == "venta"]:
            metodo = config.METODOS_PAGO.get(pago["metodo"], pago["metodo"])
            if pago["metodo"] == "efectivo" and pago["recibido"]:
                t.par(f"{metodo} (recibido)", f"{moneda} {_dinero(pago['recibido'])}", -0.5)
            else:
                referencia = f" · Op. {pago['referencia']}" if pago["referencia"] else ""
                t.par(f"{metodo}{referencia}", f"{moneda} {_dinero(pago['monto'])}", -0.5)
        if venta["vuelto"]:
            t.par("Vuelto", f"{moneda} {_dinero(venta['vuelto'])}", 0.5, True)
        if venta["saldo"] > 0.004 and not nota:
            t.par("SALDO PENDIENTE (crédito)", f"{moneda} {_dinero(venta['saldo'])}", 0, True)
        if venta.get("notas") and not nota:
            t.espacio(1)
            t.texto(f"Nota: {venta['notas']}", -1)
        for leyenda in (electronico or {}).get("leyendas", []):
            t.espacio(0.5)
            t.centrado(leyenda.upper(), -1.5, True)
        t.linea()
        if empresa.get("ticket_mensaje") and not nota:
            t.centrado(empresa["ticket_mensaje"], 0, True)
        if electronico:
            _pie_electronico_ticket(t, electronico)
        elif venta["tipo"] != "nota" and empresa.get("ticket_leyenda"):
            t.centrado(empresa["ticket_leyenda"], -1.5)
        t.centrado(f"{config.APP_NOMBRE}", -2)

    return _renderizar_ticket(ancho, dibujar)


def _pie_electronico_ticket(t, e):
    if e["qr"] and e["informado"]:
        t.espacio(1)
        t.imagen(_qr_png(e["qr"]), 26 if t.ancho >= 70 else 22)
    t.centrado(f"Representación impresa de la {e['titulo']}", -1.5)
    if e["hash"]:
        t.centrado(f"Resumen: {e['hash']}", -2)
    if e["enlace"]:
        t.centrado(f"Consúltalo en: {e['enlace']}", -2)
    if not e["informado"]:
        t.centrado("Comprobante pendiente de envío a SUNAT", -1, True)
    t.espacio(1)


# ── Restaurante ──

def comanda(pedido, area, numero, items, empresa, ancho=80, anulados=None):
    """Comanda para cocina o bar: letra grande, cantidades y notas bien visibles."""
    from .utils import ahora

    def dibujar(t):
        t.centrado(f"{config.AREAS_PREPARACION.get(area, area).upper()} · COMANDA {numero}", 2, True)
        t.centrado(pedido["titulo"], 4, True)
        detalle = [f"{ahora():%H:%M}"]
        if pedido.get("mozo"):
            detalle.append(f"Mozo: {pedido['mozo']}")
        if pedido.get("personas"):
            detalle.append(f"{pedido['personas']} pers.")
        t.centrado(" · ".join(detalle), 0)
        t.linea(punteada=False)
        for item in items:
            t.texto(f"{cantidad(item['cantidad'])}  {item['descripcion']}", 3, True)
            if item.get("notas"):
                t.texto(f"     >> {item['notas']}", 1.5, True)
            t.espacio(1)
        for item in anulados or []:
            t.texto(f"ANULADO: {cantidad(item['cantidad'])} {item['descripcion']}", 1.5, True)
        if pedido.get("notas"):
            t.linea()
            t.texto(f"Nota: {pedido['notas']}", 0)
        t.linea(punteada=False)
        t.espacio(6)

    return _renderizar_ticket(ancho, dibujar)


def precuenta(pedido, empresa, logo=None, ancho=80, propina_pct=0.0):
    """Pre-cuenta de una mesa: detalle de lo consumido y la propina sugerida. No es comprobante de pago."""
    moneda = empresa.get("moneda") or "S/"

    def dibujar(t):
        _encabezado_ticket(t, empresa, logo)
        t.linea()
        t.centrado("PRE-CUENTA", 2, True)
        t.centrado(pedido["titulo"], 0.5, True)
        detalle = [fh_corta(pedido["apertura"])]
        if pedido.get("mozo"):
            detalle.append(f"Mozo: {pedido['mozo']}")
        if pedido.get("personas"):
            detalle.append(f"{pedido['personas']} personas")
        t.centrado(" · ".join(detalle), -0.5)
        t.linea()
        agrupados = {}
        for item in pedido["items"]:
            if item["estado"] == "anulado" or item.get("venta_id"):
                continue
            clave = (item["descripcion"], item["precio"])
            agrupados[clave] = agrupados.get(clave, 0) + item["cantidad"]
        total = 0.0
        for (descripcion, precio), cant in agrupados.items():
            importe = redondear(cant * precio)
            total += importe
            t.texto(descripcion, -0.5)
            t.par(f"  {cantidad(cant)} x {_dinero(precio)}", _dinero(importe), -0.5)
        t.linea()
        t.par("TOTAL", f"{moneda} {_dinero(total)}", 3, True)
        if propina_pct:
            propina = redondear(total * propina_pct / 100)
            t.par(f"Propina sugerida ({propina_pct:g} %)", f"{moneda} {_dinero(propina)}", -0.5)
            t.par("Total con propina", f"{moneda} {_dinero(total + propina)}", 0.5, True)
        if pedido.get("personas") and pedido["personas"] > 1:
            t.par(f"Entre {pedido['personas']} personas", f"{moneda} {_dinero(total / pedido['personas'])} c/u", -1)
        t.linea()
        t.centrado("Este documento no es un comprobante de pago.", -1.5, True)
        t.centrado("Pide tu boleta o factura al pagar.", -1.5)
        t.espacio(2)

    return _renderizar_ticket(ancho, dibujar)


def cierre_caja(resumen, empresa, logo=None, ancho=80):
    """Arqueo de caja (cerrada o parcial si sigue abierta)."""
    caja = resumen["caja"]
    moneda = empresa.get("moneda") or "S/"

    def dibujar(t):
        _encabezado_ticket(t, empresa, logo)
        t.linea()
        t.centrado("CIERRE DE CAJA" if caja["estado"] == "cerrada" else "ARQUEO PARCIAL DE CAJA", 1, True)
        t.centrado(f"Caja N.° {caja['id']}", 0, True)
        t.par("Apertura:", f"{fh_corta(caja['abierta'])} · {caja['usuario']}", -1)
        if caja["cerrada"]:
            t.par("Cierre:", f"{fh_corta(caja['cerrada'])} · {caja['cerrada_por']}", -1)
        t.linea()
        t.par(f"Ventas ({resumen['ventas_n']})", f"{moneda} {_dinero(resumen['ventas_total'])}", 0, True)
        for metodo, total in resumen["por_metodo"].items():
            t.par(f"  {config.METODOS_PAGO.get(metodo, metodo)}", _dinero(total), -0.5)
        if resumen["ventas_credito"]:
            t.par("  Al crédito (por cobrar)", _dinero(resumen["ventas_credito"]), -0.5)
        if resumen["anuladas"]:
            t.par("  Ventas anuladas", str(resumen["anuladas"]), -0.5)
        t.linea()
        t.par("Monto inicial", _dinero(resumen["monto_inicial"]), -0.5)
        t.par("+ Ventas en efectivo", _dinero(resumen["efectivo_ventas"]), -0.5)
        t.par("+ Cobros en efectivo", _dinero(resumen["efectivo_cobros"]), -0.5)
        t.par("+ Otros ingresos", _dinero(resumen["ingresos"]), -0.5)
        t.par("- Egresos", _dinero(resumen["egresos"]), -0.5)
        if resumen["pagos_proveedores"]:
            t.par("- Pagos a proveedores", _dinero(resumen["pagos_proveedores"]), -0.5)
        t.par("EFECTIVO ESPERADO", f"{moneda} {_dinero(caja['esperado'] if caja['esperado'] is not None else resumen['esperado'])}",
              0.5, True)
        if caja["contado"] is not None:
            t.par("EFECTIVO CONTADO", f"{moneda} {_dinero(caja['contado'])}", 0.5, True)
            diferencia = caja["diferencia"] or 0
            t.par("Sobrante" if diferencia > 0 else "Faltante" if diferencia < 0 else "Diferencia",
                  f"{moneda} {_dinero(diferencia)}", 0.5, True)
            try:
                detalle = json.loads(caja["detalle"] or "{}")
            except ValueError:
                detalle = {}
            if detalle:
                t.linea()
                t.texto("Conteo por denominación", -0.5, True)
                for valor, n in detalle.items():
                    if n:
                        t.par(f"  {n} x {moneda} {float(valor):g}", _dinero(float(valor) * n), -1)
        if caja.get("notas"):
            t.texto(f"Notas: {caja['notas']}", -1)
        t.espacio(12)
        t.linea(punteada=False)
        t.centrado("Firma del cajero", -1)

    return _renderizar_ticket(ancho, dibujar)


# ── A4: comprobante y cotización ──

def documento_a4(titulo, numero, fecha, cliente, items, totales, empresa, logo=None, pagos=None, notas="",
                 validez=None, anulada=False, vuelto=0.0, saldo=0.0, electronico=None, referencia=None):
    """Documento A4 con el recuadro del número (comprobante o cotización).

    items: [{"cantidad", "unidad", "descripcion", "precio", "descuento", "total"}]
    totales: {"subtotal", "descuento", "gravado", "exonerado", "impuesto", "total"}"""
    from fpdf import FPDF
    from fpdf.fonts import FontFace

    moneda = empresa.get("moneda") or "S/"
    pdf = FPDF(unit="mm", format="A4")
    fuente, limpio = _preparar(pdf)
    pdf.set_margins(14, 12, 14)
    pdf.set_auto_page_break(True, 18)
    pdf.add_page()
    color = _color(empresa.get("color_primario"))

    # Encabezado: logo y datos a la izquierda, recuadro del documento a la derecha.
    x_texto = 14
    if logo:
        try:
            info = pdf.image(io.BytesIO(logo), x=14, y=12, h=22)
            x_texto = 14 + min(48, float(getattr(info, "rendered_width", 30) or 30)) + 5
        except Exception:
            pass
    pdf.set_xy(x_texto, 13)
    pdf.set_font(fuente, "B", 14)
    pdf.multi_cell(118 - x_texto, 6, limpio(empresa.get("empresa_nombre") or config.APP_NOMBRE),
                   new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(fuente, "", 8.5)
    pdf.set_text_color(80, 80, 90)
    for linea in [l for l in _empresa_lineas(empresa) if not l.startswith("RUC")]:
        pdf.set_x(x_texto)
        pdf.multi_cell(118 - x_texto, 4.2, limpio(linea), new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(20, 20, 30)
    pdf.set_draw_color(*color)
    pdf.set_line_width(0.6)
    pdf.rect(124, 12, 72, 28, round_corners=True, style="D")
    pdf.set_xy(124, 15)
    pdf.set_font(fuente, "B", 10.5)
    if empresa.get("empresa_ruc"):
        pdf.cell(72, 6, limpio(f"R.U.C. {empresa['empresa_ruc']}"), align="C", new_x="LEFT", new_y="NEXT")
    pdf.set_fill_color(*color)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font(fuente, "B", 11)
    pdf.cell(72, 7, limpio(titulo.upper()), align="C", fill=True, new_x="LEFT", new_y="NEXT")
    pdf.set_text_color(20, 20, 30)
    pdf.set_font(fuente, "B", 12)
    pdf.cell(72, 8, limpio(numero), align="C", new_x="LMARGIN", new_y="NEXT")
    if anulada:
        pdf.set_text_color(200, 30, 30)
        pdf.set_font(fuente, "B", 12)
        pdf.set_xy(124, 41)
        pdf.cell(72, 6, "ANULADA", align="C")
        pdf.set_text_color(20, 20, 30)

    # Cliente
    pdf.set_y(max(pdf.get_y(), 46))
    pdf.set_line_width(0.2)
    pdf.set_draw_color(200, 205, 215)
    y0 = pdf.get_y()
    pdf.set_font(fuente, "", 9)
    cliente = cliente or {}
    filas = [("Cliente", cliente.get("nombre") or "Clientes varios")]
    if cliente.get("num_doc"):
        filas.append((config.TIPOS_DOC_CLIENTE.get(cliente.get("tipo_doc"), "Documento"), cliente["num_doc"]))
    if cliente.get("direccion"):
        filas.append(("Dirección", cliente["direccion"]))
    filas.append(("Fecha de emisión", fecha))
    if validez:
        filas.append(("Válida hasta", validez))
    for etiqueta, valor in referencia or []:
        filas.append((etiqueta, valor))
    if electronico and electronico.get("cuotas") is not None and not referencia and titulo.lower().startswith("fact"):
        filas.append(("Forma de pago", electronico["forma_pago"] + "".join(
            f" · cuota {c['numero']}: {moneda} {_dinero(c['importe'])} al {fecha_corta(c['fecha'])}"
            for c in electronico["cuotas"])))
    for etiqueta, valor in filas:
        pdf.set_x(16)
        pdf.set_font(fuente, "B", 9)
        pdf.cell(34, 5.2, limpio(etiqueta + ":"))
        pdf.set_font(fuente, "", 9)
        pdf.multi_cell(0, 5.2, limpio(valor), new_x="LMARGIN", new_y="NEXT")
    pdf.rect(14, y0 - 1.5, 182, pdf.get_y() - y0 + 3, round_corners=True)
    pdf.ln(5)

    # Ítems
    encabezado = FontFace(emphasis="BOLD", color=(255, 255, 255), fill_color=color, size_pt=8.5)
    pdf.set_font(fuente, "", 8.5)
    pdf.set_fill_color(245, 247, 250)   # las filas alternas toman el color de relleno vigente
    with pdf.table(col_widths=(14, 16, 82, 22, 20, 28), text_align=("RIGHT", "CENTER", "LEFT", "RIGHT", "RIGHT",
                                                                    "RIGHT"),
                   headings_style=encabezado, line_height=5, cell_fill_color=(245, 247, 250), cell_fill_mode="ROWS",
                   borders_layout="HORIZONTAL_LINES", padding=(1.2, 1.5), repeat_headings=1, v_align="MIDDLE") as tabla:
        fila = tabla.row()
        for titulo_col in ("Cant.", "Unid.", "Descripción", "P. unit.", "Dscto.", "Importe"):
            fila.cell(titulo_col)
        for item in items:
            fila = tabla.row()
            fila.cell(cantidad(item["cantidad"]))
            fila.cell(limpio(item.get("unidad") or ""))
            fila.cell(limpio(item["descripcion"]))
            fila.cell(_dinero(item["precio"]))
            fila.cell(_dinero(item["descuento"]) if item.get("descuento") else "")
            fila.cell(_dinero(item["total"]))
    pdf.ln(3)

    # Totales
    lineas = _lineas_totales(totales, empresa, electronico)
    if electronico:
        totales = dict(totales, total=electronico["totales"]["total"])
    y_totales = pdf.get_y()
    for etiqueta, valor in lineas:
        pdf.set_x(130)
        pdf.set_font(fuente, "", 9)
        pdf.cell(36, 5.5, limpio(etiqueta))
        texto_valor = f"-{moneda} {_dinero(-valor)}" if valor < 0 else f"{moneda} {_dinero(valor)}"
        pdf.cell(30, 5.5, limpio(texto_valor), align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(130)
    pdf.set_fill_color(*color)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font(fuente, "B", 11)
    pdf.cell(36, 8, " TOTAL", fill=True)
    pdf.cell(30, 8, f"{moneda} {_dinero(totales['total'])} ", align="R", fill=True, new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(20, 20, 30)
    fin_totales = pdf.get_y()
    pdf.set_xy(14, y_totales)
    pdf.set_font(fuente, "", 8.5)
    pdf.multi_cell(110, 4.6, limpio(f"SON: {en_letras(totales['total'], moneda)}"), new_x="LMARGIN", new_y="NEXT")
    if pagos:
        pdf.ln(1)
        for pago in pagos:
            metodo = config.METODOS_PAGO.get(pago["metodo"], pago["metodo"])
            referencia = f" (op. {pago['referencia']})" if pago.get("referencia") else ""
            pdf.multi_cell(110, 4.6, limpio(f"Pago: {metodo}{referencia} · {moneda} {_dinero(pago['monto'])}"),
                           new_x="LMARGIN", new_y="NEXT")
    if vuelto:
        pdf.multi_cell(110, 4.6, limpio(f"Vuelto: {moneda} {_dinero(vuelto)}"), new_x="LMARGIN", new_y="NEXT")
    if saldo and saldo > 0.004:
        pdf.set_font(fuente, "B", 9)
        pdf.multi_cell(110, 5, limpio(f"Saldo pendiente (crédito): {moneda} {_dinero(saldo)}"), new_x="LMARGIN",
                       new_y="NEXT")
    pdf.set_y(max(pdf.get_y(), fin_totales) + 6)
    if notas:
        pdf.set_font(fuente, "B", 9)
        pdf.cell(0, 5, "Observaciones", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font(fuente, "", 8.5)
        pdf.multi_cell(0, 4.6, limpio(notas), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(3)
    if electronico:
        for leyenda in electronico.get("leyendas", []):
            pdf.set_font(fuente, "B", 8.5)
            pdf.multi_cell(0, 4.6, limpio(leyenda.upper()), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2)
        y_qr = pdf.get_y()
        x_texto = 14
        if electronico["qr"] and electronico["informado"]:
            pdf.image(io.BytesIO(_qr_png(electronico["qr"], 6)), x=14, y=y_qr, w=28, h=28)
            x_texto = 46
        pdf.set_xy(x_texto, y_qr + 2)
        pdf.set_font(fuente, "B", 8.5)
        pdf.multi_cell(0, 4.4, limpio(f"Representación impresa de la {electronico['titulo']}"), new_x="LMARGIN",
                       new_y="NEXT")
        pdf.set_font(fuente, "", 8)
        detalles = []
        if electronico.get("prueba"):
            detalles.append("MODO DE PRUEBA: este comprobante no se envió a SUNAT y no tiene valor tributario.")
        if electronico["hash"]:
            detalles.append(f"Valor resumen: {electronico['hash']}")
        if electronico["enlace"]:
            detalles.append(f"Consúltalo en: {electronico['enlace']}")
        if not electronico["informado"]:
            detalles.append("Comprobante pendiente de envío a SUNAT.")
        for detalle in detalles:
            pdf.set_x(x_texto)
            pdf.multi_cell(0, 4.2, limpio(detalle), new_x="LMARGIN", new_y="NEXT")
        pdf.set_y(max(pdf.get_y(), y_qr + (30 if x_texto > 14 else 0)) + 2)
    pdf.set_font(fuente, "", 8)
    pdf.set_text_color(110, 110, 120)
    if empresa.get("ticket_mensaje") and not referencia:
        pdf.multi_cell(0, 4.4, limpio(empresa["ticket_mensaje"]), align="C", new_x="LMARGIN", new_y="NEXT")
    if titulo.lower() not in ("nota de venta", "cotización") and empresa.get("ticket_leyenda") and not electronico:
        pdf.multi_cell(0, 4.4, limpio(empresa["ticket_leyenda"]), align="C", new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())


def comprobante_a4(venta, empresa, logo=None, electronico=None, nota=None):
    items = [{"cantidad": i["cantidad"], "unidad": i["unidad"],
              "descripcion": i["descripcion"] + (f" (S/N: {i['series']})" if i.get("series") else ""),
              "precio": i["precio"], "descuento": i["descuento"], "total": i["total"]} for i in venta["items"]]
    titulo = electronico["titulo"] if electronico else config.COMPROBANTES.get(venta["tipo"], "Comprobante")
    if nota:
        motivo = (electronico or {}).get("motivo") or nota["motivo"]
        return documento_a4(titulo, nota["documento"], fh_corta(nota["fecha"]), venta.get("cliente_datos"), items,
                            venta, empresa, logo, electronico=electronico,
                            referencia=[("Modifica a", venta["documento"]),
                                        ("Motivo", f"{motivo} - {nota['descripcion']}")])
    return documento_a4(titulo, venta["documento"],
                        fh_corta(venta["fecha"]), venta.get("cliente_datos"), items, venta, empresa, logo,
                        pagos=[p for p in venta["pagos"] if p["tipo"] == "venta" and not p["anulado"]],
                        notas=venta.get("notas") or "", anulada=venta["estado"] == "anulada", vuelto=venta["vuelto"],
                        saldo=venta["saldo"], electronico=electronico)


def cotizacion(items, totales, cliente, empresa, logo=None, numero="", fecha=None, validez=None, notas=""):
    from datetime import timedelta

    from .utils import hoy
    fecha = fecha or hoy()
    validez = validez or fecha + timedelta(days=int(empresa.get("cotizacion_dias") or 7))
    return documento_a4("Cotización", numero or f"COT-{fecha:%Y%m%d}", fecha_corta(fecha), cliente, items, totales,
                        empresa, logo, notas=notas or "Precios sujetos a disponibilidad de stock.",
                        validez=fecha_corta(validez))


def comprobante(venta, empresa, logo=None, electronico=None, nota=None):
    """El comprobante en el formato elegido en Ajustes (ticket de 80/58 mm o A4)."""
    ancho = int(empresa.get("ticket_ancho") or 0)
    if ancho in (58, 80):
        return ticket(venta, empresa, logo, ancho, electronico, nota)
    return comprobante_a4(venta, empresa, logo, electronico, nota)


# ── Etiquetas ──

def etiquetas(items, empresa, formato="mediana", precio=True, nombre_empresa=False):
    """Hoja A4 de etiquetas. `items`: [(producto, copias)]; el código es el de barras o, si no hay, el interno."""
    from fpdf import FPDF

    _, columnas, filas, ancho, alto = FORMATOS_ETIQUETA.get(formato, FORMATOS_ETIQUETA["mediana"])
    moneda = empresa.get("moneda") or "S/"
    pdf = FPDF(unit="mm", format="A4")
    fuente, limpio = _preparar(pdf)
    pdf.set_auto_page_break(False)
    margen_x = (210 - columnas * ancho) / 2
    margen_y = (297 - filas * alto) / 2
    lista = [p for p, copias in items for _ in range(max(0, int(copias)))]
    if not lista:
        raise ValueError("No hay etiquetas para imprimir")
    chica = formato == "chica"
    for n, producto in enumerate(lista):
        posicion = n % (columnas * filas)
        if posicion == 0:
            pdf.add_page()
        x = margen_x + (posicion % columnas) * ancho
        y = margen_y + (posicion // columnas) * alto
        pdf.set_draw_color(215, 215, 220)
        pdf.set_line_width(0.1)
        pdf.set_dash_pattern(dash=0.6, gap=0.8)
        pdf.rect(x, y, ancho, alto)
        pdf.set_dash_pattern()
        pad = 1.6 if chica else 2.4
        cx, cy, cw = x + pad, y + pad, ancho - 2 * pad
        pdf.set_text_color(20, 20, 30)
        if nombre_empresa and not chica:
            pdf.set_font(fuente, "", 5.5)
            pdf.set_xy(cx, cy)
            pdf.cell(cw, 2.4, limpio(empresa.get("empresa_nombre") or ""), align="C")
            cy += 2.6
        pdf.set_font(fuente, "B", 6.2 if chica else 7.6)
        pdf.set_xy(cx, cy)
        pdf.multi_cell(cw, 2.7 if chica else 3.2, limpio(producto["nombre"]), align="C", max_line_height=3.3,
                       new_x="LEFT", new_y="NEXT")
        cy = y + (7 if chica else 10.5)
        codigo = (producto.get("barras") or "").strip() or producto["codigo"]
        alto_barras = alto - (7 + 9.5 if chica else 10.5 + (13 if precio else 8))
        if precio:
            alto_barras = max(5.0, alto_barras)
        dibujar_barras(pdf, codigo, cx, cy, cw * (0.95 if chica else 0.9), max(5.0, alto_barras))
        cy += max(5.0, alto_barras) + 0.5
        pdf.set_font(fuente, "", 5.5 if chica else 6.5)
        pdf.set_xy(cx, cy)
        pdf.cell(cw, 2.6, limpio(codigo), align="C")
        if precio:
            pdf.set_font(fuente, "B", 9.5 if chica else 13)
            pdf.set_xy(cx, y + alto - pad - (3.8 if chica else 5.4))
            pdf.cell(cw, 3.8 if chica else 5.4, limpio(f"{moneda} {_dinero(producto['precio'])}"), align="C")
    return bytes(pdf.output())


def _color(color):
    """El color de la marca oscurecido lo justo para que el texto blanco encima se lea (contraste ≥ 4.5)."""
    color = (color or "#0F766E").lstrip("#")
    base = tuple(int(color[i:i + 2], 16) for i in (0, 2, 4))

    def luminancia(rgb):
        canales = [c / 255 for c in rgb]
        canales = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in canales]
        return 0.2126 * canales[0] + 0.7152 * canales[1] + 0.0722 * canales[2]
    tono, paso = base, 0.0
    while 1.05 / (luminancia(tono) + 0.05) < 4.5 and paso < 0.9:
        paso += 0.03
        tono = tuple(round(c * (1 - paso)) for c in base)
    return tono
