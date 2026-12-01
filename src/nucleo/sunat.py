"""Facturación electrónica: boletas, facturas y notas de crédito electrónicas ante SUNAT.

Cómo está armado (ver reports/Facturación electrónica SUNAT para InventaPro.md):
- La numeración, los estados, los plazos y el archivo viven en InventaPro; el proveedor solo construye el XML, lo
  firma y lo envía. Así se puede cambiar de proveedor (o pasar a firmar en la PC) sin tocar el resto del programa.
- Cada comprobante electrónico es una fila de `cpe`. Nace «pendiente» dentro de la misma transacción que la venta y
  un ciclo en segundo plano lo envía, consulta los que esperan respuesta de SUNAT y comunica las bajas. Sin internet,
  la venta no se detiene: el comprobante queda en cola y se envía al volver la conexión, dentro del plazo legal
  (3 días calendario las facturas; las boletas tienen más, pero se toma un margen prudente).
- Estados: pendiente → enviado (registrado, esperando a SUNAT) → aceptado / observado / rechazado.
  «error» = el proveedor lo devolvió por datos o configuración (no llegó a SUNAT): se corrige y se reintenta con el
  mismo número. «rechazado» = SUNAT lo rechazó: el número queda usado y la venta necesita un comprobante nuevo.
- Anular: si el comprobante ya se entregó, nota de crédito (01 anulación, 06 devolución total…); si no llegó al
  cliente y no pasaron 7 días, comunicación de baja. Ambas devuelven el stock con ventas.anular_en().

Proveedores (interfaz «emisor»: emitir, consultar, anular, consultar_baja, probar):
- EmisorPrueba: simula la emisión (QR y resumen locales) sin enviar nada. Para capacitar y probar.
- EmisorNubefact: API JSON de Nubefact (PSE/OSE autorizado), en la nube o la versión OFFLINE en localhost, o
  cualquier PSE compatible con ese formato.
"""

import base64
import hashlib
import json
import threading
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from . import config
from .utils import ahora, documento_venta, fh_texto, redondear, ruc_valido

ESTADOS = {
    "pendiente": "Por enviar",
    "enviado": "Esperando a SUNAT",
    "aceptado": "Aceptado",
    "observado": "Aceptado con observaciones",
    "rechazado": "Rechazado",
    "error": "Con error",
    "anulado": "Dado de baja",
}
INFORMADOS = ("enviado", "aceptado", "observado")     # el proveedor ya lo tiene: vale como comprobante
TIPOS = {"factura": ("01", "Factura electrónica"), "boleta": ("03", "Boleta de venta electrónica"),
         "nota_credito": ("07", "Nota de crédito electrónica")}
DOC_CLIENTE = {"DNI": "1", "RUC": "6", "CE": "4", "PAS": "7"}
AFECTACION = {"gravado": "10", "exonerado": "20", "inafecto": "30"}
MONTO_IDENTIFICAR = 700.0          # boleta: por encima de este total hay que identificar al comprador
DIAS_ENVIO = {"F": 3, "B": 5}      # días calendario para enviar (facturas 3; boletas: margen prudente)
DIAS_BAJA = 7
LEYENDA_AMAZONIA = "Bienes transferidos en la Amazonía región selva para ser consumidos en la misma"
TIEMPO_ESPERA = 25                 # segundos por llamada al proveedor
CAMPOS_PESADOS = ("pdf_zip_base64", "xml_zip_base64", "cdr_zip_base64")


class ErrorConexion(Exception):
    """No hubo respuesta del proveedor (sin internet, caído o lento): se reintenta solo."""


@dataclass
class Respuesta:
    estado: str                    # pendiente | enviado | aceptado | observado | rechazado | error
    codigo: str = ""
    mensaje: str = ""
    hash: str = ""
    qr: str = ""
    enlace: str = ""
    enlace_pdf: str = ""
    enlace_xml: str = ""
    enlace_cdr: str = ""
    ticket: str = ""
    datos: dict = field(default_factory=dict)


# ── Reglas ──

def activo(ajustes):
    return bool(ajustes.get("sunat_activo"))


def es_electronico(tipo, ajustes):
    return activo(ajustes) and tipo in ("boleta", "factura")


def validar_serie(serie, tipo):
    """Series electrónicas: 4 caracteres; F para facturas y sus notas, B para boletas y las suyas."""
    serie = (serie or "").strip().upper()
    letra = "F" if tipo in ("factura", "nc_factura") else "B"
    if len(serie) != 4 or not serie.isalnum() or serie[0] != letra:
        nombre = {"factura": "facturas", "boleta": "boletas", "nc_factura": "notas de crédito de facturas",
                  "nc_boleta": "notas de crédito de boletas"}[tipo]
        raise ValueError(f"La serie de {nombre} debe tener 4 caracteres y empezar con {letra} (por ejemplo "
                         f"{letra}{'C' if tipo.startswith('nc') else '0'}01)")
    return serie


def validar_configuracion(ajustes):
    """Lo que debe estar bien antes de activar la emisión. Devuelve la lista de problemas (vacía = listo)."""
    problemas = []
    if not ruc_valido(str(ajustes.get("empresa_ruc") or "")):
        problemas.append("Registra el RUC del negocio (Ajustes › Negocio y marca)")
    for tipo, clave in (("boleta", "serie_boleta"), ("factura", "serie_factura"), ("nc_boleta", "serie_nc_boleta"),
                        ("nc_factura", "serie_nc_factura")):
        try:
            validar_serie(ajustes.get(clave), tipo)
        except ValueError as e:
            problemas.append(str(e))
    if ajustes.get("sunat_proveedor") in ("nubefact", "nubefact_local"):
        if not str(ajustes.get("sunat_ruta") or "").startswith(("http://", "https://")):
            problemas.append("Escribe la ruta (URL) de la API del proveedor")
        if not ajustes.get("sunat_token"):
            problemas.append("Escribe el token de la API del proveedor")
    return problemas


def validar_venta(tipo, cliente, total, saldo, vence, ajustes):
    """Reglas de SUNAT para una boleta o factura electrónica (lanza ValueError con el motivo)."""
    if tipo == "factura" and ajustes.get("sunat_regimen") == "nrus":
        raise ValueError("En el Nuevo RUS no se emiten facturas: elige boleta")
    serie = ajustes.get(f"serie_{tipo}") or config.SERIES_DEFECTO[tipo]
    validar_serie(serie, tipo)
    if tipo == "factura" and not ruc_valido(cliente.get("num_doc") or ""):
        raise ValueError("El RUC del cliente no es válido: revisa sus datos antes de emitir la factura")
    identificado = cliente["id"] != config.CLIENTE_VARIOS and cliente.get("tipo_doc") in DOC_CLIENTE \
        and (cliente.get("num_doc") or "").strip()
    if tipo == "boleta" and total > MONTO_IDENTIFICAR + 0.004 and not identificado:
        raise ValueError(f"Una boleta de más de S/ {MONTO_IDENTIFICAR:,.0f} necesita el nombre y el DNI (u otro "
                         "documento) del cliente")
    if tipo == "boleta" and cliente.get("tipo_doc") == "DNI" and identificado \
            and len((cliente.get("num_doc") or "").strip()) != 8:
        raise ValueError("El DNI del cliente debe tener 8 dígitos")
    if tipo == "factura" and saldo > 0.004 and not vence:
        raise ValueError("Indica la fecha de pago del saldo: la factura al crédito la exige")


def fecha_limite(fila):
    """Último día para que el comprobante llegue a SUNAT."""
    dia = datetime.fromisoformat(fila["fecha"][:19]).date()
    return dia + timedelta(days=DIAS_ENVIO.get(fila["serie"][:1], 3))


def baja_posible(fila, hoy=None):
    """La comunicación de baja solo procede dentro de los 7 días de la emisión y si el comprobante se informó."""
    hoy = hoy or ahora().date()
    dia = datetime.fromisoformat(fila["fecha"][:19]).date()
    return fila["estado"] in INFORMADOS + ("pendiente",) and (hoy - dia).days <= DIAS_BAJA \
        and not fila.get("baja_estado")


# ── Cola ──

def encolar(con, origen, origen_id, tipo, serie, numero, fecha):
    """Agrega el comprobante a la cola de envío (dentro de la transacción de la venta o de la nota)."""
    con.execute("INSERT INTO cpe (origen, origen_id, tipo, serie, numero, fecha, estado, actualizado) "
                "VALUES (?, ?, ?, ?, ?, ?, 'pendiente', ?)", (origen, origen_id, tipo, serie, numero, fecha, fecha))


_SELECT_CPE = (
    "SELECT e.*, COALESCE(v.total, n.total) AS total, COALESCE(c.nombre, c2.nombre) AS cliente, "
    "COALESCE(v.id, n.venta_id) AS venta_id, v2.serie AS ref_serie, v2.numero AS ref_numero, v2.tipo AS ref_tipo, "
    "COALESCE(v.estado, v2.estado) AS venta_estado "
    "FROM cpe e "
    "LEFT JOIN ventas v ON e.origen = 'venta' AND v.id = e.origen_id "
    "LEFT JOIN clientes c ON c.id = v.cliente_id "
    "LEFT JOIN notas_credito n ON e.origen = 'nota' AND n.id = e.origen_id "
    "LEFT JOIN ventas v2 ON v2.id = n.venta_id "
    "LEFT JOIN clientes c2 ON c2.id = v2.cliente_id ")


def _con_documento(fila):
    if fila:
        fila["documento"] = documento_venta(fila["serie"], fila["numero"])
        if fila.get("ref_serie"):
            fila["referencia"] = documento_venta(fila["ref_serie"], fila["ref_numero"])
    return fila


def obtener(db, cpe_id):
    return _con_documento(db._uno(_SELECT_CPE + "WHERE e.id = ?", (cpe_id,)))


def de_venta(db, venta_id):
    return _con_documento(db._uno(_SELECT_CPE + "WHERE e.origen = 'venta' AND e.origen_id = ?", (venta_id,)))


def notas_de_venta(db, venta_id):
    """Notas de crédito emitidas sobre la venta, con el estado de su envío."""
    filas = db._consultar("SELECT n.*, e.id AS cpe_id, e.estado, e.mensaje FROM notas_credito n "
                          "LEFT JOIN cpe e ON e.origen = 'nota' AND e.origen_id = n.id WHERE n.venta_id = ? "
                          "ORDER BY n.id", (venta_id,))
    for f in filas:
        f["documento"] = documento_venta(f["serie"], f["numero"])
    return filas


def listar(db, desde=None, hasta=None, estados=None, limite=500):
    sql, parametros = _SELECT_CPE + "WHERE 1 = 1 ", []
    if desde and hasta:
        sql += "AND substr(e.fecha, 1, 10) BETWEEN ? AND ? "
        parametros += [str(desde), str(hasta)]
    if estados:
        sql += f"AND e.estado IN ({', '.join('?' * len(estados))}) "
        parametros += list(estados)
    sql += f"ORDER BY e.id DESC LIMIT {int(limite)}"
    return [_con_documento(f) for f in db._consultar(sql, parametros)]


def contar(db, hoy=None):
    """Resumen para el panel y la barra de estado."""
    hoy = hoy or ahora().date()
    filas = db._consultar("SELECT estado, serie, fecha, baja_estado FROM cpe")
    resumen = {"pendiente": 0, "enviado": 0, "aceptado": 0, "observado": 0, "rechazado": 0, "error": 0,
               "anulado": 0, "bajas": 0, "vence_pronto": 0, "primer_vencimiento": None, "total": len(filas)}
    for f in filas:
        resumen[f["estado"]] = resumen.get(f["estado"], 0) + 1
        if f["baja_estado"] in ("pendiente", "enviada"):
            resumen["bajas"] += 1
        if f["estado"] in ("pendiente", "error"):
            limite = fecha_limite(f)
            if resumen["primer_vencimiento"] is None or limite < resumen["primer_vencimiento"]:
                resumen["primer_vencimiento"] = limite
            if (limite - hoy).days <= 1:
                resumen["vence_pronto"] += 1
    resumen["por_enviar"] = resumen["pendiente"] + resumen["enviado"]
    resumen["con_problemas"] = resumen["error"] + resumen["rechazado"]
    return resumen


# ── Documento (independiente del proveedor) ──

def _prorratear(importes, descuento):
    """Reparte el descuento global entre las líneas para que la suma cuadre al céntimo."""
    subtotal = redondear(sum(importes))
    neto = redondear(subtotal - (descuento or 0))
    if not importes or not descuento or subtotal <= 0:
        return list(importes)
    netos = [redondear(i * neto / subtotal) for i in importes]
    diferencia = redondear(neto - sum(netos))
    if diferencia:
        mayor = max(range(len(netos)), key=lambda k: netos[k])
        netos[mayor] = redondear(netos[mayor] + diferencia)
    return netos


def _unidad_sunat(item, unidades):
    if float(item.get("factor") or 1) != 1:     # presentación (caja x 12, paquete x 50): se vende como unidad
        return "NIU"
    codigo = (item.get("unidad") or item.get("unidad_producto") or "UND").upper()
    propia = (unidades.get(codigo) or {}).get("sunat")
    return propia or config.UNIDADES_SUNAT.get(codigo, "NIU")


def lineas_y_totales(db, venta, ajustes):
    """Líneas del comprobante (valor sin IGV, IGV y precio con IGV por línea) y totales que cuadran exactamente con
    lo cobrado. El descuento global se reparte dentro de los precios (evita los descuentos globales de SUNAT)."""
    tasa = float(ajustes.get("impuesto_pct") or 0) / 100
    incluye = bool(ajustes.get("precios_incluyen_impuesto", True))
    amazonia = bool(ajustes.get("sunat_amazonia"))
    unidades = {u["codigo"].upper(): u for u in db.unidades()}
    defecto = str(ajustes.get("sunat_codigo_producto") or "").strip()
    items = venta["items"]
    netos = _prorratear([float(i["total"]) for i in items], float(venta.get("descuento") or 0))
    lineas = []
    for item, neto in zip(items, netos):
        afectacion = item.get("impuesto") or "gravado"
        if afectacion == "gravado" and (amazonia or tasa <= 0):
            afectacion = "exonerado"
        cantidad_ = float(item["cantidad"])
        if afectacion == "gravado":
            if incluye:
                total = neto
                valor = redondear(total / (1 + tasa))
            else:
                valor = neto
                total = redondear(valor * (1 + tasa))
            igv = redondear(total - valor)
        else:
            valor = total = neto
            igv = 0.0
        lineas.append({
            "codigo": item.get("codigo") or "", "codigo_sunat": (item.get("codigo_sunat") or defecto or "").strip(),
            "descripcion": item["descripcion"] + (f" S/N: {item['series']}" if item.get("series") else ""),
            "unidad": "ZZ" if (item.get("unidad") or "").upper() == "SRV"
            else _unidad_sunat(item, unidades), "cantidad": cantidad_, "valor": valor, "igv": igv, "total": total,
            "afectacion": AFECTACION[afectacion], "icbper": float(item.get("icbper") or 0),
            "bolsas": cantidad_ * float(item.get("factor") or 1) if item.get("icbper") else 0})
    icbper = redondear(sum(l["icbper"] for l in lineas))
    objetivo = redondear(float(venta["total"]) - icbper)
    diferencia = redondear(objetivo - sum(l["total"] for l in lineas))
    if lineas and abs(diferencia) >= 0.005:   # redondeo del IGV agregado: lo absorbe la línea gravada mayor
        candidatas = [l for l in lineas if l["afectacion"] == "10"] or lineas
        linea = max(candidatas, key=lambda l: l["total"])
        linea["total"] = redondear(linea["total"] + diferencia)
        if linea["afectacion"] == "10":
            linea["igv"] = redondear(linea["igv"] + diferencia)
        else:
            linea["valor"] = redondear(linea["valor"] + diferencia)
    for l in lineas:
        l["valor_unitario"] = round(l["valor"] / l["cantidad"], 10) if l["cantidad"] else 0.0
        l["precio_unitario"] = round(l["total"] / l["cantidad"], 10) if l["cantidad"] else 0.0
    suma = lambda clave, afect: redondear(sum(l[clave] for l in lineas if l["afectacion"] == afect))  # noqa: E731
    totales = {"gravada": suma("valor", "10"), "exonerada": suma("valor", "20"), "inafecta": suma("valor", "30"),
               "igv": redondear(sum(l["igv"] for l in lineas)), "icbper": icbper,
               "total": redondear(sum(l["total"] for l in lineas) + icbper)}
    return lineas, totales


def documento(db, fila, ajustes):
    """Todo lo que necesita cualquier proveedor para emitir el comprobante de la fila `cpe`."""
    from . import ventas
    nota = None
    if fila["origen"] == "venta":
        venta = ventas.obtener(db, fila["origen_id"])
    else:
        nota = db._uno("SELECT * FROM notas_credito WHERE id = ?", (fila["origen_id"],))
        venta = ventas.obtener(db, nota["venta_id"])
    lineas, totales = lineas_y_totales(db, venta, ajustes)
    cliente = venta.get("cliente_datos") or {}
    tipo_doc = DOC_CLIENTE.get(cliente.get("tipo_doc"))
    numero_doc = (cliente.get("num_doc") or "").strip()
    varios = cliente.get("id") == config.CLIENTE_VARIOS or not tipo_doc or not numero_doc
    credito = fila["tipo"] == "factura" and float(venta.get("saldo") or 0) > 0.004 and venta["estado"] != "anulada"
    pagos = [p for p in venta["pagos"] if p["tipo"] == "venta" and not p["anulado"]]
    doc = {
        "tipo": fila["tipo"], "serie": fila["serie"], "numero": int(fila["numero"]), "fecha": fila["fecha"],
        "ruc": str(ajustes.get("empresa_ruc") or ""), "moneda": "USD" if ajustes.get("moneda") in ("$", "US$")
        else "PEN", "igv_pct": float(ajustes.get("impuesto_pct") or 0),
        "cliente": {"tipo": "-" if varios else tipo_doc, "numero": "-" if varios else numero_doc,
                    "nombre": "CLIENTES VARIOS" if varios else cliente.get("nombre") or "",
                    "direccion": cliente.get("direccion") or "", "correo": cliente.get("correo") or ""},
        "lineas": lineas, "totales": totales,
        "amazonia": any(l["afectacion"] == "20" for l in lineas) and bool(ajustes.get("sunat_amazonia")),
        "forma_pago": "credito" if credito else "contado",
        "cuotas": [{"numero": 1, "fecha": venta.get("vence") or str(date.today()), "importe": venta["saldo"]}]
        if credito else [],
        "medio_pago": ", ".join(dict.fromkeys(config.METODOS_PAGO.get(p["metodo"], p["metodo"]) for p in pagos)),
        "observaciones": venta.get("notas") or "",
        "enviar_cliente": bool(ajustes.get("sunat_enviar_cliente")) and bool(cliente.get("correo")),
        "codigo_producto": str(ajustes.get("sunat_codigo_producto") or ""),
    }
    if nota:
        doc["referencia"] = {"tipo": venta["tipo"], "serie": venta["serie"], "numero": int(venta["numero"]),
                             "motivo": nota["motivo"], "descripcion": nota["descripcion"]}
    return doc


def cadena_qr(doc, valor_resumen=""):
    """Texto del QR según SUNAT: RUC|TIPO|SERIE|NÚMERO|IGV|TOTAL|FECHA|TIPO DOC|NÚM DOC|VALOR RESUMEN|."""
    t = doc["totales"]
    return "|".join([doc["ruc"], TIPOS[doc["tipo"]][0], doc["serie"], str(doc["numero"]), f"{t['igv']:.2f}",
                      f"{t['total']:.2f}", doc["fecha"][:10], doc["cliente"]["tipo"], doc["cliente"]["numero"],
                      valor_resumen]) + "|"


# ── Proveedores ──

class EmisorPrueba:
    """Simula al proveedor: acepta todo al instante y no envía nada a SUNAT."""
    nombre = "prueba"

    def _resumen(self, doc):
        crudo = json.dumps(doc, sort_keys=True, default=str, ensure_ascii=False).encode("utf-8")
        return base64.b64encode(hashlib.sha256(crudo).digest()).decode("ascii")[:28]

    def emitir(self, doc):
        valor = self._resumen(doc)
        return Respuesta("aceptado", "0", f"{TIPOS[doc['tipo']][1]} {doc['serie']}-{doc['numero']} aceptada en modo "
                                          "de prueba (no se envió a SUNAT)", hash=valor, qr=cadena_qr(doc, valor))

    def consultar(self, doc):
        return self.emitir(doc)

    def anular(self, doc, motivo):
        return Respuesta("aceptado", "0", "Baja registrada en modo de prueba (no se envió a SUNAT)",
                         ticket=f"PRUEBA-{doc['serie']}-{doc['numero']}")

    def consultar_baja(self, doc):
        return self.anular(doc, "")

    def probar(self):
        return "Modo de prueba listo: los comprobantes se simulan y no se envían a SUNAT."


class EmisorNubefact:
    """API JSON de Nubefact (también su versión OFFLINE y PSE compatibles).

    Cada cuenta tiene una RUTA (URL) y un TOKEN; todas las operaciones son POST con JSON."""
    nombre = "nubefact"
    TIPO = {"factura": 1, "boleta": 2, "nota_credito": 3}
    IGV = {"10": 1, "20": 8, "30": 9}            # gravado, exonerado e inafecto (operación onerosa)
    CONFIGURACION = {10, 11, 12, 50, 51}          # token, ruta o cuenta: hay que revisar los ajustes

    def __init__(self, ruta, token, abrir=None):
        self.ruta = ruta.strip()
        token = token.strip()
        self.autorizacion = token if token.lower().startswith("token") else f'Token token="{token}"'
        self._abrir = abrir or urllib.request.urlopen

    def _post(self, datos):
        pedido = urllib.request.Request(self.ruta, data=json.dumps(datos, ensure_ascii=False).encode("utf-8"),
                                        method="POST", headers={"Authorization": self.autorizacion,
                                                                "Content-Type": "application/json"})
        try:
            with self._abrir(pedido, timeout=TIEMPO_ESPERA) as respuesta:
                cuerpo = respuesta.read()
        except urllib.error.HTTPError as e:      # Nubefact responde los errores con JSON y código 4xx
            cuerpo = e.read() if e.code < 500 else b""
            if not cuerpo:
                raise ErrorConexion(f"El proveedor respondió con error {e.code}") from e
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise ErrorConexion(f"Sin conexión con el proveedor ({getattr(e, 'reason', e)})") from e
        try:
            return json.loads(cuerpo.decode("utf-8"))
        except ValueError as e:
            raise ErrorConexion("El proveedor devolvió una respuesta que no se pudo leer") from e

    @staticmethod
    def _fecha(texto):
        return datetime.fromisoformat(str(texto)[:10]).strftime("%d-%m-%Y")

    def _json(self, doc):
        t, c = doc["totales"], doc["cliente"]
        datos = {
            "operacion": "generar_comprobante", "tipo_de_comprobante": self.TIPO[doc["tipo"]],
            "serie": doc["serie"], "numero": doc["numero"], "sunat_transaction": 1,
            "cliente_tipo_de_documento": c["tipo"], "cliente_numero_de_documento": c["numero"],
            "cliente_denominacion": c["nombre"][:100], "cliente_direccion": c["direccion"][:100],
            "cliente_email": c["correo"] if doc["enviar_cliente"] else "",
            "fecha_de_emision": self._fecha(doc["fecha"]), "moneda": 2 if doc["moneda"] == "USD" else 1,
            "porcentaje_de_igv": doc["igv_pct"], "total_gravada": t["gravada"] or "",
            "total_exonerada": t["exonerada"] or "", "total_inafecta": t["inafecta"] or "",
            "total_igv": t["igv"], "total_impuestos_bolsas": t["icbper"] or "", "total": t["total"],
            "enviar_automaticamente_a_la_sunat": True, "enviar_automaticamente_al_cliente": doc["enviar_cliente"],
            "condiciones_de_pago": "CRÉDITO" if doc["forma_pago"] == "credito" else "CONTADO",
            "medio_de_pago": doc["medio_pago"][:100], "observaciones": doc["observaciones"][:250],
            "bienes_region_selva": doc["amazonia"], "servicios_region_selva": False,
            "items": [{
                "unidad_de_medida": l["unidad"], "codigo": l["codigo"][:30],
                "codigo_producto_sunat": l["codigo_sunat"], "descripcion": l["descripcion"][:250],
                "cantidad": l["cantidad"], "valor_unitario": l["valor_unitario"],
                "precio_unitario": l["precio_unitario"], "descuento": "", "subtotal": l["valor"],
                "tipo_de_igv": self.IGV[l["afectacion"]], "igv": l["igv"], "impuesto_bolsas": l["icbper"] or "",
                "total": l["total"], "anticipo_regularizacion": False} for l in doc["lineas"]],
        }
        if doc["cuotas"]:
            datos["venta_al_credito"] = [{"cuota": q["numero"], "fecha_de_pago": self._fecha(q["fecha"]),
                                          "importe": q["importe"]} for q in doc["cuotas"]]
        if doc.get("referencia"):
            r = doc["referencia"]
            datos.update({"documento_que_se_modifica_tipo": self.TIPO[r["tipo"]],
                          "documento_que_se_modifica_serie": r["serie"],
                          "documento_que_se_modifica_numero": r["numero"],
                          "tipo_de_nota_de_credito": int(r["motivo"]), "observaciones": r["descripcion"][:250]})
        return datos

    def _clave(self, doc, operacion):
        return {"operacion": operacion, "tipo_de_comprobante": self.TIPO[doc["tipo"]], "serie": doc["serie"],
                "numero": doc["numero"]}

    def _error(self, r):
        codigo = int(r.get("codigo") or 0)
        mensaje = str(r.get("errors") or "Error del proveedor")
        if codigo == 40:                           # error interno del proveedor: se reintenta
            raise ErrorConexion(mensaje)
        if codigo in self.CONFIGURACION:
            mensaje = f"Revisa la configuración del proveedor: {mensaje}"
        return Respuesta("error", f"P{codigo}" if codigo else "", mensaje, datos=r)

    def _interpretar(self, r):
        aceptada = bool(r.get("aceptada_por_sunat"))
        codigo = str(r.get("sunat_responsecode") or "").strip()
        nota = r.get("sunat_note") or ""
        mensaje = r.get("sunat_description") or nota or r.get("sunat_soap_error") or ""
        numero = int(codigo) if codigo.isdigit() else None
        if aceptada:
            estado = "observado" if (numero and numero >= 4000) or nota else "aceptado"
        elif numero is not None and 2000 <= numero < 4000:
            estado = "rechazado"
        else:
            estado = "enviado"
            mensaje = mensaje or "Registrado en el proveedor; esperando la respuesta de SUNAT"
        return Respuesta(estado, codigo, mensaje, hash=r.get("codigo_hash") or "",
                         qr=r.get("cadena_para_codigo_qr") or "", enlace=r.get("enlace") or "",
                         enlace_pdf=r.get("enlace_del_pdf") or "", enlace_xml=r.get("enlace_del_xml") or "",
                         enlace_cdr=r.get("enlace_del_cdr") or "", ticket=str(r.get("sunat_ticket_numero") or ""),
                         datos=r)

    def emitir(self, doc):
        r = self._post(self._json(doc))
        if r.get("errors"):
            if int(r.get("codigo") or 0) == 23:   # ya existe (una respuesta anterior se perdió): se consulta
                return self.consultar(doc)
            return self._error(r)
        return self._interpretar(r)

    def consultar(self, doc):
        r = self._post(self._clave(doc, "consultar_comprobante"))
        if r.get("errors"):
            if int(r.get("codigo") or 0) == 24:   # no existe: hay que emitirlo
                return Respuesta("pendiente", "P24", "El proveedor no tiene el comprobante: se volverá a enviar")
            return self._error(r)
        return self._interpretar(r)

    def anular(self, doc, motivo):
        datos = dict(self._clave(doc, "generar_anulacion"), motivo=(motivo or "Anulación")[:100], codigo_unico="")
        r = self._post(datos)
        return self._error(r) if r.get("errors") else self._interpretar(r)

    def consultar_baja(self, doc):
        r = self._post(self._clave(doc, "consultar_anulacion"))
        return self._error(r) if r.get("errors") else self._interpretar(r)

    def probar(self):
        r = self._post({"operacion": "consultar_comprobante", "tipo_de_comprobante": 2, "serie": "B999",
                        "numero": 99999999})
        codigo = int(r.get("codigo") or 0) if r.get("errors") else 0
        if codigo in self.CONFIGURACION or codigo == 20:
            raise ValueError(str(r.get("errors")))
        return "Conexión correcta: el proveedor reconoce la ruta y el token."


def crear_emisor(ajustes, abrir=None):
    proveedor = ajustes.get("sunat_proveedor") or "prueba"
    if proveedor == "prueba":
        return EmisorPrueba()
    if proveedor in ("nubefact", "nubefact_local"):
        ruta, token = str(ajustes.get("sunat_ruta") or ""), str(ajustes.get("sunat_token") or "")
        if not ruta.startswith(("http://", "https://")) or not token:
            raise ValueError("Falta la ruta o el token del proveedor (Ajustes › Facturación electrónica)")
        return EmisorNubefact(ruta, token, abrir)
    raise ValueError(f"Proveedor desconocido: {proveedor}")


def probar_conexion(ajustes, abrir=None):
    return crear_emisor(ajustes, abrir).probar()


# ── Envío ──

_en_curso = set()
_candado = threading.Lock()


def _tomar(cpe_id):
    with _candado:
        if cpe_id in _en_curso:
            return False
        _en_curso.add(cpe_id)
        return True


def _soltar(cpe_id):
    with _candado:
        _en_curso.discard(cpe_id)


def _espera(intentos):
    return timedelta(seconds=min(1800, 30 * 2 ** min(intentos, 6)))


def _registrar(db, fila, **cambios):
    cambios["actualizado"] = fh_texto(ahora())
    db._ejecutar(f"UPDATE cpe SET {', '.join(f'{k} = ?' for k in cambios)} WHERE id = ?",
                 [*cambios.values(), fila["id"]])


def _sin_conexion(db, fila, error):
    intentos = int(fila["intentos"] or 0) + 1
    proximo = ahora() + _espera(intentos)
    _registrar(db, fila, intentos=intentos, ultimo_intento=fh_texto(ahora()), proximo_intento=fh_texto(proximo),
               mensaje=f"{error}. Se reintentará a las {proximo:%H:%M}.")


def _aplicar(db, fila, r, proveedor):
    intentos = int(fila["intentos"] or 0) + 1
    cambios = {"estado": r.estado, "codigo": r.codigo, "mensaje": r.mensaje[:500], "intentos": intentos,
               "proveedor": proveedor, "ultimo_intento": fh_texto(ahora()), "proximo_intento": None}
    for clave in ("hash", "qr", "enlace", "enlace_pdf", "enlace_xml", "enlace_cdr"):
        if getattr(r, clave):
            cambios[clave] = getattr(r, clave)
    if r.estado == "enviado":                     # se vuelve a consultar más tarde
        cambios["proximo_intento"] = fh_texto(ahora() + _espera(max(0, intentos - 2)))
    if r.datos:
        cambios["respuesta"] = json.dumps({k: v for k, v in r.datos.items() if k not in CAMPOS_PESADOS},
                                          ensure_ascii=False, default=str)[:8000]
    _registrar(db, fila, **cambios)


def enviar(db, cpe_id, ajustes=None, emisor=None):
    """Envía (o consulta, si ya se envió) un comprobante. Devuelve la fila actualizada."""
    ajustes = ajustes or db.ajustes()
    fila = obtener(db, cpe_id)
    if fila is None or fila["estado"] not in ("pendiente", "error", "enviado") or not _tomar(cpe_id):
        return fila
    try:
        if fila["tipo"] == "nota_credito" and fila["estado"] != "enviado":
            referencia = de_venta(db, fila["venta_id"])
            if referencia and referencia["estado"] in ("pendiente", "enviado"):
                return fila                       # espera a que SUNAT tenga el comprobante que modifica
            if referencia and referencia["estado"] in ("error", "rechazado"):
                _registrar(db, fila, estado="error", mensaje="El comprobante que modifica no fue aceptado por SUNAT")
                return obtener(db, cpe_id)
        try:
            emisor = emisor or crear_emisor(ajustes)
        except ValueError as e:
            _registrar(db, fila, estado="error", mensaje=str(e))
            return obtener(db, cpe_id)
        doc = documento(db, fila, ajustes)
        try:
            r = emisor.consultar(doc) if fila["estado"] == "enviado" else emisor.emitir(doc)
            if r.estado == "pendiente":           # el proveedor no lo tenía: se emite ahora
                r = emisor.emitir(doc)
        except ErrorConexion as e:
            _sin_conexion(db, fila, e)
            return obtener(db, cpe_id)
        _aplicar(db, fila, r, emisor.nombre)
        return obtener(db, cpe_id)
    finally:
        _soltar(cpe_id)


def _procesar_baja(db, fila, ajustes, emisor):
    if not _tomar(fila["id"]):
        return
    try:
        doc = documento(db, fila, ajustes)
        try:
            if fila["baja_estado"] == "pendiente":
                r = emisor.anular(doc, fila["baja_motivo"])
            else:
                r = emisor.consultar_baja(doc)
        except ErrorConexion as e:
            _sin_conexion(db, fila, e)
            return
        if r.estado in ("aceptado", "observado"):
            _registrar(db, fila, baja_estado="aceptada", estado="anulado", mensaje=r.mensaje or "Baja aceptada",
                       baja_ticket=r.ticket or fila["baja_ticket"] or "")
        elif r.estado in ("rechazado", "error"):
            _registrar(db, fila, baja_estado="rechazada", mensaje=f"Baja no aceptada: {r.mensaje}")
        else:
            _registrar(db, fila, baja_estado="enviada", baja_ticket=r.ticket or fila["baja_ticket"] or "",
                       mensaje=r.mensaje or "Baja enviada; esperando a SUNAT",
                       proximo_intento=fh_texto(ahora() + timedelta(minutes=2)))
    finally:
        _soltar(fila["id"])


def procesar(db, ajustes=None, emisor=None, limite=25):
    """Una vuelta de la cola: envía lo pendiente, consulta lo que espera a SUNAT y comunica las bajas."""
    ajustes = ajustes or db.ajustes()
    if not activo(ajustes):
        return contar(db)
    try:
        emisor = emisor or crear_emisor(ajustes)
    except ValueError:
        return contar(db)
    momento = fh_texto(ahora())
    cola = db._consultar("SELECT id FROM cpe WHERE estado IN ('pendiente', 'enviado') AND (proximo_intento IS NULL "
                         "OR proximo_intento <= ?) ORDER BY tipo = 'nota_credito', id LIMIT ?", (momento, limite))
    for f in cola:
        enviar(db, f["id"], ajustes, emisor)
    bajas = db._consultar("SELECT * FROM cpe WHERE baja_estado IN ('pendiente', 'enviada') AND estado IN "
                          "('enviado', 'aceptado', 'observado') AND (proximo_intento IS NULL OR proximo_intento <= ?) "
                          "ORDER BY id LIMIT ?", (momento, limite))
    for f in bajas:
        _procesar_baja(db, f, ajustes, emisor)
    return contar(db)


def reintentar(db, cpe_id):
    """Vuelve a poner en cola un comprobante con error (tras corregir los datos o la configuración)."""
    fila = obtener(db, cpe_id)
    if fila and fila["estado"] == "error":
        _registrar(db, fila, estado="pendiente", proximo_intento=None, mensaje="En cola para reintentar")
    return obtener(db, cpe_id)


def reintentar_todos(db):
    db._ejecutar("UPDATE cpe SET estado = 'pendiente', proximo_intento = NULL WHERE estado = 'error'")
    db._ejecutar("UPDATE cpe SET proximo_intento = NULL WHERE estado IN ('pendiente', 'enviado')")


# ── Anular: nota de crédito, baja o comprobante nuevo ──

def _venta_para_revertir(db, venta_id):
    from . import ventas
    venta = ventas.obtener(db, venta_id)
    if not venta:
        raise ValueError("La venta no existe")
    if venta["estado"] == "anulada":
        raise ValueError("La venta ya está anulada")
    fila = de_venta(db, venta_id)
    if not fila:
        raise ValueError("La venta no tiene comprobante electrónico")
    if fila["estado"] in ("rechazado", "error"):
        raise ValueError("SUNAT no tiene este comprobante como válido: anula la venta normalmente")
    return venta, fila


def emitir_nota_credito(db, venta_id, motivo, descripcion, usuario, caja_actual=None, ajustes=None):
    """Nota de crédito por el total de la venta (anulación o devolución total): devuelve el stock y queda en cola.
    Devuelve el id de la nota."""
    from . import ventas
    ajustes = ajustes or db.ajustes()
    if motivo not in config.MOTIVOS_NOTA_CREDITO:
        raise ValueError("Elige el motivo de la nota de crédito")
    if len((descripcion or "").strip()) < 5:
        raise ValueError("Describe el motivo (al menos 5 caracteres)")
    venta, _fila = _venta_para_revertir(db, venta_id)
    tipo_nc = "nc_factura" if venta["tipo"] == "factura" else "nc_boleta"
    serie = validar_serie(ajustes.get(f"serie_{tipo_nc}") or ("FC01" if tipo_nc == "nc_factura" else "BC01"), tipo_nc)
    momento = fh_texto(ahora())
    with db.transaccion() as con:
        ultimo = con.execute("SELECT ultimo FROM correlativos WHERE serie = ?", (serie,)).fetchone()
        maximo = con.execute("SELECT COALESCE(MAX(numero), 0) FROM notas_credito WHERE serie = ?",
                             (serie,)).fetchone()[0]
        numero = max(ultimo[0] if ultimo else 0, maximo) + 1
        con.execute("INSERT INTO correlativos (serie, ultimo) VALUES (?, ?) ON CONFLICT (serie) DO UPDATE SET "
                    "ultimo = excluded.ultimo", (serie, numero))
        nota_id = con.execute("INSERT INTO notas_credito (venta_id, serie, numero, fecha, motivo, descripcion, total, "
                              "usuario) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                              (venta_id, serie, numero, momento, motivo, descripcion.strip(), venta["total"],
                               usuario)).lastrowid
        encolar(con, "nota", nota_id, "nota_credito", serie, numero, momento)
        documento_nc = documento_venta(serie, numero)
        ventas.anular_en(con, venta, usuario, f"Nota de crédito {documento_nc}: {descripcion.strip()}", caja_actual)
    return nota_id


def comunicar_baja(db, venta_id, motivo, usuario, caja_actual=None):
    """Da de baja ante SUNAT un comprobante que no llegó al cliente (hasta 7 días) y anula la venta."""
    from . import ventas
    if len((motivo or "").strip()) < 5:
        raise ValueError("Escribe el motivo de la baja (al menos 5 caracteres)")
    venta, fila = _venta_para_revertir(db, venta_id)
    if not baja_posible(fila):
        raise ValueError(f"Ya pasaron más de {DIAS_BAJA} días desde la emisión: usa una nota de crédito")
    with db.transaccion() as con:
        con.execute("UPDATE cpe SET baja_estado = 'pendiente', baja_motivo = ?, baja_fecha = ?, proximo_intento = "
                    "NULL WHERE id = ?", (motivo.strip(), fh_texto(ahora()), fila["id"]))
        ventas.anular_en(con, venta, usuario, f"Comunicación de baja: {motivo.strip()}", caja_actual)
    return fila["id"]


def reemitir(db, venta_id):
    """SUNAT rechazó el comprobante: su número queda usado. La venta recibe el siguiente número de la serie y vuelve
    a la cola (antes se corrigen los datos que causaron el rechazo, p. ej. el RUC del cliente)."""
    from . import ventas
    fila = de_venta(db, venta_id)
    if not fila or fila["estado"] != "rechazado":
        raise ValueError("Solo se reemite un comprobante rechazado por SUNAT")
    venta = ventas.obtener(db, venta_id)
    if venta["estado"] == "anulada":
        raise ValueError("La venta está anulada")
    historial = json.loads(fila["historial"] or "[]")
    historial.append({"documento": fila["documento"], "codigo": fila["codigo"], "mensaje": fila["mensaje"],
                      "fecha": fh_texto(ahora())})
    with db.transaccion() as con:
        numero = ventas._siguiente_numero(con, venta["serie"])
        nuevo = documento_venta(venta["serie"], numero)
        con.execute("UPDATE ventas SET numero = ? WHERE id = ?", (numero, venta_id))
        con.execute("UPDATE movimientos SET documento = ? WHERE origen = 'venta' AND origen_id = ?", (nuevo, venta_id))
        con.execute("UPDATE cpe SET numero = ?, fecha = ?, estado = 'pendiente', intentos = 0, codigo = '', "
                    "mensaje = 'Reemitido con nuevo número', hash = '', qr = '', enlace = '', enlace_pdf = '', "
                    "enlace_xml = '', enlace_cdr = '', proximo_intento = NULL, historial = ? WHERE id = ?",
                    (numero, fh_texto(ahora()), json.dumps(historial, ensure_ascii=False), fila["id"]))
    return nuevo


# ── Impresión ──

def datos_impresion(db, fila, ajustes):
    """Lo que la representación impresa agrega a un comprobante electrónico (lo usa documentos.py)."""
    if not fila:
        return None
    doc = documento(db, fila, ajustes)
    leyendas = [LEYENDA_AMAZONIA] if doc["amazonia"] else []
    informado = fila["estado"] in INFORMADOS or fila["estado"] == "anulado"
    return {
        "titulo": TIPOS[fila["tipo"]][1], "documento": fila["documento"], "estado": fila["estado"],
        "informado": informado, "qr": fila["qr"] or (cadena_qr(doc, fila["hash"]) if fila["hash"] else ""),
        "hash": fila["hash"], "enlace": fila["enlace"], "totales": doc["totales"], "leyendas": leyendas,
        "forma_pago": "Crédito" if doc["forma_pago"] == "credito" else "Contado", "cuotas": doc["cuotas"],
        "referencia": doc.get("referencia"), "prueba": fila["proveedor"] == "prueba"
        or (ajustes.get("sunat_proveedor") == "prueba" and not fila["proveedor"]),
        "motivo": config.MOTIVOS_NOTA_CREDITO.get((doc.get("referencia") or {}).get("motivo"), ""),
    }
