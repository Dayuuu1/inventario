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
    modulos = config.MODULOS_POR_RUBRO.get(rubro, [])
    db.guardar_ajustes(rubro=rubro, usar_lotes=bool(datos["lotes"]), modulos=modulos)
    if "restaurante" in modulos:
        from . import restaurante
        restaurante.preparar(db)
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
                "lotes": 1 if lotes else 0, "area": _area(categoria, tipo) if "restaurante" in modulos else "",
            }, costo=costo, usuario=usuario, stock_inicial=[
                {"almacen_id": 1, "cantidad": stock, "lote": "L-INICIAL" if lotes else None,
                 "vence": vence if lotes else None}] if stock else None)
            creados += 1
        if "restaurante" in modulos:
            _receta_de_ejemplo(db)
        _ejemplos_de_modulos(db, modulos, usuario)
    return creados


EJEMPLOS_FARMACIA = {
    "Paracetamol 500 mg (tableta)": {"principio_activo": "Paracetamol", "concentracion": "500 mg",
                                     "forma": "Tableta", "laboratorio": "Genfar"},
    "Ibuprofeno 400 mg (tableta)": {"principio_activo": "Ibuprofeno", "concentracion": "400 mg", "forma": "Tableta",
                                    "laboratorio": "Portugal"},
    "Amoxicilina 500 mg (cápsula)": {"principio_activo": "Amoxicilina", "concentracion": "500 mg",
                                     "forma": "Cápsula", "laboratorio": "AC Farma", "receta": True},
}
EJEMPLOS_GARANTIA = {"Cargador USB-C 20 W": 6, "Audífonos inalámbricos": 12, "Memoria USB 64 GB": 12,
                     "Mouse inalámbrico": 6}


def _ejemplos_de_modulos(db, modulos, usuario=None):
    """Los ejemplos aprovechan los módulos del rubro: modelos con tallas, principios activos, garantías."""
    import json

    from . import rubros
    productos = {p["nombre"]: p for p in db.productos()}

    def fijar(nombre, datos):
        if nombre in productos:
            db.actualizar_producto(productos[nombre]["id"], {"atributos": json.dumps(datos, ensure_ascii=False)})

    if "farmacia" in modulos:
        for nombre, datos in EJEMPLOS_FARMACIA.items():
            fijar(nombre, datos)
    if "series" in modulos:
        for nombre, meses in EJEMPLOS_GARANTIA.items():
            fijar(nombre, {"garantia_meses": meses, "series": nombre != "Mouse inalámbrico"})
    if "variantes" in modulos:
        modelos = [("POLO-BAS", "Polo básico de algodón", "Caballeros", 12.0, 29.9, "S M L XL", "Negro Blanco Azul"),
                   ("ZAP-URB", "Zapatillas urbanas", "Calzado", 70.0, 139.0, "38 39 40 41 42", "Negro Blanco")]
        for codigo, nombre, categoria, costo, precio, tallas, colores in modelos:
            if db._valor("SELECT 1 FROM productos WHERE codigo = ?", (codigo,)):
                continue
            modelo = inventario.crear_producto(db, {"codigo": codigo, "nombre": nombre, "tipo": "modelo",
                                                    "categoria_id": db.categoria_id(categoria), "precio": precio,
                                                    "stock_min": 1}, costo=costo, usuario=usuario)
            stock = {(t, c): 3 for t in tallas.split() for c in colores.split()}
            rubros.crear_variantes(db, modelo, tallas, colores, stock, usuario)


def _area(categoria, tipo):
    """Dónde se prepara cada ejemplo: platos y postres en cocina, bebidas preparadas en el bar."""
    if categoria in ("Platos", "Postres"):
        return "cocina"
    return "bar" if categoria == "Bebidas" and tipo == "servicio" else ""


def _receta_de_ejemplo(db):
    from . import restaurante
    productos = {p["nombre"]: p["id"] for p in db.productos()}
    plato = productos.get("Lomo saltado")
    insumos = [("Carne de res (lomo)", 0.18), ("Arroz extra", 0.15), ("Papa amarilla", 0.20)]
    if plato and all(nombre in productos for nombre, _ in insumos):
        restaurante.guardar_receta(db, plato, [{"insumo_id": productos[n], "cantidad": c} for n, c in insumos])
