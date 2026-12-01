"""Prepara el negocio según su rubro: unidades, categorías, funciones y (opcional) productos de ejemplo."""

from datetime import timedelta

from . import config, inventario
from .utils import hoy


def preparar(db, rubro, ejemplos=False, usuario=None):
    datos = config.RUBROS.get(rubro) or config.RUBROS["otro"]
    for codigo, nombre, decimales in config.UNIDADES:
        if not db.unidad(codigo):
            db.guardar_unidad(codigo, nombre, decimales)
    for categoria in datos["categorias"]:
        db.categoria_id(categoria)
    db.guardar_ajustes(rubro=rubro, usar_lotes=bool(datos["lotes"]))
    creados = 0
    if ejemplos and not db.productos():
        vence = hoy() + timedelta(days=240)
        for n, ejemplo in enumerate(datos["ejemplos"], 1):
            nombre, categoria, unidad, costo, precio, stock = ejemplo[:6]
            tipo = ejemplo[6] if len(ejemplo) > 6 else "producto"
            lotes = bool(datos["lotes"]) and tipo == "producto"
            inventario.crear_producto(db, {
                "codigo": f"P{n:04d}", "nombre": nombre, "categoria_id": db.categoria_id(categoria), "unidad": unidad,
                "tipo": tipo, "precio": precio, "stock_min": max(2, round(stock * 0.2)) if stock else 0,
                "lotes": 1 if lotes else 0,
            }, costo=costo, usuario=usuario, stock_inicial=[
                {"almacen_id": 1, "cantidad": stock, "lote": "L-INICIAL" if lotes else None,
                 "vence": vence if lotes else None}] if stock else None)
            creados += 1
    return creados
