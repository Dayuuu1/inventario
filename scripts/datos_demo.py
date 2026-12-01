"""Crea una carpeta de datos de demostración: una ferretería con productos, proveedores, clientes, compras,
cinco semanas de ventas, cajas cerradas y una caja abierta hoy.

    .venv\\Scripts\\python.exe scripts\\datos_demo.py C:\\temp\\demo [rubro]
    $env:INVENTAPRO_DATOS = "C:\\temp\\demo"; .venv\\Scripts\\flet.exe run src\\main.py
    # usuarios: admin / Demo2026 (administrador) · caja / Demo2026 (cajero) · almacen / Demo2026 (almacenero)
"""

import os
import random
import shutil
import sys
from datetime import datetime, timedelta

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "src"))

EXTRA = {
    "ferreteria": [
        ("Desarmador plano 1/4\"", "Herramientas manuales", "UND", 5.5, 9.0, 25, "Stanley"),
        ("Alicate universal 8\"", "Herramientas manuales", "UND", 14.0, 24.0, 12, "Truper"),
        ("Wincha 5 m", "Herramientas manuales", "UND", 9.0, 16.0, 18, "Stanley"),
        ("Foco LED 9 W", "Electricidad", "UND", 3.2, 6.5, 60, "Philips"),
        ("Interruptor simple", "Electricidad", "UND", 3.5, 7.0, 30, "Bticino"),
        ("Tomacorriente doble", "Electricidad", "UND", 4.0, 8.0, 30, "Bticino"),
        ("Cinta aislante 20 m", "Electricidad", "UND", 2.0, 4.0, 40, "3M"),
        ("Codo PVC 1/2\"", "Gasfitería", "UND", 0.6, 1.5, 100, "Pavco"),
        ("Llave de paso 1/2\"", "Gasfitería", "UND", 9.0, 16.0, 15, "Vainsa"),
        ("Pegamento PVC 1/32 gal", "Gasfitería", "UND", 6.0, 11.0, 20, "Oatey"),
        ("Thinner acrílico 1 L", "Pinturas", "LT", 8.0, 13.0, 25, "Vencedor"),
        ("Brocha 3\"", "Pinturas", "UND", 4.5, 8.5, 30, "Tumi"),
        ("Rodillo 9\"", "Pinturas", "UND", 9.0, 15.0, 12, "Tumi"),
        ("Fierro corrugado 1/2\" x 9 m", "Construcción", "UND", 32.0, 39.0, 80, "Aceros Arequipa"),
        ("Arena gruesa (bolsa)", "Construcción", "BLS", 3.0, 5.0, 60, ""),
        ("Tornillo autorroscante 1\" (ciento)", "Tornillería y fijación", "PAQ", 4.0, 7.5, 25, ""),
        ("Tarugo 1/4\" (ciento)", "Tornillería y fijación", "PAQ", 3.0, 6.0, 25, ""),
        ("Manguera de jardín 15 m", "Jardinería", "UND", 25.0, 42.0, 6, "Pavco"),
        ("Disco de corte 4 1/2\"", "Herramientas eléctricas", "UND", 3.0, 6.0, 4, "Bosch"),
        ("Esmeril angular 4 1/2\"", "Herramientas eléctricas", "UND", 140.0, 219.0, 3, "Bosch"),
    ],
}
CLIENTES = [("DNI", "45781236", "María Quispe Huamán", 300), ("DNI", "70125489", "Jorge Mamani Condori", 0),
            ("RUC", "20601234567", "Constructora Amazónica S.A.C.", 3000), ("DNI", "41236587", "Luis Rojas Paredes", 500),
            ("RUC", "10457812364", "Pedro Ccahuana Flores", 1000), ("DNI", "47896512", "Rosa Vargas Tito", 0)]
PROVEEDORES = [("20100070970", "Distribuidora Ferretera Andina S.A.C.", "Carlos Ruiz", "984 123 456"),
               ("20512345678", "Aceros y Cementos del Sur E.I.R.L.", "Ana Torres", "956 789 012"),
               ("20498765432", "Importaciones Eléctricas Perú S.A.", "Miguel Soto", "912 345 678")]


def main():
    carpeta = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(RAIZ, "demo"))
    rubro = sys.argv[2] if len(sys.argv) > 2 else "ferreteria"
    if os.path.exists(carpeta):
        shutil.rmtree(carpeta)
    os.environ["INVENTAPRO_DATOS"] = carpeta
    from nucleo import compras, inventario, negocio, ventas
    from nucleo.basedatos import BaseDatos
    from nucleo.utils import fh_texto

    random.seed(7)
    db = BaseDatos()
    db.guardar_ajustes(empresa_nombre="Ferretería El Constructor", empresa_ruc="20601234567",
                       empresa_direccion="Av. Dos de Mayo 845, Puerto Maldonado", empresa_telefono="982 456 123",
                       empresa_lema="Todo para tu obra", color_primario="#C2410C", configurado=True, ticket_abrir=False)
    db.crear_usuario("admin", "Rosa Mamani", "admin", "Demo2026")
    db.crear_usuario("caja", "Kevin Huanca", "cajero", "Demo2026")
    db.crear_usuario("almacen", "Diego Quispe", "almacen", "Demo2026")
    negocio.preparar(db, rubro, ejemplos=True, usuario="admin")
    tienda = db.guardar_almacen("Tienda Tambopata", "Jr. Loreto 410")
    for n, (nombre, categoria, unidad, costo, precio, stock, marca) in enumerate(EXTRA.get(rubro, []), 100):
        inventario.crear_producto(db, {"codigo": f"P{n:04d}", "nombre": nombre, "categoria_id": db.categoria_id(categoria),
                                       "marca_id": db.marca_id(marca), "unidad": unidad, "precio": precio,
                                       "stock_min": max(2, round(stock * 0.25)), "stock_max": stock * 2,
                                       "ubicacion": f"{random.choice('ABCD')}-{random.randint(1, 12):02d}"},
                                  costo=costo, usuario="admin", stock_inicial=[{"almacen_id": 1, "cantidad": stock}])
    productos = db.productos()
    # Códigos de barras, precio por mayor y una presentación
    from nucleo import codigos
    for p in productos:
        db.actualizar_producto(p["id"], {"barras": codigos.interno(p["id"])})
    cemento = next((p for p in productos if "Cemento" in p["nombre"]), None)
    if cemento:
        db.actualizar_producto(cemento["id"], {"precio_mayor": 30.5, "cantidad_mayor": 20})
    cable = next((p for p in productos if "Cable" in p["nombre"]), None)
    if cable:
        db.guardar_presentaciones(cable["id"], [{"nombre": "Rollo x 100 m", "factor": 100, "precio": 190,
                                                 "barras": codigos.interno(9000 + cable["id"])}])
    clientes = [db.guardar_cliente({"tipo_doc": t, "num_doc": d, "nombre": n, "limite_credito": l,
                                    "telefono": f"9{random.randint(10000000, 99999999)}"}) for t, d, n, l in CLIENTES]
    proveedores = [db.guardar_proveedor({"ruc": r, "nombre": n, "contacto": c, "telefono": t})
                   for r, n, c, t in PROVEEDORES]
    hoy = datetime.now().replace(second=0, microsecond=0)
    inicio = hoy - timedelta(days=35)
    # Compras de reposición
    for semana in range(5):
        elegidos = random.sample([p for p in db.productos() if p["tipo"] == "producto"], 6)
        items = [{"producto_id": p["id"], "cantidad": random.randint(10, 40),
                  "costo": round(p["costo"] * random.uniform(0.97, 1.08), 2)} for p in elegidos]
        pagos = [] if semana == 4 else [{"metodo": "transferencia", "monto": compras.calcular(items)["total"]}]
        compras.registrar_compra(db, random.choice(proveedores), items, num_doc=f"F00{semana + 1}-{4520 + semana * 37}",
                                 fecha=(inicio + timedelta(days=semana * 7 + 1)).date(), pagos=pagos, usuario="admin")
    inventario.trasladar(db, 1, tienda, [(productos[0]["id"], 5), (productos[1]["id"], 30)], "admin", "Reposición")
    # Cinco semanas de ventas con su caja diaria
    for d in range(36):
        dia = inicio + timedelta(days=d)
        if dia.weekday() == 6 and d < 35:
            continue
        apertura = dia.replace(hour=8, minute=random.randint(0, 20))
        caja_id = db._ejecutar("INSERT INTO cajas (usuario, abierta, monto_inicial) VALUES (?, ?, ?)",
                               ("caja", fh_texto(apertura), 100)).lastrowid
        ventas_dia = random.randint(6, 16) if d < 35 else 7
        for v in range(ventas_dia):
            momento = apertura + timedelta(minutes=30 + v * random.randint(20, 45))
            if momento > datetime.now():
                momento = datetime.now() - timedelta(minutes=ventas_dia - v)
            disponibles = [p for p in db.productos(activos=True, almacen_id=1) if p["stock"] > 3 or
                           p["tipo"] == "servicio"]
            items = []
            for p in random.sample(disponibles, min(len(disponibles), random.randint(1, 4))):
                cantidad = random.choice([1, 1, 1, 2, 3]) if p["unidad"] not in ("M", "KG") else random.choice([2, 5, 10])
                cantidad = min(cantidad, max(1, int(p["stock"] - 1)))
                items.append({"producto_id": p["id"], "descripcion": p["nombre"], "unidad": p["unidad"], "factor": 1,
                              "cantidad": cantidad, "precio": p["precio"], "descuento": 0, "impuesto": p["impuesto"]})
            total = ventas.calcular(items)["total"]
            credito = random.random() < 0.08
            cliente = random.choice(clientes) if credito or random.random() < 0.25 else 1
            metodo = random.choice(["efectivo"] * 6 + ["yape"] * 3 + ["tarjeta"])
            pagos = [] if credito else [{"metodo": metodo, "monto": total if metodo != "efectivo" else
                                         max(total, round(total + random.choice([0, 0, 2, 5, 10]), 0)),
                                         "recibido": 0}]
            for p in pagos:
                if p["metodo"] == "efectivo":
                    p["recibido"] = p["monto"]
            tipo = "factura" if cliente == clientes[2] else "boleta" if random.random() < 0.15 else "nota"
            datos = dict(usuario=random.choice(["caja", "caja", "admin"]), caja_id=caja_id, fecha=fh_texto(momento),
                         ajustes={**db.ajustes(), "exigir_caja_abierta": False})
            try:
                ventas.registrar_venta(db, items, pagos, cliente_id=cliente, tipo=tipo, **datos)
            except ValueError:   # superaba el límite de crédito: paga en efectivo
                ventas.registrar_venta(db, items, [{"metodo": "efectivo", "monto": total, "recibido": total}], **datos)
        if d < 35:
            esperado = ventas.resumen_caja(db, caja_id)["esperado"]
            diferencia = random.choice([0, 0, 0, 0, -0.5, 1, -2])
            db._ejecutar("UPDATE cajas SET estado = 'cerrada', cerrada = ?, cerrada_por = 'caja', esperado = ?, "
                         "contado = ?, diferencia = ? WHERE id = ?",
                         (fh_texto(dia.replace(hour=20, minute=5)), esperado, esperado + diferencia, diferencia,
                          caja_id))
    # Un lote por vencer y una venta anulada
    lotes = [p for p in db.productos() if p["lotes"]]
    if lotes:
        inventario.ajustar(db, lotes[0]["id"], 1, 6, "Bonificación del proveedor", "admin", lote="L-PRONTO",
                           vence=(hoy + timedelta(days=12)).date())
    ultima = ventas.listar(db, limite=3)[-1]
    ventas.anular_venta(db, ultima["id"], "admin", "Cliente devolvió el producto", ventas.caja_abierta(db))
    db.evento("admin", "demo.creada", f"Rubro {rubro}")
    resumen = db.resumen()
    db.cerrar()
    print(f"Demo creada en {carpeta}: {resumen['filas']}")
    print("Usuarios: admin / Demo2026 · caja / Demo2026 · almacen / Demo2026")


if __name__ == "__main__":
    main()
