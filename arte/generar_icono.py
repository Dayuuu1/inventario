"""Dibuja el ícono de InventaPro (cajas apiladas con una etiqueta de código de barras sobre un cuadrado
redondeado verde azulado) en src/assets.

    .venv\\Scripts\\python.exe arte\\generar_icono.py
"""

import os

from PIL import Image, ImageDraw

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(RAIZ, "src", "assets")
ESCALA = 4  # se dibuja grande y se reduce: bordes suaves


def degradado(tam, arriba, abajo):
    base = Image.new("RGB", (tam, tam), arriba)
    pintor = ImageDraw.Draw(base)
    for y in range(tam):
        t = y / (tam - 1)
        pintor.line([(0, y), (tam, y)], fill=tuple(round(a + (b - a) * t) for a, b in zip(arriba, abajo)))
    return base


def icono(tam=1024):
    g = tam * ESCALA
    fondo = degradado(g, (20, 184, 166), (15, 94, 89))
    mascara = Image.new("L", (g, g), 0)
    ImageDraw.Draw(mascara).rounded_rectangle([0, 0, g - 1, g - 1], radius=int(g * 0.23), fill=255)
    lienzo = Image.new("RGBA", (g, g), (0, 0, 0, 0))
    lienzo.paste(fondo, (0, 0), mascara)
    p = ImageDraw.Draw(lienzo)
    blanco = (255, 255, 255, 255)
    crema = (236, 253, 245, 255)
    sombra = (11, 70, 66, 90)
    radio = int(g * 0.025)

    def caja(x0, y0, x1, y1, color):
        p.rounded_rectangle([x0 + g * 0.012, y0 + g * 0.018, x1 + g * 0.012, y1 + g * 0.018], radius=radio, fill=sombra)
        p.rounded_rectangle([x0, y0, x1, y1], radius=radio, fill=color)
        # cinta de la caja
        cx = (x0 + x1) / 2
        p.rectangle([cx - g * 0.03, y0, cx + g * 0.03, y0 + (y1 - y0) * 0.32], fill=(204, 251, 241, 255))

    # Dos cajas abajo y una arriba
    caja(g * 0.17, g * 0.50, g * 0.49, g * 0.80, blanco)
    caja(g * 0.51, g * 0.50, g * 0.83, g * 0.80, crema)
    caja(g * 0.34, g * 0.22, g * 0.66, g * 0.49, blanco)
    # Etiqueta con código de barras en la caja de arriba
    x0, y0, x1, y1 = g * 0.39, g * 0.35, g * 0.61, g * 0.45
    p.rounded_rectangle([x0, y0, x1, y1], radius=int(g * 0.01), fill=(15, 118, 110, 255))
    anchos = [2, 1, 1, 3, 1, 2, 1, 1, 2, 3, 1, 1, 2, 1, 3, 1, 2, 1]
    unidad = (x1 - x0 - g * 0.03) / (sum(anchos) + len(anchos) * 0.9)
    x = x0 + g * 0.015
    for i, a in enumerate(anchos):
        if i % 2 == 0:
            p.rectangle([x, y0 + g * 0.015, x + a * unidad, y1 - g * 0.015], fill=blanco)
        x += (a + 0.9) * unidad
    return lienzo.resize((tam, tam), Image.LANCZOS)


def main():
    os.makedirs(ASSETS, exist_ok=True)
    imagen = icono(1024)
    imagen.save(os.path.join(ASSETS, "icon.png"))
    imagen.resize((256, 256), Image.LANCZOS).save(os.path.join(ASSETS, "icono-256.png"))
    imagen.save(os.path.join(ASSETS, "icon.ico"), sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64),
                                                         (128, 128), (256, 256)])
    print("Ícono generado en", ASSETS)


if __name__ == "__main__":
    main()
