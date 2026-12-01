"""Imágenes: logo del negocio y fotos de los productos."""

import io
import os

from PIL import Image, ImageOps

MAX_ARCHIVO = 15 * 1024 * 1024


def _abrir(ruta):
    if os.path.getsize(ruta) > MAX_ARCHIVO:
        raise ValueError("La imagen pesa más de 15 MB")
    imagen = Image.open(ruta)
    imagen.load()
    return ImageOps.exif_transpose(imagen)


def preparar_logo(ruta) -> bytes:
    """PNG de hasta 512 px con transparencia, sin metadatos."""
    imagen = _abrir(ruta).convert("RGBA")
    caja = imagen.getbbox()  # recorta los bordes transparentes
    if caja:
        imagen = imagen.crop(caja)
    imagen.thumbnail((512, 512), Image.LANCZOS)
    salida = io.BytesIO()
    imagen.save(salida, "PNG", optimize=True)
    return salida.getvalue()


def preparar_imagen(ruta) -> bytes:
    """Foto del producto: JPEG cuadrado de 320 px (fondo blanco si tenía transparencia), sin metadatos."""
    imagen = _abrir(ruta)
    if imagen.mode in ("RGBA", "LA", "P"):
        imagen = imagen.convert("RGBA")
        fondo = Image.new("RGB", imagen.size, (255, 255, 255))
        fondo.paste(imagen, mask=imagen.split()[-1])
        imagen = fondo
    imagen = ImageOps.pad(imagen.convert("RGB"), (320, 320), Image.LANCZOS, color=(255, 255, 255))
    salida = io.BytesIO()
    imagen.save(salida, "JPEG", quality=86, optimize=True)
    return salida.getvalue()


def preparar_fondo(ruta) -> bytes:
    """Fondo de la pantalla de inicio de sesión: JPEG de hasta 1920 × 1200, sin metadatos."""
    imagen = _abrir(ruta)
    if imagen.mode in ("RGBA", "LA", "P"):
        imagen = imagen.convert("RGBA")
        fondo = Image.new("RGB", imagen.size, (15, 23, 42))
        fondo.paste(imagen, mask=imagen.split()[-1])
        imagen = fondo
    imagen = imagen.convert("RGB")
    imagen.thumbnail((1920, 1200), Image.LANCZOS)
    salida = io.BytesIO()
    imagen.save(salida, "JPEG", quality=84, optimize=True, progressive=True)
    return salida.getvalue()
