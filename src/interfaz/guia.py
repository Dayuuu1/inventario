"""Guías de uso: un recorrido por el programa y una guía para cada vista.

Cada paso oscurece la pantalla y deja a la vista solo el componente que explica, con una tarjeta que dice para qué
sirve («Anterior / Siguiente», ← → y Esc). Se muestran solas la primera vez que cada usuario entra (primero el
recorrido general y luego la guía de cada vista al abrirla) y se repiten desde «Ayuda», en la barra de estado.

Cómo se resalta sin conocer coordenadas: Flet no informa dónde quedó dibujado un control, así que en lugar de
recortar un agujero en una capa oscura se atenúa todo lo demás. Se busca el camino desde la raíz hasta el componente
y se baja la opacidad de los hermanos de cada eslabón; los fondos de los ancestros se vuelven transparentes y el fondo
de la página se oscurece. El componente conserva un fondo propio y recibe un anillo de color: queda iluminado
exactamente donde está, con cualquier tamaño de ventana. Al terminar se restaura cada propiedad tocada.

Las vistas anotan sus componentes con `estilo.zona(self.zonas, clave, control)`; aquí solo se escriben los textos.
Un paso cuya zona no existe o no se ve (permisos del rol, opciones apagadas) se omite.
"""

import asyncio
from dataclasses import dataclass

import flet as ft

from . import estilo
from .estilo import Marca, accion, boton, secundario

ATENUADO = 0.10                       # opacidad de lo que no se está explicando
FONDO = {False: "#0B1220", True: "#000000"}   # fondo de la página durante la guía (tema claro / oscuro)
ANCHO_TARJETA = 384
ALTO_TARJETA = 270                    # aproximado, para no salirse de la ventana al ubicarla junto al menú


@dataclass(frozen=True)
class Paso:
    titulo: str
    texto: str
    zona: str | None = None           # clave en las zonas de la vista; None = tarjeta centrada, todo atenuado
    lado: str = "abajo-der"           # dónde va la tarjeta (ver Guia._ubicacion)
    atajo: str = ""                   # teclas, separadas por espacios: «F9 F12»
    icono: str | None = None


# ── Textos ──
# {nombre} se reemplaza por el primer nombre del usuario.

GENERAL = [
    Paso("¡Hola, {nombre}! Bienvenido a InventaPro",
         "Te mostramos en un minuto para qué sirve cada parte del programa. Avanza con «Siguiente» o con las flechas "
         "del teclado; Esc cierra la guía. Puedes volver a verla cuando quieras desde «Ayuda».",
         lado="pantalla", icono=ft.Icons.WAVING_HAND_OUTLINED),
    Paso("Panel", "La portada del negocio: cuánto vendiste hoy, el ticket promedio, la utilidad, un gráfico de los "
         "últimos 14 días, lo más vendido y las alertas que requieren tu atención.", "menu:panel", "menu"),
    Paso("Mesas", "El salón del restaurante: cada mesa con su estado (libre, ocupada, pidió la cuenta), el tiempo y "
         "lo consumido. Desde aquí se toman los pedidos, se envían a cocina y se cobra.", "menu:mesas", "menu"),
    Paso("Cocina", "La pantalla de cocina y bar: las comandas en orden de llegada, con el tiempo de espera. Se marca "
         "cada plato como en preparación y listo para que el mozo lo sirva.", "menu:cocina", "menu"),
    Paso("Vender", "El punto de venta. Busca los productos o pásalos por la lectora de códigos de barras, arma la "
         "venta y cobra en efectivo, tarjeta, Yape/Plin, transferencia o al crédito.", "menu:vender", "menu",
         atajo="F1"),
    Paso("Ventas", "El historial de comprobantes: búscalos por número o cliente, reimprímelos en ticket o A4, "
         "cobra los saldos pendientes o anula una venta con su motivo (el stock vuelve solo).", "menu:ventas", "menu"),
    Paso("Comprobantes SUNAT", "Las boletas y facturas electrónicas con su estado ante SUNAT: aceptadas, por "
         "enviar o con problemas, y el plazo para enviarlas. Se envían solas; aquí ves que todo esté al día.",
         "menu:electronicos", "menu"),
    Paso("Garantías", "Busca cualquier equipo vendido por su serie o IMEI para ver su comprobante y si sigue en "
         "garantía.", "menu:garantias", "menu"),
    Paso("Caja", "Abre la caja al empezar el turno con el efectivo inicial, registra ingresos y egresos, y al final "
         "ciérrala contando billetes y monedas: el sistema te dice si sobra o falta.", "menu:caja", "menu"),
    Paso("Clientes", "Tus clientes con su DNI o RUC, su límite de crédito y su estado de cuenta. Desde aquí cobras lo "
         "que te deben por las ventas al crédito.", "menu:clientes", "menu"),
    Paso("Productos", "El catálogo: precios, costos, códigos de barras, presentaciones (caja, docena…), precio por "
         "mayor, stock mínimo e imagen. Importa desde Excel e imprime etiquetas.", "menu:productos", "menu"),
    Paso("Inventario", "Lo que hay en cada almacén y cuánto vale, el kardex de cada entrada y salida, los lotes por "
         "vencer, las tomas de inventario físico, los ajustes por merma y los traslados.", "menu:inventario", "menu"),
    Paso("Compras", "Registra las facturas de tus proveedores: el stock sube y el costo promedio se recalcula solo. "
         "Lo que quede sin pagar pasa a tus cuentas por pagar.", "menu:compras", "menu"),
    Paso("Proveedores", "Quienes te venden la mercadería, con sus compras, lo que les debes y los pagos que les "
         "hiciste.", "menu:proveedores", "menu"),
    Paso("Reportes", "14 reportes listos para imprimir o enviar en Excel, PDF o CSV: ventas, utilidad, inventario "
         "valorizado, kardex, compras, cuentas por cobrar y por pagar, cierres de caja y más.", "menu:reportes",
         "menu"),
    Paso("Ajustes", "Datos y logo del negocio, colores y fondo del inicio de sesión, impuestos, comprobantes y "
         "series, facturación electrónica (SUNAT), almacenes, usuarios y permisos, y las copias de respaldo.",
         "menu:ajustes", "menu"),
    Paso("Nueva venta", "El atajo más usado: te lleva directo al punto de venta desde cualquier vista.",
         "nueva_venta", "menu-abajo", atajo="F1", icono=ft.Icons.ADD_SHOPPING_CART),
    Paso("Tu cuenta", "El usuario con el que trabajas y su rol. En el botón de los tres puntos cambias tu contraseña, bloqueas la pantalla "
         "cuando te alejas de la caja o cierras la sesión.", "usuario", "menu-abajo", atajo="Ctrl+L",
         icono=ft.Icons.ACCOUNT_CIRCLE_OUTLINED),
    Paso("Barra de estado", "Te dice siempre si la caja está abierta y quién la abrió, desde qué almacén se vende y "
         "el nombre de este equipo.", "estado", "abajo-izq", icono=ft.Icons.INFO_OUTLINE),
    Paso("Ayuda", "Aquí vuelves a ver este recorrido, la guía de la vista en la que estás o los atajos de teclado. "
         "La primera vez que entres a cada vista te mostraremos qué hace cada parte.", "ayuda", "abajo-izq",
         icono=ft.Icons.HELP_OUTLINE),
]

GUIAS = {
    "general": ("Recorrido por InventaPro", ft.Icons.EXPLORE_OUTLINED, GENERAL),
    "panel": ("Panel", ft.Icons.DASHBOARD_OUTLINED, [
        Paso("¿Para qué sirve el panel?", "Es la portada del negocio: de un vistazo sabes cómo va el día, qué se "
             "vende más y qué necesita tu atención. Se actualiza cada vez que entras.", lado="centro"),
        Paso("Indicadores del día", "Las cifras clave de hoy: ventas, ticket promedio (lo que gasta en promedio cada "
             "cliente), la utilidad o lo pendiente de cobro, y cuántos productos están bajo el mínimo o agotados.",
             "kpis", "abajo-der"),
        Paso("Ventas de los últimos 14 días", "Cada barra es un día. Compara semanas y detecta los días flojos; si "
             "puedes ver costos, también aparece la utilidad.", "grafico", "abajo-der"),
        Paso("Formas de pago de hoy", "Cuánto entró hoy en efectivo, tarjeta, Yape/Plin, transferencia o al "
             "crédito.", "metodos", "abajo-izq"),
        Paso("Más vendidos", "Los productos que más salieron en los últimos 30 días: cuida que nunca te falten.",
             "top", "arriba-der"),
        Paso("Requiere atención", "Avisos para resolver: productos agotados o bajo el mínimo, lotes por vencer, "
             "cobros y pagos pendientes, una caja abierta de otro día o un respaldo pendiente. Toca un aviso para ir "
             "directo a resolverlo.", "alertas", "arriba-izq"),
        Paso("Últimas ventas", "Los comprobantes más recientes. Tócalos para ver su detalle o usa «Ver todas» para "
             "ir al historial.", "ultimas", "arriba-der"),
        Paso("Accesos rápidos", "Crea un producto o empieza una venta sin pasar por el menú.", "acciones",
             "abajo-der"),
    ]),
    "vender": ("Punto de venta", ft.Icons.POINT_OF_SALE_OUTLINED, [
        Paso("¿Para qué sirve el punto de venta?", "Aquí atiendes a tus clientes: a la izquierda eliges los "
             "productos y a la derecha se arma la venta que vas a cobrar. Está pensado para trabajar rápido con el "
             "teclado y la lectora de códigos de barras.", lado="centro"),
        Paso("Buscar o escanear", "Escribe el nombre o el código, o pasa el producto por la lectora: al leer el "
             "código se agrega solo. Escribe 3*código para agregar 3 unidades de una vez.", "buscar", "der",
             atajo="F2 Esc"),
        Paso("Categorías", "Filtra la grilla por categoría para encontrar rápido lo que buscas.", "categorias",
             "der"),
        Paso("Productos", "Toca una tarjeta para agregarla a la venta. Cada una muestra el precio y el stock "
             "disponible en este almacén.", "grilla", "der"),
        Paso("Tipo de comprobante", "Nota de venta, boleta o factura. La serie y el número se asignan solos al "
             "cobrar.", "tipo", "izq"),
        Paso("Cliente", "Por defecto se vende a «Clientes varios». Elige un cliente para emitirle factura con sus "
             "datos, venderle al crédito o llevar su historial; con + registras uno nuevo.", "cliente", "izq",
             atajo="F4"),
        Paso("Venta actual", "Los productos que vas a cobrar. Usa los botones de menos y más para la cantidad, o toca la línea para "
             "cambiar la presentación (caja, docena…), el precio o aplicar un descuento.", "lista", "izq"),
        Paso("Total", "El subtotal, el impuesto y los descuentos se calculan solos según tus ajustes.", "total",
             "izq"),
        Paso("Cobrar", "Abre el cobro: efectivo con cálculo del vuelto, tarjeta, Yape/Plin, transferencia, crédito o "
             "varios a la vez. Al confirmar se descuenta el stock y se imprime el comprobante.", "cobrar", "izq",
             atajo="F9"),
        Paso("Más opciones", "Descuento a toda la venta, poner la venta en espera para atender a otro cliente, o "
             "vaciarla para empezar de nuevo.", "opciones", "izq", atajo="F6 F8"),
        Paso("Ventas en espera y cotizaciones", "Recupera las ventas que dejaste en espera o genera una cotización en "
             "PDF con los productos de la venta actual.", "acciones", "der"),
    ]),
    "ventas": ("Ventas", ft.Icons.RECEIPT_LONG_OUTLINED, [
        Paso("¿Para qué sirve esta vista?", "Es el historial de todo lo que vendiste. Desde aquí consultas, "
             "reimprimes o anulas comprobantes y ves lo que te deben.", lado="centro"),
        Paso("Resumen del período", "Total vendido, número de comprobantes, ticket promedio y la utilidad (o lo "
             "vendido al crédito) del período que elijas.", "kpis", "abajo-der"),
        Paso("Período", "Hoy, ayer, esta semana, el mes o un rango de fechas: todo lo de esta vista se recalcula.",
             "periodo", "abajo-der"),
        Paso("Buscar y filtrar", "Busca por número de comprobante, cliente o vendedor, y muestra solo las emitidas, "
             "las que tienen saldo pendiente o las anuladas.", "filtros", "abajo-der"),
        Paso("Comprobantes", "Toca una venta para ver su detalle, reimprimirla en ticket o en A4, cobrar su saldo o "
             "anularla indicando el motivo.", "tabla", "arriba-der"),
    ]),
    "mesas": ("Mesas", ft.Icons.TABLE_RESTAURANT_OUTLINED, [
        Paso("¿Cómo se trabaja con las mesas?", "Toca una mesa libre para abrirla (personas y mozo). Dentro, toca los "
             "platos de la carta, agrega notas (sin cebolla, término medio) y pulsa «Enviar a cocina»: sale la comanda. "
             "Al final imprime la pre-cuenta y cobra todo o por platos.", lado="centro"),
        Paso("El día de un vistazo", "Mesas libres y ocupadas, platos listos esperando al mozo y lo que suman las "
             "mesas abiertas.", "kpis", "abajo-der"),
        Paso("Ambientes y estados", "Filtra por ambiente (salón, terraza…). El color dice el estado: verde libre, "
             "ámbar ocupada, azul pidió la cuenta; la campana avisa que hay platos listos.", "ambientes", "abajo-der"),
        Paso("El plano", "Cada mesa muestra el consumo, el tiempo que lleva ocupada (se pone rojo si se demora), las "
             "personas y el mozo. Tócala para ver o tomar su pedido.", "plano", "arriba-der"),
        Paso("Para llevar y delivery", "Pedidos sin mesa: con el nombre, el teléfono y, en el delivery, la dirección. "
             "Pasan por la cocina igual que los de mesa.", "acciones", "abajo-der"),
    ]),
    "garantias": ("Garantías", ft.Icons.VERIFIED_USER_OUTLINED, [
        Paso("¿Para qué sirve esta vista?", "Cuando un cliente vuelve con un equipo, búscalo aquí por su serie o IMEI "
             "(puedes escanearla), su nombre o el comprobante: verás cuándo lo compró y si sigue en garantía.",
             lado="centro"),
        Paso("Buscar", "Escribe o escanea la serie; también sirve el nombre del cliente o el número de la boleta.",
             "buscar", "abajo-der"),
        Paso("Equipos vendidos", "Cada equipo con su comprobante y la fecha hasta la que tiene garantía. Tócalo para "
             "ver la venta completa.", "tabla", "abajo-der"),
    ]),
    "cocina": ("Cocina", ft.Icons.SOUP_KITCHEN_OUTLINED, [
        Paso("¿Para qué sirve la pantalla de cocina?", "Aquí llegan los pedidos que envían los mozos, el más antiguo "
             "primero. Cocina y bar marcan lo que preparan y avisan cuando está listo; la mesa lo ve al instante.",
             lado="centro"),
        Paso("Cocina o bar", "Muestra solo lo de cocina, solo lo del bar o todo junto.", "filtro", "abajo-der"),
        Paso("Comandas", "Cada tarjeta es una comanda: mesa, mozo y minutos de espera (verde, ámbar y rojo). Toca un "
             "plato para pasarlo a «preparando» y luego a «listo»; «Despachar» la quita cuando sale.", "tablero",
             "abajo-der"),
    ]),
    "electronicos": ("Comprobantes SUNAT", ft.Icons.CLOUD_SYNC_OUTLINED, [
        Paso("¿Para qué sirve esta vista?", "Aquí controlas tus comprobantes electrónicos. Cada boleta o factura se "
             "envía sola a SUNAT al cobrar; si no hay internet queda en cola y se reintenta. Esta vista te dice si "
             "todo está aceptado y qué falta enviar antes de que venza el plazo.", lado="centro"),
        Paso("Estado de un vistazo", "Cuántos fueron aceptados, cuántos esperan ser enviados, cuántos tienen "
             "problemas y el último día para enviar el más antiguo (3 días para facturas).", "kpis", "abajo-der"),
        Paso("Buscar y filtrar", "Busca por número, cliente o mensaje de SUNAT y filtra los que están por enviar, "
             "los que tienen problemas, los aceptados o los dados de baja.", "filtros", "abajo-der"),
        Paso("Comprobantes", "Toca uno para ver la respuesta de SUNAT, su valor resumen y los enlaces al PDF, XML y "
             "constancia (CDR). Desde ahí reintentas un envío o reemites uno rechazado.", "tabla", "arriba-der"),
        Paso("Enviar ahora y configurar", "«Enviar pendientes ahora» fuerza el envío sin esperar al ciclo automático. "
             "«Configurar» lleva a Ajustes › Facturación electrónica (proveedor, token, series, Amazonía…).",
             "acciones", "abajo-der"),
    ]),
    "caja": ("Caja", ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED, [
        Paso("¿Para qué sirve la caja?", "Controla el dinero de cada turno: la abres con un monto inicial, el sistema "
             "suma las ventas en efectivo, los cobros, ingresos y egresos, y al cerrar cuentas el dinero para "
             "cuadrar.", lado="centro"),
        Paso("Acciones de caja", "Abre o cierra la caja, registra ingresos (sencillo, aportes) y egresos (gastos, "
             "pagos) e imprime un arqueo parcial sin cerrarla. Al cerrar cuentas billetes y monedas y se imprime el "
             "cierre con lo que sobra o falta.", "acciones", "abajo-der"),
        Paso("Estado de la caja", "Con la caja abierta ves el efectivo que debe haber en la gaveta, lo cobrado por "
             "cada forma de pago y cada movimiento del turno. Más abajo están los cierres anteriores: tócalos para "
             "ver su detalle.", "contenido", "abajo-der"),
    ]),
    "clientes": ("Clientes", ft.Icons.PEOPLE_OUTLINE, [
        Paso("¿Para qué sirve esta vista?", "Registra a tus clientes para emitirles boletas o facturas con sus datos, "
             "venderles al crédito y llevar su estado de cuenta.", lado="centro"),
        Paso("Nuevo cliente", "Registra el DNI o RUC, teléfono, dirección y, si le vendes al crédito, su límite.",
             "acciones", "abajo-der"),
        Paso("Buscar y filtrar", "Encuentra a un cliente por nombre, documento o teléfono. «Con deuda» muestra solo a "
             "quienes te deben.", "filtros", "abajo-der"),
        Paso("Lista de clientes", "Toca un cliente para ver su estado de cuenta, registrar un cobro (se aplica a sus "
             "ventas más antiguas) o editar sus datos.", "tabla", "abajo-der"),
    ]),
    "proveedores": ("Proveedores", ft.Icons.LOCAL_SHIPPING_OUTLINED, [
        Paso("¿Para qué sirve esta vista?", "Aquí están quienes te venden la mercadería, con sus compras y lo que les "
             "debes.", lado="centro"),
        Paso("Nuevo proveedor", "Registra la razón social, el RUC y los datos de contacto.", "acciones",
             "abajo-der"),
        Paso("Buscar y filtrar", "Por razón social, RUC o contacto. «Por pagar» muestra solo a quienes les debes.",
             "filtros", "abajo-der"),
        Paso("Lista de proveedores", "Toca un proveedor para ver sus compras, pagarle o registrarle una compra nueva.",
             "tabla", "abajo-der"),
    ]),
    "productos": ("Productos", ft.Icons.INVENTORY_2_OUTLINED, [
        Paso("¿Para qué sirve esta vista?", "Es tu catálogo: todo lo que vendes, con su precio, costo, stock, códigos "
             "y presentaciones. Los servicios (que no llevan stock) también van aquí.", lado="centro"),
        Paso("Nuevo producto", "Crea un producto con su código de barras (o genera uno interno), categoría, unidad, "
             "precio, precio por mayor, presentaciones, stock mínimo e imagen.", "nuevo", "abajo-der"),
        Paso("Etiquetas", "Imprime etiquetas con código de barras y precio en hojas A4 adhesivas.", "etiquetas",
             "abajo-der"),
        Paso("Importar y exportar", "Carga muchos productos a la vez desde Excel o CSV (descarga primero la "
             "plantilla) o exporta el catálogo completo.", "importar", "abajo-der"),
        Paso("Buscar y filtrar", "Por nombre, código, código de barras, marca o categoría; también ver solo los de "
             "stock bajo, los agotados o los inactivos.", "filtros", "abajo-der"),
        Paso("Catálogo", "Toca un producto para editarlo. La columna Stock te avisa en color cuando está bajo el "
             "mínimo o agotado.", "tabla", "abajo-der"),
    ]),
    "inventario": ("Inventario", ft.Icons.WAREHOUSE_OUTLINED, [
        Paso("¿Para qué sirve el inventario?", "Todo lo que pasa con tu mercadería: cuánto hay, cuánto vale, cada "
             "entrada y salida, los lotes y vencimientos, los conteos físicos y los traslados.", lado="centro"),
        Paso("Vistas del inventario", "Existencias: stock y valor de cada producto. Movimientos: el kardex con "
             "documento, costo y saldo. Lotes: lo que vence pronto. Tomas de inventario: el conteo físico. "
             "Traslados: entre almacenes o tiendas.", "selector", "abajo-der"),
        Paso("Ajustes, tomas y traslados", "Ajusta el stock con un motivo (merma, vencido, robo, sobrante…), inicia "
             "una toma de inventario física (con modo escáner) o traslada mercadería entre almacenes.", "acciones",
             "abajo-der"),
        Paso("Detalle", "El contenido de la vista elegida. En Existencias, toca un producto para ver su kardex "
             "completo.", "cuerpo", "abajo-der"),
    ]),
    "compras": ("Compras", ft.Icons.SHOPPING_CART_OUTLINED, [
        Paso("¿Para qué sirve esta vista?", "Registra lo que compras a tus proveedores. Al guardar una compra el stock "
             "sube, se actualiza el costo promedio y, si quedó saldo, pasa a cuentas por pagar.", lado="centro"),
        Paso("Nueva compra", "Ingresa el documento del proveedor, los productos con su costo (con o sin IGV), lotes "
             "y vencimientos, y cómo pagaste: al contado, una parte o al crédito.", "acciones", "abajo-der"),
        Paso("Resumen", "Lo comprado en el período, cuántos documentos y cuánto debes en total a tus proveedores.",
             "kpis", "abajo-der"),
        Paso("Período", "Elige las fechas de las compras que quieres ver.", "periodo", "abajo-der"),
        Paso("Buscar y filtrar", "Por documento, proveedor o estado: por pagar o anuladas.", "filtros", "abajo-der"),
        Paso("Compras registradas", "Toca una compra para ver su detalle, registrar un pago o anularla (la mercadería "
             "sale del stock).", "tabla", "arriba-der"),
    ]),
    "reportes": ("Reportes", ft.Icons.ASSESSMENT_OUTLINED, [
        Paso("¿Para qué sirven los reportes?", "Información para decidir: ventas, utilidad, inventario valorizado, "
             "kardex, compras y cuentas, listos para imprimir o enviar.", lado="centro"),
        Paso("Configura el reporte", "Elige el tipo de reporte, el período y, si aplica, el almacén o la categoría. "
             "Luego pulsa «Generar reporte».", "configuracion", "der"),
        Paso("Vista previa", "El reporte aparece aquí para que lo revises antes de exportarlo.", "resultado", "izq"),
        Paso("Exportar", "Guárdalo en Excel para trabajarlo, en PDF con el logo del negocio para imprimir o enviar, "
             "o en CSV.", "exportar", "abajo-izq"),
    ]),
    "ajustes": ("Ajustes", ft.Icons.SETTINGS_OUTLINED, [
        Paso("¿Para qué sirven los ajustes?", "Aquí adaptas InventaPro a tu negocio. Cada cambio queda registrado en "
             "la bitácora.", lado="centro"),
        Paso("Apartados", "Negocio y marca (logo, colores, tema y el fondo del inicio de sesión), moneda e "
             "impuestos, comprobantes y series, facturación electrónica (SUNAT), inventario, categorías y unidades, "
             "almacenes, usuarios y roles, respaldos y la bitácora.", "menu", "der"),
        Paso("Opciones del apartado", "Los interruptores se guardan al momento; los formularios, con su botón "
             "«Guardar». En «Respaldo y migración» activa la copia diaria en un USB: es tu seguro.", "cuerpo",
             "abajo-izq"),
    ]),
}

ATAJOS = [
    ("En cualquier vista", [("F1", "Ir al punto de venta"), ("Ctrl+L", "Bloquear la pantalla"),
                            ("F11", "Pantalla completa")]),
    ("Punto de venta", [("F2", "Buscar o escanear"), ("Esc", "Limpiar la búsqueda"), ("F4", "Elegir el cliente"),
                        ("F6", "Descuento a toda la venta"), ("F8", "Poner la venta en espera"),
                        ("F9", "Cobrar (también F12)"), ("Enter", "Con la búsqueda vacía, cobrar"),
                        ("3*código", "Agregar 3 unidades de ese código")]),
    ("En las guías", [("Flecha_derecha", "Siguiente paso"), ("Flecha_izquierda", "Paso anterior"),
                      ("Esc", "Cerrar la guía")]),
]


def tiene_guia(clave):
    return clave in GUIAS


def tecla(texto_):
    """Una tecla dibujada como tal. Las flechas van como ícono: la fuente de la versión web no trae «←»."""
    flechas = {"Flecha_derecha": ft.Icons.ARROW_FORWARD, "Flecha_izquierda": ft.Icons.ARROW_BACK}
    if texto_ in flechas:
        contenido = ft.Icon(flechas[texto_], size=13)
    else:
        contenido = ft.Text(texto_, size=11.5, weight=ft.FontWeight.W_600, font_family="Consolas")
    return ft.Container(contenido,
                        padding=ft.Padding.symmetric(horizontal=7, vertical=2), border_radius=5,
                        bgcolor=ft.Colors.SURFACE_CONTAINER, border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT))


def _opaco(color):
    """Un color que tapa lo de atrás (los de `with_opacity` llevan «,opacidad»)."""
    return bool(color) and color != ft.Colors.TRANSPARENT and "," not in str(color)


def _hijos(control):
    hijos = []
    contenido = getattr(control, "content", None)
    if isinstance(contenido, ft.Control):
        hijos.append(contenido)
    controles = getattr(control, "controls", None)
    if isinstance(controles, list):
        hijos += [c for c in controles if isinstance(c, ft.Control)]
    return hijos


def ruta_hasta(raiz, objetivo):
    """Los controles desde `raiz` hasta `objetivo` (ambos incluidos), o None si no está en el árbol o algún
    eslabón está oculto."""
    pila = [(raiz, [raiz])]
    vistos = set()
    while pila:
        nodo, ruta = pila.pop()
        if getattr(nodo, "visible", True) is False:
            continue
        if nodo is objetivo:
            return ruta
        if id(nodo) in vistos:
            continue
        vistos.add(id(nodo))
        pila.extend((hijo, ruta + [hijo]) for hijo in reversed(_hijos(nodo)))
    return None


class Guia:
    def __init__(self, app):
        self.app = app
        self.clave = None
        self.pasos = []                 # [(Paso, control o None)]
        self.i = 0
        self.capa = None
        self.automatica = False
        self._cambios = []              # (control, atributo, valor original)
        self._tocados = set()
        self._boton = None

    @property
    def activa(self):
        return self.capa is not None

    # ── Lo que ya vio cada usuario ──

    def _usuario(self):
        return self.app.usuario["usuario"] if self.app.usuario else None

    def estado(self):
        usuario = self._usuario()
        return self.app.db.guias(usuario) if usuario else {"vistas": [], "automaticas": False}

    def automaticas(self):
        return self.estado()["automaticas"]

    def fijar_automaticas(self, valor):
        if self._usuario():
            self.app.db.guardar_guias(self._usuario(), automaticas=valor)

    def reiniciar(self):
        """Vuelve a mostrar todas las guías (recorrido incluido) como la primera vez."""
        if self._usuario():
            self.app.db.guardar_guias(self._usuario(), vistas=[], automaticas=True)

    def _marcar_vista(self, clave):
        usuario = self._usuario()
        if usuario and clave:
            vistas = set(self.app.db.guias(usuario)["vistas"]) | {clave}
            self.app.db.guardar_guias(usuario, vistas=vistas)

    def _pendiente(self, clave):
        if self.activa or self.app.vista != "admin" or not self._usuario() or clave not in GUIAS:
            return False
        estado = self.estado()
        if not estado["automaticas"] or clave in estado["vistas"]:
            return False
        return clave == "general" or "general" in estado["vistas"]   # primero el recorrido general

    # ── Arranque automático ──

    def al_iniciar_sesion(self):
        if self._pendiente("general"):
            self.app.page.run_task(self._mostrar_luego, "general")

    def al_entrar(self, seccion):
        if self._pendiente(seccion):
            self.app.page.run_task(self._mostrar_luego, seccion)

    async def _mostrar_luego(self, clave):
        await asyncio.sleep(0.6)        # que la vista termine de dibujarse y de cargar sus datos
        sigue_ahi = clave == "general" or self.app.seccion == clave
        if sigue_ahi and self._pendiente(clave) and not self.app.hay_dialogo():
            self.iniciar(clave, automatica=True)

    # ── Recorrido ──

    def iniciar(self, clave, automatica=False):
        """Muestra la guía `clave` («general» o una sección). Devuelve False si no hay nada que mostrar."""
        app = self.app
        if clave not in GUIAS or app.vista != "admin" or not app.shell:
            return False
        self.cerrar(marcar=False)
        if clave == "general":
            zonas = app.shell.zonas
        else:
            if app.seccion != clave:
                if not app.disponible(clave):
                    return False
                app.ir(clave)
            zonas = getattr(app.secciones.get(clave), "zonas", {})
        pasos = []
        for paso in GUIAS[clave][2]:
            if paso.zona is None:
                pasos.append((paso, None))
                continue
            control = zonas.get(paso.zona)
            if control is not None and ruta_hasta(app.raiz, control):
                pasos.append((paso, control))
        if not any(control for _, control in pasos):
            return False
        self.clave, self.pasos, self.i, self.automatica = clave, pasos, 0, automatica
        self.tarjeta = ft.Container(width=ANCHO_TARJETA, bgcolor=ft.Colors.SURFACE, border_radius=16,
                                    padding=ft.Padding.only(left=20, right=12, top=16, bottom=14),
                                    border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
                                    shadow=ft.BoxShadow(blur_radius=40, spread_radius=2, offset=ft.Offset(0, 14),
                                                        color=ft.Colors.with_opacity(0.45, "#000000")))
        self.soporte = ft.Container(self.tarjeta, animate=ft.Animation(260, ft.AnimationCurve.EASE_OUT_CUBIC))
        self.capa = ft.Stack([
            ft.Container(bgcolor=ft.Colors.TRANSPARENT, on_click=accion(lambda: None)),   # bloquea la app debajo
            self.soporte,
        ], fit=ft.StackFit.EXPAND)
        app.page.overlay.append(self.capa)
        self._pintar()
        return True

    def siguiente(self):
        if not self.activa:
            return
        if self.i >= len(self.pasos) - 1:
            self.cerrar()
            return
        self.i += 1
        self._pintar()

    def anterior(self):
        if self.activa and self.i > 0:
            self.i -= 1
            self._pintar()

    def cerrar(self, marcar=True):
        """Termina la guía y deja todo como estaba. `marcar`: ya no se mostrará sola."""
        if not self.activa:
            return
        clave = self.clave
        self._restaurar()
        try:
            self.app.page.overlay.remove(self.capa)
        except ValueError:
            pass
        self.capa, self.clave, self.pasos, self._boton = None, None, [], None
        self.app.page.update()
        if not marcar:
            return
        self._marcar_vista(clave)
        vista = self.app.secciones.get(self.app.seccion)
        if hasattr(vista, "enfocar"):
            self.app.page.run_task(vista.enfocar)
        if clave == "general":
            self.al_entrar(self.app.seccion)    # sigue la guía de la vista en la que está

    def no_mostrar_mas(self):
        self.fijar_automaticas(False)
        self.cerrar()
        self.app.aviso("Listo, no se mostrarán solas. Las encuentras en «Ayuda», abajo a la izquierda.", tipo="info")

    async def tecla(self, e):
        if e.key == "Escape":
            self.cerrar()
        elif e.key in ("Arrow Right", "Page Down"):
            self.siguiente()
        elif e.key in ("Arrow Left", "Page Up"):
            self.anterior()

    # ── Resaltado ──

    def _fijar(self, control, atributo, valor):
        if (id(control), atributo) not in self._tocados:
            self._tocados.add((id(control), atributo))
            self._cambios.append((control, atributo, getattr(control, atributo)))
        setattr(control, atributo, valor)

    def _restaurar(self):
        for control, atributo, valor in reversed(self._cambios):
            setattr(control, atributo, valor)
        self._cambios, self._tocados = [], set()

    def _resaltar(self, objetivo):
        app = self.app
        self._fijar(app.page, "bgcolor", FONDO[app.page.theme_mode == ft.ThemeMode.DARK])
        if objetivo is None:
            if app.raiz.content is not None:
                self._fijar(app.raiz.content, "opacity", ATENUADO)
            return None
        ruta = ruta_hasta(app.raiz, objetivo)
        if not ruta:
            return None
        fondo = ft.Colors.SURFACE_CONTAINER_LOW
        for nodo in ruta[:-1]:
            if isinstance(nodo, ft.Container) and _opaco(nodo.bgcolor):
                fondo = nodo.bgcolor          # el fondo sobre el que se ve normalmente
        for padre, hijo in zip(ruta, ruta[1:]):
            hermanos = getattr(padre, "controls", None)
            if isinstance(hermanos, list):
                for otro in hermanos:
                    if otro is not hijo and isinstance(otro, ft.Control) and hasattr(otro, "opacity"):
                        self._fijar(otro, "opacity", ATENUADO)
            if isinstance(padre, ft.Container) and padre.bgcolor is not None:
                self._fijar(padre, "bgcolor", ft.Colors.TRANSPARENT)
                if padre.shadow:
                    self._fijar(padre, "shadow", None)
        self._fijar(objetivo, "bgcolor", objetivo.bgcolor if _opaco(objetivo.bgcolor) else fondo)
        self._fijar(objetivo, "shadow", [
            ft.BoxShadow(spread_radius=3, blur_radius=0, color=Marca.acento_oscuro),
            ft.BoxShadow(spread_radius=8, blur_radius=30, color=ft.Colors.with_opacity(0.55, Marca.acento_oscuro)),
        ])
        return ruta

    async def _traer(self, ruta, objetivo):
        """Desplaza la columna que contiene al componente para que quede a la vista."""
        for nodo in reversed(ruta[:-1]):
            if getattr(nodo, "scroll", None) is not None and hasattr(nodo, "scroll_to"):
                try:
                    await nodo.scroll_to(scroll_key=objetivo.key, duration=350)
                except Exception:
                    pass
                return

    async def _enfocar_boton(self):
        try:
            if self._boton is not None:
                await self._boton.focus()
        except Exception:
            pass

    def _pintar(self):
        app = self.app
        self._restaurar()
        paso, control = self.pasos[self.i]
        ruta = self._resaltar(control)
        self.tarjeta.content = self._contenido(paso)
        alineacion, relleno = self._ubicacion(paso)
        self.soporte.alignment, self.soporte.padding = alineacion, relleno
        app.page.update()
        if ruta and control is not None and control.key is not None:
            app.page.run_task(self._traer, ruta, control)
        app.page.run_task(self._enfocar_boton)

    def _ubicacion(self, paso):
        izquierda = 236 + 24             # ANCHO_LATERAL de la app + margen
        lado = paso.lado
        if lado == "menu":
            y = self.app.shell.y_menu.get(paso.zona, 200) - 34
            alto = self.app.page.height or 0
            if alto and y + ALTO_TARJETA > alto - 36:
                return ft.Alignment.BOTTOM_LEFT, ft.Padding.only(left=izquierda - 6, bottom=36)
            return ft.Alignment.TOP_LEFT, ft.Padding.only(left=izquierda - 6, top=max(16, y))
        return {
            "pantalla": (ft.Alignment.CENTER, ft.Padding.all(24)),
            "centro": (ft.Alignment.CENTER, ft.Padding.only(left=izquierda, right=24)),
            "menu-abajo": (ft.Alignment.BOTTOM_LEFT, ft.Padding.only(left=izquierda - 6, bottom=36)),
            "abajo-der": (ft.Alignment.BOTTOM_RIGHT, ft.Padding.only(right=32, bottom=48)),
            "abajo-izq": (ft.Alignment.BOTTOM_LEFT, ft.Padding.only(left=izquierda, bottom=48)),
            "arriba-der": (ft.Alignment.TOP_RIGHT, ft.Padding.only(right=32, top=24)),
            "arriba-izq": (ft.Alignment.TOP_LEFT, ft.Padding.only(left=izquierda, top=24)),
            "der": (ft.Alignment.CENTER_RIGHT, ft.Padding.only(right=32)),
            "izq": (ft.Alignment.CENTER_LEFT, ft.Padding.only(left=izquierda)),
        }.get(lado, (ft.Alignment.BOTTOM_RIGHT, ft.Padding.only(right=32, bottom=48)))

    def _contenido(self, paso):
        titulo_guia, icono_guia, _ = GUIAS[self.clave]
        n, i = len(self.pasos), self.i
        nombre = (self.app.usuario["nombre"].split() or [""])[0] if self.app.usuario else ""
        ultimo = i == n - 1
        cabecera = ft.Row([
            estilo.icono_caja(paso.icono or self._icono_de(paso) or icono_guia, Marca.primario, 40),
            ft.Column([
                ft.Text(titulo_guia.upper(), size=10.5, weight=ft.FontWeight.W_700, color=Marca.acento_claro,
                        style=ft.TextStyle(letter_spacing=0.8)),
                ft.Text(paso.titulo.format(nombre=nombre), size=17, weight=ft.FontWeight.W_700),
            ], spacing=2, expand=True, tight=True),
            estilo.boton_icono(ft.Icons.CLOSE, "Cerrar la guía (Esc)", accion(self.cerrar), 18,
                               ft.Colors.ON_SURFACE_VARIANT),
        ], spacing=12, vertical_alignment=ft.CrossAxisAlignment.START)
        cuerpo = [cabecera,
                  ft.Container(ft.Text(paso.texto.format(nombre=nombre), size=13.5), padding=ft.Padding.only(right=8))]
        if paso.atajo:
            cuerpo.append(ft.Row([ft.Icon(ft.Icons.KEYBOARD_OUTLINED, size=16, color=ft.Colors.ON_SURFACE_VARIANT),
                                  secundario("Atajo:", 12), *[tecla(t) for t in paso.atajo.split()]], spacing=6))
        progreso = ft.Row([
            ft.ProgressBar(value=(i + 1) / n, expand=True, bar_height=4, border_radius=2, color=Marca.primario,
                           bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST),
            secundario(f"{i + 1} de {n}", 11.5),
        ], spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER)
        self._boton = boton("Entendido" if ultimo else "Siguiente", ft.Icons.CHECK if ultimo else ft.Icons.ARROW_FORWARD,
                            accion(self.siguiente), "primario", alto=36)
        botones = ft.Row([
            boton("Saltar guía", on_click=accion(self.cerrar), tipo="fantasma", alto=36) if not ultimo
            else ft.Container(),
            ft.Container(expand=True),
            boton("Anterior", on_click=accion(self.anterior), alto=36) if i else ft.Container(),
            self._boton,
        ], spacing=8)
        cuerpo += [ft.Container(progreso, padding=ft.Padding.only(top=4, right=8)), botones]
        if self.automatica and i == 0:
            cuerpo.append(ft.Container(
                ft.Text("No mostrar las guías automáticamente", size=11.5, color=ft.Colors.ON_SURFACE_VARIANT,
                        style=ft.TextStyle(decoration=ft.TextDecoration.UNDERLINE)),
                on_click=accion(self.no_mostrar_mas), padding=ft.Padding.only(top=2), ink=True, border_radius=4,
                tooltip="Podrás verlas cuando quieras desde «Ayuda», en la barra de estado"))
        return ft.Column(cuerpo, spacing=12, tight=True)

    def _icono_de(self, paso):
        if paso.zona and paso.zona.startswith("menu:"):
            from .app import SECCIONES
            for clave, _, icono, _, _ in SECCIONES:
                if clave == paso.zona[5:]:
                    return icono
        return None


def dialogo_atajos(app):
    filas = []
    for grupo, atajos in ATAJOS:
        filas.append(estilo.etiqueta(grupo))
        for teclas, que in atajos:
            filas.append(ft.Row([ft.Container(ft.Row([tecla(t) for t in teclas.split()], spacing=4), width=110),
                                 ft.Text(que, size=13)], spacing=12))
        filas.append(ft.Container(height=4))
    app.dialogo("Atajos de teclado", ft.Column(filas, spacing=8, tight=True), [
        boton("Cerrar", on_click=accion(app.cerrar_dialogo), tipo="primario")], ancho=440,
        icono=ft.Icons.KEYBOARD_OUTLINED)
