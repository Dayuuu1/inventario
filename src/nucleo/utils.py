"""Funciones auxiliares: fechas en español, dinero y cantidades, texto y archivos."""

import os
import re
import unicodedata
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
DIAS_CORTOS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
         "noviembre", "diciembre"]
MESES_CORTOS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
FORMATO_FH = "%Y-%m-%d %H:%M:%S"


# ── Fechas y horas ──

def ahora():
    """Fecha y hora local sin microsegundos."""
    return datetime.now().replace(microsecond=0)


def hoy():
    return date.today()


def fh_texto(valor: datetime) -> str:
    return valor.strftime(FORMATO_FH)


def fh_desde(texto):
    if not texto:
        return None
    if isinstance(texto, datetime):
        return texto
    texto = str(texto)
    if len(texto) == 10:
        return datetime.fromisoformat(texto)
    return datetime.strptime(texto[:19], FORMATO_FH)


def fecha_desde(texto):
    if not texto:
        return None
    if isinstance(texto, datetime):
        return texto.date()
    if isinstance(texto, date):
        return texto
    return date.fromisoformat(str(texto)[:10])


def fecha_larga(dia: date) -> str:
    return f"{DIAS[dia.weekday()]}, {dia.day} de {MESES[dia.month - 1]} de {dia.year}"


def fecha_corta(dia) -> str:
    dia = fecha_desde(dia)
    return dia.strftime("%d/%m/%Y") if dia else ""


def fh_corta(valor) -> str:
    """«2026-11-30 14:05:10» → «30/11/2026 14:05»."""
    valor = fh_desde(valor)
    return valor.strftime("%d/%m/%Y %H:%M") if valor else ""


def fecha_de_texto_usuario(texto):
    """«30/11/2026», «30-11-2026» o «2026-11-30» → date (ValueError si no es válida)."""
    texto = (texto or "").strip()
    m = re.fullmatch(r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})", texto)
    if m:
        return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    return date.fromisoformat(texto)


def inicio_semana(dia: date) -> date:
    return dia - timedelta(days=dia.weekday())


def inicio_mes(dia: date) -> date:
    return dia.replace(day=1)


def fin_mes(dia: date) -> date:
    siguiente = (dia.replace(day=28) + timedelta(days=4)).replace(day=1)
    return siguiente - timedelta(days=1)


def rango_fechas(desde: date, hasta: date):
    dia = desde
    while dia <= hasta:
        yield dia
        dia += timedelta(days=1)


def saludo(momento: datetime = None) -> str:
    h = (momento or datetime.now()).hour
    return "Buenos días" if h < 12 else "Buenas tardes" if h < 19 else "Buenas noches"


# ── Dinero y cantidades ──

def redondear(valor, decimales=2) -> float:
    """Redondeo comercial (0.125 → 0.13), sin los errores de coma flotante de round()."""
    try:
        cuanto = Decimal(1).scaleb(-decimales)
        return float(Decimal(str(valor or 0)).quantize(cuanto, rounding=ROUND_HALF_UP))
    except (InvalidOperation, ValueError):
        return 0.0


def numero(texto, defecto=None):
    """Convierte lo que escribe el usuario («1,5», «2.50», « 3 ») en float. `defecto` si está vacío o no vale."""
    if isinstance(texto, (int, float)):
        return float(texto)
    texto = (texto or "").strip().replace(" ", "")
    if not texto:
        return defecto
    if "," in texto and "." in texto:          # 1,234.50
        texto = texto.replace(",", "")
    else:                                      # 1,5
        texto = texto.replace(",", ".")
    try:
        return float(texto)
    except ValueError:
        return defecto


def dinero(valor, moneda="S/", signo=True) -> str:
    """1234.5 → «S/ 1,234.50»."""
    valor = redondear(valor)
    texto = f"{abs(valor):,.2f}"
    menos = "-" if valor < 0 else ""
    return f"{menos}{moneda} {texto}" if signo and moneda else f"{menos}{texto}"


def cantidad(valor, decimales=3) -> str:
    """3.0 → «3»; 2.5 → «2.5»; 0.125 → «0.125»."""
    valor = redondear(valor, decimales)
    if valor == int(valor):
        return f"{int(valor):,}"
    return f"{valor:,.{decimales}f}".rstrip("0").rstrip(".")


def porcentaje(valor, decimales=1) -> str:
    return f"{redondear(valor, decimales):.{decimales}f} %"


def margen(precio, costo):
    """Margen sobre el precio de venta (%). None si no hay precio."""
    if not precio:
        return None
    return (precio - (costo or 0)) / precio * 100


def documento_venta(serie, numero_) -> str:
    return f"{serie}-{int(numero_):06d}"


# ── Texto ──

def sin_tildes(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto or "") if unicodedata.category(c) != "Mn")


def para_buscar(texto: str) -> str:
    return sin_tildes(texto).lower().strip()


def coincide(busqueda: str, *textos) -> bool:
    """Todas las palabras de la búsqueda aparecen en alguno de los textos (sin tildes ni mayúsculas)."""
    palabras = para_buscar(busqueda).split()
    if not palabras:
        return True
    reunido = para_buscar(" ".join(str(t or "") for t in textos))
    return all(p in reunido for p in palabras)


def iniciales(nombre: str, apellido: str = "") -> str:
    partes = [p for p in f"{nombre or ''} {apellido or ''}".split() if p and p[0].isalnum()]
    return "".join(p[0] for p in partes[:2]).upper() or "?"


def nombre_archivo(texto: str, defecto="reporte") -> str:
    texto = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', " ", sin_tildes(texto or "")).strip(" .")
    return re.sub(r"\s+", "_", texto)[:80] or defecto


def plural(n, singular, plural_=None):
    return f"{cantidad(n)} {singular if n == 1 else plural_ or singular + 's'}"


def formatear_bytes(n):
    n = float(n or 0)
    for unidad in ("B", "KB", "MB", "GB"):
        if n < 1024 or unidad == "GB":
            return f"{n:.0f} {unidad}" if unidad == "B" else f"{n:.1f} {unidad}"
        n /= 1024
    return f"{n:.1f} GB"


def ruc_valido(ruc: str) -> bool:
    """RUC peruano: 11 dígitos, prefijo 10/15/17/20 y dígito verificador (módulo 11)."""
    if not re.fullmatch(r"(10|15|17|20)\d{9}", ruc or ""):
        return False
    pesos = [5, 4, 3, 2, 7, 6, 5, 4, 3, 2]
    resto = 11 - sum(int(d) * p for d, p in zip(ruc[:10], pesos)) % 11
    return int(ruc[10]) == (0 if resto == 10 else 1 if resto == 11 else resto)


# ── Archivos ──

def escribir_atomico(ruta, datos: bytes):
    """Escribe en un temporal y lo reemplaza de una vez: nunca queda un archivo a medias."""
    os.makedirs(os.path.dirname(ruta) or ".", exist_ok=True)
    temporal = ruta + ".tmp"
    with open(temporal, "wb") as f:
        f.write(datos)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temporal, ruta)


def abrir_con_sistema(ruta):
    """Abre un archivo o carpeta con el programa predeterminado de Windows."""
    try:
        if os.name == "nt":
            os.startfile(ruta)  # noqa: S606 - ruta creada o elegida por la propia app
        else:
            import subprocess
            subprocess.Popen(["xdg-open", ruta])
        return True
    except OSError:
        return False
