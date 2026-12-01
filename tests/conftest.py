import os
import sys
import tempfile

# Los datos de las pruebas nunca tocan la carpeta real del programa.
os.environ["INVENTAPRO_DATOS"] = tempfile.mkdtemp(prefix="ip-pruebas-")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

import pytest  # noqa: E402

from nucleo import inventario, negocio  # noqa: E402
from nucleo.basedatos import BaseDatos  # noqa: E402


@pytest.fixture
def db(tmp_path):
    base = BaseDatos(str(tmp_path / "inventario.db"))
    negocio.preparar(base, "ferreteria")
    base.guardar_ajustes(exigir_caja_abierta=False)
    yield base
    base.cerrar()


@pytest.fixture
def martillo(db):
    """Producto con 10 unidades a S/ 18.00 de costo y S/ 28.00 de precio."""
    return inventario.crear_producto(db, {"codigo": "M001", "barras": "7750000000017", "nombre": "Martillo 16 oz",
                                          "categoria_id": db.categoria_id("Herramientas manuales"), "precio": 28.0,
                                          "stock_min": 3}, costo=18.0,
                                     stock_inicial=[{"almacen_id": 1, "cantidad": 10}], usuario="admin")


@pytest.fixture
def jarabe(db):
    """Producto con lotes: L1 vence antes que L2."""
    pid = inventario.crear_producto(db, {"codigo": "J001", "nombre": "Jarabe 120 ml", "precio": 15.0, "lotes": 1},
                                    costo=8.0, stock_inicial=[
                                        {"almacen_id": 1, "cantidad": 5, "lote": "L2", "vence": "2027-06-30"},
                                        {"almacen_id": 1, "cantidad": 3, "lote": "L1", "vence": "2027-01-31"}])
    return pid


@pytest.fixture
def cliente(db):
    return db.guardar_cliente({"tipo_doc": "DNI", "num_doc": "45678912", "nombre": "Ana Quispe",
                               "limite_credito": 500})


@pytest.fixture
def proveedor(db):
    return db.guardar_proveedor({"ruc": "20131312955", "nombre": "Distribuidora Andina S.A.C."})


def item(db, producto_id, cantidad, precio=None, descuento=0.0):
    p = db.producto(producto_id)
    return {"producto_id": p["id"], "descripcion": p["nombre"], "unidad": p["unidad"], "factor": 1,
            "cantidad": cantidad, "precio": p["precio"] if precio is None else precio, "descuento": descuento,
            "impuesto": p["impuesto"]}
