"""Seguridad: contraseñas (scrypt), política mínima y la clave de los respaldos cifrados."""

import base64
import hashlib
import hmac
import re
import secrets

_SCRYPT = {"n": 2 ** 14, "r": 8, "p": 1}
LONGITUD_MINIMA = 8


def hash_contrasena(contrasena: str) -> str:
    sal = secrets.token_bytes(16)
    clave = hashlib.scrypt(contrasena.encode("utf-8"), salt=sal, dklen=32, **_SCRYPT)
    return "scrypt${n}${r}${p}${sal}${clave}".format(
        **_SCRYPT, sal=base64.b64encode(sal).decode(), clave=base64.b64encode(clave).decode())


def verificar_contrasena(contrasena: str, guardado: str) -> bool:
    try:
        esquema, n, r, p, sal, clave = (guardado or "").split("$")
        if esquema != "scrypt":
            return False
        calculada = hashlib.scrypt(contrasena.encode("utf-8"), salt=base64.b64decode(sal), dklen=32,
                                   n=int(n), r=int(r), p=int(p))
        return hmac.compare_digest(calculada, base64.b64decode(clave))
    except (ValueError, TypeError):
        return False


def problema_contrasena(contrasena: str, usuario: str = "") -> str | None:
    """None si la contraseña sirve, o el motivo si no."""
    if len(contrasena) < LONGITUD_MINIMA:
        return f"Debe tener al menos {LONGITUD_MINIMA} caracteres"
    if not re.search(r"[A-Za-zÁÉÍÓÚÑáéíóúñ]", contrasena) or not re.search(r"\d", contrasena):
        return "Debe combinar letras y números"
    if usuario and usuario.lower() in contrasena.lower():
        return "No debe contener el nombre de usuario"
    if contrasena.lower() in {"12345678", "password1", "contraseña1", "admin123", "qwerty123", "abc12345"}:
        return "Es demasiado común"
    return None


# ── Respaldos cifrados con contraseña ──

_SCRYPT_RESPALDO = {"n": 2 ** 15, "r": 8, "p": 1}


def clave_de_contrasena(contrasena: str, sal: bytes, parametros=None) -> bytes:
    p = parametros or _SCRYPT_RESPALDO
    return hashlib.scrypt(contrasena.encode("utf-8"), salt=sal, dklen=32, n=p["n"], r=p["r"], p=p["p"],
                          maxmem=128 * 1024 * 1024)


def parametros_respaldo():
    return dict(_SCRYPT_RESPALDO)
