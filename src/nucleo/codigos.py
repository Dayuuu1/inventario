"""Códigos de barras: EAN-13 (validar, generar códigos internos y obtener sus barras) y Code 39."""

import re

_L = ["0001101", "0011001", "0010011", "0111101", "0100011", "0110001", "0101111", "0111011", "0110111", "0001011"]
_G = ["0100111", "0110011", "0011011", "0100001", "0011101", "0111001", "0000101", "0010001", "0001001", "0010111"]
_R = ["1110010", "1100110", "1101100", "1000010", "1011100", "1001110", "1010000", "1000100", "1001000", "1110100"]
_PARIDAD = ["LLLLLL", "LLGLGG", "LLGGLG", "LLGGGL", "LGLLGG", "LGGLLG", "LGGGLL", "LGLGLG", "LGLGGL", "LGGLGL"]
CODE39 = set("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ-. $/+%")


def digito_ean(doce: str) -> int:
    suma = sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(doce))
    return (10 - suma % 10) % 10


def es_ean13(codigo: str) -> bool:
    return bool(re.fullmatch(r"\d{13}", codigo or "")) and digito_ean(codigo[:12]) == int(codigo[12])


def interno(numero: int) -> str:
    """EAN-13 de uso interno (prefijo 20, reservado para códigos de la propia tienda)."""
    doce = f"20{int(numero) % 10 ** 10:010d}"
    return doce + str(digito_ean(doce))


def barras_ean13(codigo: str) -> str:
    """Los 95 módulos (1 = barra) del EAN-13."""
    if not es_ean13(codigo):
        raise ValueError("No es un EAN-13 válido")
    paridad = _PARIDAD[int(codigo[0])]
    izquierda = "".join((_L if p == "L" else _G)[int(d)] for p, d in zip(paridad, codigo[1:7]))
    derecha = "".join(_R[int(d)] for d in codigo[7:])
    return "101" + izquierda + "01010" + derecha + "101"


def apto_code39(texto: str) -> bool:
    return bool(texto) and all(c in CODE39 for c in texto.upper())
