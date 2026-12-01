"""Respaldos y migración entre equipos.

Archivo .ipbak: «IPBAK» + 0x01 | largo de la cabecera (4 bytes) | cabecera JSON | contenido
- Contenido: un ZIP con la copia consistente de la base (API de respaldo de SQLite) y un manifiesto (resumen y
  SHA-256). Con contraseña, el ZIP va cifrado con AES-256-GCM (clave por scrypt) y la cabecera como dato asociado:
  si se cambia un solo byte, el archivo no abre.
- Las copias automáticas (una por día, dentro del equipo y opcionalmente en otra unidad) usan el mismo formato sin
  contraseña.

Restaurar reemplaza los datos del equipo (antes guarda una copia de los que había).
"""

import base64
import glob
import hashlib
import io
import json
import os
import secrets
import shutil
import sqlite3
import tempfile
import zipfile
from datetime import datetime

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from . import config
from .basedatos import VERSION_ESQUEMA
from .seguridad import clave_de_contrasena, parametros_respaldo
from .utils import ahora, escribir_atomico, fh_texto, nombre_archivo

MAGIA = b"IPBAK\x01"
LOCALES_A_GUARDAR = 14
EXTERNOS_A_GUARDAR = 30


class RespaldoNoValido(Exception):
    pass


class ContrasenaIncorrecta(Exception):
    pass


def exportar(db, destino, contrasena=None, usuario=""):
    """Crea el respaldo en `destino` (cifrado si hay contraseña). Devuelve el manifiesto."""
    if contrasena is not None and len(contrasena) < 6:
        raise ValueError("La contraseña del respaldo debe tener al menos 6 caracteres")
    with tempfile.TemporaryDirectory(prefix="ip-") as temporal:
        copia = os.path.join(temporal, "inventario.db")
        db.copiar_a(copia)
        with open(copia, "rb") as f:
            datos_db = f.read()
    resumen = db.resumen()
    manifiesto = {
        "app": config.APP_NOMBRE, "version": config.APP_VERSION, "esquema": VERSION_ESQUEMA,
        "creado": fh_texto(ahora()), "terminal": config.TERMINAL, "usuario": usuario,
        "empresa": db.ajuste("empresa_nombre"), "filas": resumen["filas"],
        "sha256_db": hashlib.sha256(datos_db).hexdigest(),
    }
    paquete = io.BytesIO()
    with zipfile.ZipFile(paquete, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("inventario.db", datos_db)
        z.writestr("manifiesto.json", json.dumps(manifiesto, ensure_ascii=False, indent=2))
    contenido = paquete.getvalue()
    cabecera = {"formato": 1, "creado": manifiesto["creado"], "cifrado": bool(contrasena)}
    if contrasena:
        sal, nonce = secrets.token_bytes(16), secrets.token_bytes(12)
        parametros = parametros_respaldo()
        cabecera.update(kdf="scrypt", parametros=parametros, sal=base64.b64encode(sal).decode(),
                        nonce=base64.b64encode(nonce).decode())
        cabecera_bytes = json.dumps(cabecera, separators=(",", ":")).encode()
        contenido = AESGCM(clave_de_contrasena(contrasena, sal, parametros)).encrypt(nonce, contenido,
                                                                                     MAGIA + cabecera_bytes)
    else:
        cabecera_bytes = json.dumps(cabecera, separators=(",", ":")).encode()
    escribir_atomico(destino, MAGIA + len(cabecera_bytes).to_bytes(4, "big") + cabecera_bytes + contenido)
    return manifiesto


def leer_cabecera(ruta):
    with open(ruta, "rb") as f:
        contenido = f.read()
    if not contenido.startswith(MAGIA) or len(contenido) < len(MAGIA) + 4:
        raise RespaldoNoValido(f"El archivo no es un respaldo de {config.APP_NOMBRE}")
    largo = int.from_bytes(contenido[len(MAGIA):len(MAGIA) + 4], "big")
    inicio = len(MAGIA) + 4
    try:
        cabecera = json.loads(contenido[inicio:inicio + largo])
    except ValueError as e:
        raise RespaldoNoValido("La cabecera del respaldo está dañada") from e
    return cabecera, contenido[inicio:inicio + largo], contenido[inicio + largo:]


def necesita_contrasena(ruta):
    return bool(leer_cabecera(ruta)[0].get("cifrado"))


def abrir(ruta, contrasena=None):
    """Descifra (si hace falta) y valida el respaldo. Devuelve {"manifiesto", "db": bytes}."""
    cabecera, cabecera_bytes, contenido = leer_cabecera(ruta)
    if cabecera.get("cifrado"):
        try:
            sal, nonce = base64.b64decode(cabecera["sal"]), base64.b64decode(cabecera["nonce"])
            clave = clave_de_contrasena(contrasena or "", sal, cabecera["parametros"])
        except (KeyError, ValueError, TypeError) as e:
            raise RespaldoNoValido("La cabecera del respaldo está incompleta") from e
        try:
            contenido = AESGCM(clave).decrypt(nonce, contenido, MAGIA + cabecera_bytes)
        except InvalidTag as e:
            raise ContrasenaIncorrecta("Contraseña incorrecta o archivo modificado") from e
    try:
        with zipfile.ZipFile(io.BytesIO(contenido)) as z:
            manifiesto = json.loads(z.read("manifiesto.json"))
            datos_db = z.read("inventario.db")
    except (KeyError, zipfile.BadZipFile, ValueError) as e:
        raise RespaldoNoValido("El contenido del respaldo está incompleto") from e
    if hashlib.sha256(datos_db).hexdigest() != manifiesto.get("sha256_db"):
        raise RespaldoNoValido("La base de datos del respaldo no coincide con su huella SHA-256")
    if int(manifiesto.get("esquema", 0)) > VERSION_ESQUEMA:
        raise RespaldoNoValido(f"El respaldo es de una versión más nueva de {config.APP_NOMBRE}: actualiza el programa")
    _validar_base(datos_db)
    return {"manifiesto": manifiesto, "db": datos_db}


def _validar_base(datos_db):
    with tempfile.TemporaryDirectory(prefix="ip-") as temporal:
        ruta = os.path.join(temporal, "prueba.db")
        with open(ruta, "wb") as f:
            f.write(datos_db)
        try:
            con = sqlite3.connect(ruta)
            try:
                if con.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    raise RespaldoNoValido("La base de datos del respaldo está dañada")
                tablas = {f[0] for f in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
            finally:
                con.close()
        except sqlite3.DatabaseError as e:
            raise RespaldoNoValido("El respaldo no contiene una base de datos válida") from e
    if not {"productos", "ventas", "usuarios", "movimientos"} <= tablas:
        raise RespaldoNoValido(f"El respaldo no contiene las tablas de {config.APP_NOMBRE}")


def copia_de_seguridad_previa(ruta_db=None):
    """Guarda los datos actuales antes de reemplazarlos (la base ya debe estar cerrada)."""
    ruta_db = ruta_db or config.BASE_DATOS
    carpeta = os.path.join(config.RESPALDOS_DIR, f"antes-de-restaurar-{datetime.now():%Y%m%d-%H%M%S}")
    os.makedirs(carpeta, exist_ok=True)
    for ruta in (ruta_db, ruta_db + "-wal"):
        if os.path.exists(ruta):
            shutil.copy2(ruta, carpeta)
    return carpeta


def restaurar(paquete, ruta_db=None):
    """Reemplaza la base por la del respaldo. La base debe estar cerrada."""
    ruta_db = ruta_db or config.BASE_DATOS
    copia_de_seguridad_previa(ruta_db)
    for sufijo in ("-wal", "-shm"):
        if os.path.exists(ruta_db + sufijo):
            os.remove(ruta_db + sufijo)
    escribir_atomico(ruta_db, paquete["db"])


def copia_local(db, forzar=False):
    """Una copia por día dentro del equipo. Devuelve la ruta creada o None si ya había una hoy."""
    carpeta = os.path.join(config.RESPALDOS_DIR, "diarios")
    destino = os.path.join(carpeta, f"inventario-{datetime.now():%Y%m%d}.db")
    if os.path.exists(destino) and not forzar:
        return None
    db.copiar_a(destino)
    _limpiar(os.path.join(carpeta, "inventario-*.db"), LOCALES_A_GUARDAR)
    return destino


def nombre_respaldo(empresa):
    return (f"{config.APP_NOMBRE}-{nombre_archivo(empresa, 'negocio')}-{datetime.now():%Y%m%d-%H%M}"
            f"{config.EXTENSION_RESPALDO}")


def copia_externa(db, carpeta, empresa):
    if not os.path.isdir(carpeta):
        raise FileNotFoundError(f"La carpeta de respaldo no está disponible: {carpeta}")
    destino = os.path.join(carpeta, nombre_respaldo(empresa))
    exportar(db, destino, None, usuario="automático")
    _limpiar(os.path.join(carpeta, f"{config.APP_NOMBRE}-*{config.EXTENSION_RESPALDO}"), EXTERNOS_A_GUARDAR)
    return destino


def _limpiar(patron, conservar):
    for viejo in sorted(glob.glob(patron))[:-conservar]:
        try:
            os.remove(viejo)
        except OSError:
            pass
