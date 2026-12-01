"""Recorre la app en modo web con Edge (Playwright) y guarda capturas: para revisar el diseño.

    $env:INVENTAPRO_DATOS = "C:\\ruta\\demo"; $env:INVENTAPRO_WEB = "8560"
    .venv\\Scripts\\python.exe src\\main.py                       # en otra terminal
    .venv\\Scripts\\python.exe scripts\\capturas.py salida type:admin key:Tab \\
        type:Demo2026 key:Enter wait:3 shot:panel

Acciones: shot:<nombre> · click:x,y · wait:<s> · type:<texto> · key:<tecla> · scroll:x,y,dy
La primera vez de cada usuario aparece la guía de uso encima de todo: key:Escape la cierra.
"""

import os
import sys

from playwright.sync_api import sync_playwright

URL = os.environ.get("INVENTAPRO_URL", "http://127.0.0.1:8560/")


def main():
    salida, acciones = sys.argv[1], sys.argv[2:]
    os.makedirs(salida, exist_ok=True)
    with sync_playwright() as p:
        navegador = p.chromium.launch(channel="msedge", headless=True)
        pagina = navegador.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        errores = []
        pagina.on("console", lambda m: errores.append(m.text) if m.type == "error" else None)
        pagina.goto(URL)
        pagina.wait_for_timeout(9000)
        for accion in acciones:
            tipo, _, valor = accion.partition(":")
            if tipo == "shot":
                ruta = os.path.join(salida, f"{valor}.png")
                pagina.screenshot(path=ruta)
                print("captura", ruta)
            elif tipo == "click":
                x, y = (float(v) for v in valor.split(","))
                pagina.mouse.click(x, y)
                pagina.wait_for_timeout(700)
            elif tipo == "wait":
                pagina.wait_for_timeout(float(valor) * 1000)
            elif tipo == "type":
                pagina.keyboard.type(valor, delay=30)
            elif tipo == "key":
                pagina.keyboard.press(valor)
                pagina.wait_for_timeout(300)
            elif tipo == "scroll":
                x, y, dy = (float(v) for v in valor.split(","))
                pagina.mouse.move(x, y)
                pagina.mouse.wheel(0, dy)
                pagina.wait_for_timeout(600)
        for e in errores[:10]:
            print("consola:", e)
        navegador.close()


if __name__ == "__main__":
    main()
