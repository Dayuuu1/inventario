# Reglas de negocio y catálogos SUNAT que debe implementar un POS (bodega/ferretería) en Puerto Maldonado, Madre de Dios — situación a diciembre 2026

> Notas de investigación. Fecha de corte: 1 de diciembre de 2026. Las fuentes primarias (resoluciones SUNAT, informes SUNAT) se leyeron en texto completo cuando fue posible (PDF extraído). Los resultados de búsqueda y los blogs comerciales se marcan como fuentes secundarias. Donde se usa el Anexo N.° 8 de 2017 (versión publicada de los catálogos), se advierte que los catálogos fueron ampliados después y que la versión vigente en cpe.sunat.gob.pe no pudo descargarse (HTTP 403).

## 1. Series, numeración, contingencia, plazos de envío y "nota de venta"

### Takeaway
Las series electrónicas tienen 4 caracteres alfanuméricos: empiezan con F (factura y notas que la modifican) o B (boleta y notas que la modifican), con un correlativo de hasta 8 dígitos que empieza en 1. Los comprobantes de contingencia (impresos) usan serie numérica de 4 dígitos. La "nota de venta" interna no es comprobante de pago, porque solo lo son los documentos que enumera el Reglamento de Comprobantes de Pago (RCP). Plazos actuales: la factura y sus notas se envían hasta 3 días calendario después de emitidas; la baja de facturas y el resumen diario de boletas, hasta el 7.° día calendario.

### Cited Findings
- **Serie de las notas de crédito electrónicas.** La serie "será alfanumérica compuesta por cuatro (4) caracteres e inicia en B si en el campo Tipo de documento que se modifica se consigna el código '03'". Para la factura (01) y otros documentos con derecho a crédito fiscal "inicia con F". "El número correlativo podrá ser hasta de 8 posiciones iniciando en 1." En la representación impresa debe ir la denominación "Nota de crédito electrónica" antes de la numeración — [Anexo de la RS N.° 000048-2026/SUNAT (Anexo N.° 3, Nota de crédito electrónica)](https://www.sunat.gob.pe/legislacion/superin/2026/anexo-000048-2026.pdf)
- **Una nota de crédito modifica un solo comprobante.** "La nota de crédito electrónica puede modificar un solo comprobante de pago" (campo 10, motivo) — [Anexo RS 000048-2026](https://www.sunat.gob.pe/legislacion/superin/2026/anexo-000048-2026.pdf)
- **Tipos de documento (Catálogo 01) usados por un POS:** 01 factura, 03 boleta de venta, 07 nota de crédito, 08 nota de débito, 12 ticket de máquina registradora. El anexo de 2026 cita el código '12' (ticket) y '03' (boleta) como documentos modificables — [Anexo RS 000048-2026](https://www.sunat.gob.pe/legislacion/superin/2026/anexo-000048-2026.pdf); [Anexo RS 000049-2026 (resumen de comprobantes impresos)](https://www.sunat.gob.pe/legislacion/superin/2026/anexo-000049-2026.pdf)
- **Contingencia (comprobantes impresos).** En el "Resumen de comprobantes impresos" el campo "Número de serie del comprobante" es **numérico de 4** dígitos. Debe ser una serie autorizada y cada registro lleva un estado: 0 anulado, 1 original, 2 modificado. El motivo "8. Baja o nula conexión a Internet" aparece para series "autorizad[as] para un domicilio fiscal o establecimiento anexo ubicado en una zona geográfica con baja o nula conexión a Internet" — [Anexo I RS 000049-2026](https://www.sunat.gob.pe/legislacion/superin/2026/anexo-000049-2026.pdf)
- **Cambio de contingencia (RS 000048-2026).** Los emisores electrónicos designados no podrán usar tickets ni otros documentos autorizados (literales b, c y k del inciso 6.1, numeral 6, art. 4 del RCP) cuando corresponda emitir factura o boleta electrónica. En su lugar "debe[n] emitir... una factura o una boleta en formato impreso o importado por imprenta autorizada" (nuevo segundo párrafo del numeral 3.2, art. 3, RS 300-2014/SUNAT) — [RS N.° 000048-2026/SUNAT, art. 8.1](https://www.sunat.gob.pe/legislacion/superin/2026/000048-2026.pdf)
- **Vigencia de la RS 000048-2026.** El texto original fija el 1 de agosto de 2026, y algunos párrafos el 1 de noviembre de 2026 — [RS 000048-2026, Primera DCF](https://www.sunat.gob.pe/legislacion/superin/2026/000048-2026.pdf). **Fue postergada:** la RS N.° 000143-2026/SUNAT trasladó la vigencia al **1 de enero de 2027** (la designación por servicios aeroportuarios pasa al 1 de abril de 2027) — [RS 000143-2026/SUNAT](https://www.sunat.gob.pe/legislacion/superin/2026/000143-2026.pdf); [B&B Consultores](https://bybconsultores.pe/comprobantes-de-pago/sunat-posterga-rs-000048-2026-emision-electronica-see-2027/); [El Peruano](https://elperuano.pe/noticia/301487-sunat-amplia-plazos-para-implementar-nuevas-reglas-de-emision-electronica-conoce-las-nuevas-fechas)
- **Plazo de envío de la factura y sus notas (SEE-Del contribuyente).** Se remiten "en la fecha de emisión consignada en dichos documentos o incluso hasta en un plazo máximo de tres días calendario contado desde el día calendario siguiente a esa fecha" (art. 12.1 a) de la RS 097-2012, en la redacción de la RS 000048-2026) — [RS 000048-2026, art. 9](https://www.sunat.gob.pe/legislacion/superin/2026/000048-2026.pdf)
- **Plazo en SEE-OSE.** Mismo plazo de 3 días calendario. "Vencido aquel plazo... lo que reciba no tendrá la calidad de factura electrónica... aun cuando hubiera sido entregada al adquirente" (párrafo 15.1, RS 117-2017) — [RS 000048-2026, art. 11](https://www.sunat.gob.pe/legislacion/superin/2026/000048-2026.pdf)
- **Plazo de 3 días frente a "día siguiente":** la RS 193-2020 (vigente desde el 1 de abril de 2021) fijaba para factura y nota vinculada el envío "hasta el día calendario siguiente" (SEE-SFS y SEE-OSE). Esa regla quedó **superada** por el plazo de 3 días — [RS 193-2020/SUNAT, arts. 4.1 y 5.1](https://www.sunat.gob.pe/legislacion/superin/2020/193-2020.pdf). Limafocus atribuye el plazo de 3 días a la RS 000003-2023/SUNAT — [Limafocus](https://www.limafocus.com/articulos/factura-o-boleta-electronica-cuando-emitir). **Contradicción:** Modelo.pe y Noticiero Contable dicen que en 2026 el plazo es "hasta el día siguiente", y FDevPE habla de "1 hora". Ninguno cita una norma; el texto oficial de 2026 dice 3 días — [Modelo.pe](https://modelo.pe/blog/como-emitir-factura-electronica-2026-paso-a-paso/); [Noticiero Contable](https://noticierocontable.com/obligacion-emitir-comprobantes-electronicos/); [FDevPE](https://fdevpe.com/blog/facturacion-electronica-sunat-2026-obligaciones-nuevas/)
- **Boletas.** El resumen diario de boletas y de sus notas se envía "hasta el sétimo día calendario contado a partir del día calendario siguiente al de su generación" (art. 14.2 b, RS 097-2012) — [RS 000048-2026](https://www.sunat.gob.pe/legislacion/superin/2026/000048-2026.pdf). Limafocus añade que la boleta enviada de forma individual va hasta el 5.° día calendario, o hasta el 7.° si va en resumen diario (cita la RS 114-2019) — [Limafocus](https://www.limafocus.com/articulos/factura-o-boleta-electronica-cuando-emitir)
- **La "nota de venta" no es comprobante.** "Conforme al artículo 2 del Reglamento de Comprobantes de Pago (RCP)... solo se consideran comprobantes de pago, siempre que cumplan con todas las características y los requisitos mínimos establecidos en dicho reglamento", los documentos que enumera el art. 4 del RCP — [RS 000048-2026, considerandos](https://www.sunat.gob.pe/legislacion/superin/2026/000048-2026.pdf)

### Inferences
- **Series en el POS:** factura `F` + 3 caracteres (p. ej. F001) y boleta `B` + 3 (B001). Las notas de crédito y débito usan una serie F o B según el comprobante que modifican (p. ej. FC01/BC01 o F001/B001 con su propia numeración). El correlativo va de 1 a 99999999, sin saltos ni reutilización por serie. El anexo de 2026 lo exige de forma explícita para las notas; para facturas y boletas la regla equivalente está en los anexos 1 y 2 de la RS 097-2012, que no se descargaron en esta sesión.
- **Contingencia:** el POS debe tener talonarios o series impresas numéricas (0001…) autorizadas, registrar lo emitido en contingencia e informarlo a SUNAT con el "Resumen de comprobantes impresos" (estado, motivo, serie de 4 dígitos). Desde el 1 de enero de 2027, si el negocio es emisor electrónico designado, ya no podrá usar tickets de máquina registradora como respaldo en contingencia.
- **Nota de venta:** el POS puede imprimir una "proforma", "pedido" o "nota de venta" interna para control (por ejemplo, un despacho de almacén). No sustenta la venta ante SUNAT y no reemplaza la boleta o factura. Toda venta cobrada debe terminar en un comprobante (boleta, factura o ticket autorizado). Conviene rotularla como "documento no válido como comprobante de pago" para no inducir a error.
- **Validación en el POS:** bloquear el reenvío de facturas con más de 3 días calendario desde la fecha de emisión. Pasado ese plazo, el OSE o SUNAT las rechaza y el documento no tiene validez.

### Gaps
- No se descargó la regla exacta de serie de factura y boleta electrónica (anexos 1 y 2 vigentes de la RS 097-2012), porque cpe.sunat.gob.pe devolvió 403. La regla F/B de 4 caracteres para notas sí está confirmada.
- No se confirmó qué resolución creó la serie de contingencia por "baja o nula conexión a Internet" (aparece en el Anexo de la RS 000049-2026), ni su fecha de vigencia. Puede interesar a zonas rurales de Madre de Dios; conviene revisar el texto principal de la RS 000049-2026.
- No se verificó en fuente primaria la regla de que las ventas de hasta S/ 5 no requieren boleta salvo que el comprador la pida (con control diario).

## 2. Identificación del cliente (boleta > S/ 700, Catálogo 06, "clientes varios")

### Takeaway
La factura exige el RUC del adquirente (tipo 6). En la boleta, el comprador debe identificarse (nombre, tipo y número de documento) solo cuando el importe total **supera** S/ 700. Por debajo de ese monto se puede emitir a "clientes varios", con el guion "-" como tipo y número de documento. No se encontró ningún cambio a este umbral en 2026.

### Cited Findings
- **Catálogo 06 (tipos de documento de identidad), versión de 2017:** 0 DOC.TRIB.NO.DOM.SIN.RUC; 1 DNI; 4 Carnet de extranjería; 6 RUC; 7 Pasaporte; A Cédula diplomática; B Doc. identidad país de residencia (no domiciliado); C TIN; D IN — [SUNAT, Anexo N.° 8 (RS 245-2017), Catálogo 06](https://www.sunat.gob.pe/legislacion/superin/2017/anexoE-245-2017.pdf)
- **Documento requerido por comprobante.** "Este campo es obligatorio para los tipos de comprobantes de pago 01 Factura o 12 Ticket con derecho a crédito fiscal". "Para el tipo de operación 0112 (Venta Interna – Sustenta gastos deducibles Persona Natural), sólo se debe consignar RUC o DNI". En otros casos, si no se identifica al cliente, el nombre se reemplaza por un guion "-" — [Anexo I RS 000049-2026](https://www.sunat.gob.pe/legislacion/superin/2026/anexo-000049-2026.pdf)
- **Umbral S/ 700 en boleta.** Si el total de la boleta supera S/ 700, deben constar el nombre y el tipo y número de documento del comprador. S/ 700.00 exactos no lo activan; S/ 700.50 sí. El límite se mide por el total del comprobante, no por ítem. Por debajo, la identificación es opcional salvo que el cliente la pida — [Trámites Perú](https://tramitesperu.com/sunat/boleta-venta-electronica/); [FacturaSimple](https://facturasimple.com/pe/blog/pe-boleta-venta-electronica-consumidor-final) (fuentes secundarias; citan el RCP y la RS 114-2019/SUNAT)
- Ninguna de las fuentes revisadas cita una resolución de 2026 que cambie el umbral de S/ 700 — [búsqueda: Acepta, Yo-Facturo, InvyPerú y otros](https://acepta.com/pe/blog/cuando-emitir-boleta-de-venta-electronica-y-como-hacerlo/)

### Inferences
- **Reglas del POS:**
  - Factura: tipo de documento = 6 y RUC de 11 dígitos válido (dígito verificador; idealmente consulta de RUC activo y habido).
  - Boleta con total > S/ 700.00: exigir tipo (1, 4, 6, 7, …) y número, más el nombre.
  - Boleta con total ≤ S/ 700: permitir "CLIENTES VARIOS" con tipo "-"/"0" y número "-" (el valor exacto depende del OSE; en UBL suele usarse `schemeID="-"` o `0` con número `00000000`).
  - El "0" del Catálogo 06 es "doc. tributario no domiciliado sin RUC" y no significa propiamente "sin documento". Conviene confirmar con el OSE o PSE qué valor acepta para "varios".
- El catálogo vigente añadió códigos (p. ej. E TAM, F Permiso Temporal de Permanencia, G salvoconducto, H Carné de Permiso Temporal de Permanencia), útiles para clientes extranjeros en la frontera con Brasil y Bolivia. No se confirmó con fuente primaria en esta sesión (ver Gaps).

### Gaps
- No se obtuvo la versión vigente (2026) del Catálogo 06 con los códigos añadidos después de 2017.
- No se verificó en norma primaria el valor exacto que SUNAT valida para "sin documento" en boleta ("-" frente a "0").

## 3. Forma de pago (Contado / Crédito y cuotas)

### Takeaway
Desde el 1 de abril de 2021 (RS 193-2020/SUNAT), toda **factura electrónica** debe indicar "Contado" o "Crédito". Si es crédito, debe incluir el **monto neto pendiente de pago** y la fecha y monto de cada cuota (o del pago único). La norma regula la forma de pago solo para la factura, no para la boleta. La corrección de estos datos se hace con la nota de crédito tipo 13.

### Cited Findings
- **Texto de la norma.** "s) Forma de pago de la factura electrónica: i. Contado: Si el importe total de la venta... se paga en la fecha de su emisión. ii. Crédito: Si el importe total... se paga total o parcialmente en fecha posterior a la de su emisión. En este caso, adicionalmente, se debe ingresar el monto neto pendiente de pago y la(s) fecha(s) de vencimiento del pago único o de las cuotas y los montos correspondientes a cada cuota" — [RS 193-2020/SUNAT](https://www.sunat.gob.pe/legislacion/superin/2020/193-2020.pdf)
- **Monto neto pendiente.** "El monto neto pendiente de pago no incluye las retenciones del IGV, el monto del depósito que deba efectuar el adquirente... según el Sistema de Pago de Obligaciones Tributarias [detracciones]... y otras deducciones" — [RS 193-2020/SUNAT](https://www.sunat.gob.pe/legislacion/superin/2020/193-2020.pdf)
- **Vigencia.** "La presente resolución entra en vigencia el 1 de abril de 2021" — [RS 193-2020/SUNAT, Única DCF](https://www.sunat.gob.pe/legislacion/superin/2020/193-2020.pdf). Noticiero Contable menciona una postergación y una exigibilidad desde el 1 de setiembre de 2021 — [Noticiero Contable](https://noticierocontable.com/forma-de-pago-factura-electronica-sunat/) (secundaria, no verificada)
- **Corrección vía nota de crédito.** "El código '13' se utiliza para modificar la información rubro Datos adicionales - Forma de pago al crédito del Anexo N.° 1" (factura) — [Anexo II RS 193-2020](https://www.sunat.gob.pe/legislacion/superin/2020/anexo2-193-2020.pdf). Esta nota de crédito "no afecta la condición de emitido ni de otorgado del comprobante... corregido, el cual conserva el número correlativo" y debe emitirse "hasta el décimo (10) día hábil del mes siguiente" de emitido el comprobante (regla del SEE-SOL, art. 13 num. 1.7 RS 188-2010, modificado) — [RS 193-2020/SUNAT](https://www.sunat.gob.pe/legislacion/superin/2020/193-2020.pdf)
- **La retención del IGV como dato adicional.** La información de retención del IGV se incorporó como dato adicional, sin ser condición de emisión ni requisito mínimo — [resumen de búsqueda sobre la RS 193-2020 (SNI)](https://www.sni.org.pe/wp-content/uploads/2020/11/LA-SUNAT-MODIFICA-LA-NORMATIVA-OBRE-LA-EMISI%C3%93N-ELECTR%C3%93NICA-EN-RELACI%C3%93N-CON-LA-FACTURA-ELECTR%C3%93NICA.pdf) (secundaria)

### Inferences
- **En el POS:**
  - Factura al contado: `FormaPago = Contado` sin cuotas.
  - Factura a crédito (incluso con pago inicial o "a cuenta"): `FormaPago = Crédito`, con `MontoNetoPendiente` = total – pago inicial – retención IGV (3%, si el cliente es agente de retención) – detracción, si aplica. Luego, una o más cuotas (`Cuota001`, `Cuota002`, …) con monto y fecha de vencimiento posterior a la emisión. La suma de cuotas debe ser igual al monto neto pendiente.
- **Pagos parciales:** si el cliente paga una parte el mismo día y el resto después, la factura es "Crédito". Lo pagado no va como cuota; solo se declara el saldo pendiente.
- **Cambios posteriores:** si cambian las fechas o los montos de las cuotas, se emite una nota de crédito tipo 13, dentro del plazo indicado arriba.
- **Boleta:** la norma no exige forma de pago, pero el POS puede manejar crédito interno (cuentas por cobrar) sin reflejarlo en el XML. Algunos OSE aceptan el nodo de forma de pago en boletas de forma opcional (no verificado).

### Gaps
- No se confirmó en fuente primaria si alguna resolución posterior extendió la forma de pago a la boleta. Ninguna fuente revisada lo afirma.
- No se verificaron las validaciones exactas del OSE (por ejemplo, el código de error si la suma de cuotas no cuadra o si la fecha de la cuota es anterior o igual a la emisión).

## 4. IGV en 2026, tipos de afectación (Catálogo 07), valor unitario frente a precio y redondeo

### Takeaway
La tasa total sigue siendo **18%**. Desde el 1 de enero de 2026 la Ley 32387 la reparte en **15.5% IGV + 2.5% IPM** (antes 16% + 2%). En el comprobante electrónico se sigue mostrando un solo tributo IGV al 18%. Las MYPE de restaurantes y hoteles tienen tasa reducida (8% + 2.5% = 10.5% en 2026), que no aplica a bodegas ni ferreterías. Cada ítem lleva su código de afectación del Catálogo 07: 10 gravado, 20 exonerado, 30 inafecto, y 11–17, 21, 31–36 para retiros y gratuitas.

### Cited Findings
- **Ley N.° 32387** (publicada el 16 de junio de 2025): IPM 2.50% en 2026, 3.00% en 2027, 3.50% en 2028, 4.00% en 2029. IGV 15.50% en 2026, 15.00% en 2027, 14.50% en 2028, 14.00% en 2029. La carga total mantiene "la misma tasa inalterable del 18%" — [RSM Perú](https://www.rsm.global/peru/es/node/1494)
- La tabla de SUNAT muestra el 18% compuesto de "15,5% de IGV y 2,5% de Impuesto de Promoción Municipal, según la Ley N.° 32387" — [SUNAT Emprender – IGV](https://emprender.sunat.gob.pe/principales-impuestos/impuesto-general-las-ventas-igv/impuesto-general-las-ventas) (vía resumen de búsqueda)
- "En los comprobantes electrónicos el impuesto se sigue mostrando como 18% del valor de venta. La redistribución entre IGV e IPM es interna" — [CPESUNAT](https://cpesunat.com/igv-ipm-2026-nueva-composicion-18/) (secundaria)
- **Tasa reducida para MYPE de restaurantes, hoteles y alojamientos** (Ley 31556, ampliada por la Ley 32219): 8% IGV + 2.5% IPM = 10.5% en 2026. Requisitos: ventas anuales de hasta 1,700 UIT y al menos 70% de ingresos de esa actividad — [SUNAT Emprender – reducción IGV restaurantes/hoteles](https://emprender.sunat.gob.pe/principales-impuestos/imp-general-las-ventas-igv/reduccion-igv-para-restaurantes-hoteles); [Nubefact](https://www.nubefact.com/blog/actualizaciones-sunat/nueva-tasa-de-igv-e-ipm-2026-para-mypes-de-restaurantes-y-hoteles-en-peru). Las fuentes no coinciden sobre la tasa de 2027.
- **Catálogo 07 (tipo de afectación del IGV, `cbc:TaxExemptionReasonCode`):**
  - 10 Gravado – Operación onerosa; 11 Retiro por premio; 12 Retiro por donación; 13 Retiro; 14 Retiro por publicidad; 15 Bonificaciones; 16 Retiro por entrega a trabajadores; 17 IVAP.
  - 20 Exonerado – Operación onerosa; 21 Exonerado – Transferencia gratuita.
  - 30 Inafecto – Operación onerosa; 31 Inafecto – Retiro por bonificación; 32 Retiro; 33 Retiro por muestras médicas; 34 Retiro por convenio colectivo; 35 Retiro por premio; 36 Retiro por publicidad.
  - 40 Exportación.

  — [SUNAT, Anexo N.° 8 (2017), Catálogo 07](https://www.sunat.gob.pe/legislacion/superin/2017/anexoE-245-2017.pdf)
- **Catálogo 05 (tributos, UBL 2.1):** 1000 IGV (VAT, IGV); 1016 IVAP; 2000 ISC (EXC); 7152 ICBPER (OTH); 9995 Exportación (FRE, EXP); 9996 Gratuito (FRE, GRA); 9997 Exonerado (VAT, EXO); 9998 Inafecto (FRE, INA). La versión de 2017 incluye 9999 "Otros conceptos de pago" (OTH). Categorías UN/ECE 5305: S gravado, E exonerado, O inafecto, Z gratuito, G exportación — [Anexo VI RS 150-2019](https://www.sunat.gob.pe/legislacion/superin/2019/anexos-150-2019.pdf); [Anexo N.° 8 (2017)](https://www.sunat.gob.pe/legislacion/superin/2017/anexoE-245-2017.pdf)
- **Leyenda de gratuitas:** Catálogo 52, código 1002, "TRANSFERENCIA GRATUITA DE UN BIEN Y/O SERVICIO PRESTADO GRATUITAMENTE"; código 1000, "Monto en letras" — [Anexo N.° 8 (2017), Catálogo 52](https://www.sunat.gob.pe/legislacion/superin/2017/anexoE-245-2017.pdf)
- **Totales.** El "Sub total de la factura" es la suma del total valor de venta, el IGV, el ISC, otros tributos, los impuestos de operaciones gratuitas y el ICBPER. El "Monto total de tributos" es la suma de IGV/IVAP, ISC, otros tributos e ICBPER — [Anexo RS 150-2019](https://www.sunat.gob.pe/legislacion/superin/2019/anexos-150-2019.pdf)
- **Redondeo.** El ejemplo de Greenter (librería PHP para CPE) usa un campo de redondeo del total: `setRedondeo(0.04)`, subtotal 237.04 e importe total 237 — [Greenter – ejemplo ICBPER](https://greenter.dev/examples/icbper/)

### Inferences
- **Modelo de datos por ítem:** guardar `valor_unitario` (sin IGV, hasta 10 decimales) y `precio_unitario` (con IGV, el que ve el cliente). En el XML, `cbc:PriceAmount` del nodo `cac:Price` es el valor unitario sin impuestos. `cac:PricingReference/cac:AlternativeConditionPrice` con `PriceTypeCode` 01 es el precio unitario con impuestos, y 02 es el valor referencial en gratuitas.
- **Precios con IGV incluido** (lo normal en bodega): `valor_unitario = precio / 1.18` y `IGV_linea = round(valor_venta_linea × 0.18, 2)`.
- **Ítems exonerados (20) o inafectos (30):** precio = valor e IGV = 0. Se informan con tributo 9997/9998 y `Percent 0` (o 18 según el validador; ver Gaps).
- **Redondeo:** calcular por línea a 2 decimales. Si el total no coincide con lo cobrado, usar el campo de redondeo (`cbc:PayableRoundingAmount`), con tolerancia típica de ±1 sol (no verificado). SUNAT tolera diferencias pequeñas entre la suma de líneas y los totales (±1 en varias validaciones; no verificado en esta sesión).
- **Tasa en el POS:** dejar la tasa en un parámetro (18% total) y no "quemar" 16%. Para reportes internos, el desglose IGV/IPM cambia por año (15.5/2.5 en 2026; 15/3 en 2027).

### Gaps
- No se obtuvo la guía XML oficial vigente (cpe.sunat.gob.pe devolvió 403). No se verificaron los códigos de error ni las tolerancias de redondeo, ni si el validador exige `Percent` 18 o 0 en ítems exonerados.
- La versión vigente del Catálogo 07 puede tener descripciones actualizadas posteriores a 2017; los códigos numéricos citados sí son los que usan los PSE.

## 5. Amazonía (Ley 27037): exoneración del IGV en Madre de Dios, código 20 y leyenda 2001

### Takeaway
A junio de 2026, SUNAT sigue tratando como vigente la exoneración del IGV del numeral 13.1 del art. 13 de la Ley 27037 para contribuyentes **ubicados** en la Amazonía. Cubre (a) la venta de bienes en la zona para su consumo en la misma, (b) los servicios prestados en la zona y (c) los contratos de construcción. Una bodega o ferretería de Puerto Maldonado que cumpla los requisitos factura esas ventas con **afectación 20** (Exonerado – Operación onerosa), tributo **9997 EXO**, y la **leyenda 2001** del Catálogo 52. No se encontró ninguna norma de 2025–2026 que derogue o fije fecha de término a la exoneración de ventas internas. La exoneración de **importaciones** para consumo en la Amazonía sí tiene plazo: hasta el **31 de diciembre de 2028**.

### Cited Findings
- **Informe SUNAT de 2026.** El Informe N.° 000041-2026-SUNAT/7T0000 (16 de junio de 2026) señala que "el numeral 13.1 del artículo 13 de la Ley de la Amazonía señala que los contribuyentes ubicados en la Amazonía gozarán de la exoneración del IGV por: (a) la venta de bienes que se efectúan en dicha zona para su consumo en la misma, (b) los servicios que se presten en la referida zona; y, (c) los contratos de construcción o la primera venta de inmuebles". Añade que "los contribuyentes aplicarán el IGV en todas sus operaciones fuera de la Amazonía" — [Informe SUNAT N.° 000041-2026-SUNAT/7T0000](https://www.sunat.gob.pe/legislacion/oficios/2026/informe-oficios/i000041-2026-7T0000.pdf)
- **Requisitos concurrentes (art. 2 del Reglamento, DS 103-99-EF):**
  - (a) domicilio fiscal en la Amazonía, que coincida con la sede central;
  - (b) inscripción de la persona jurídica en las oficinas registrales de la Amazonía;
  - (c) al menos el 70% de los activos fijos en la Amazonía;
  - (d) no tener producción fuera de la Amazonía, requisito que "no es aplicable a las empresas de comercialización".

  Los requisitos deben mantenerse mientras dure el beneficio; si se incumple alguno, el beneficio se pierde desde el mes siguiente y por el resto del ejercicio — [Informe SUNAT 000041-2026](https://www.sunat.gob.pe/legislacion/oficios/2026/informe-oficios/i000041-2026-7T0000.pdf)
- **Importaciones.** "La exoneración del IGV por la importación de bienes que se destinen al consumo de la Amazonía, con excepción de las partidas arancelarias de los capítulos 84, 85 y 87 del arancel de aduanas, se amplía hasta el 31.12.2028" (Ley 30897) — [Informe SUNAT 000041-2026, nota 3](https://www.sunat.gob.pe/legislacion/oficios/2026/informe-oficios/i000041-2026-7T0000.pdf)
- **Informe de 2018.** El Informe N.° 028-2018-SUNAT/7T0000 ya concluía que la exoneración "se encuentra vigente y es aplicable a los contribuyentes ubicados en dicha zona". Menciona además la exoneración del IGV e ISC al petróleo, gas natural y derivados para Loreto, Ucayali y **Madre de Dios**, y el crédito fiscal especial (50% para Madre de Dios) — [Perucontable (5 de abril de 2018)](https://www.perucontable.com/tributaria/sunat-ratifica-que-la-exoneracion-del-igv-para-contribuyentes-ubicados-en-la-amazonia-se-encuentra-vigente-y-aplicable/); [Informe 028-2018](https://www.sunat.gob.pe/legislacion/oficios/2018/informe-oficios/i028-2018-7T0000.pdf)
- **Leyendas del Catálogo 52:**
  - 2001 "BIENES TRANSFERIDOS EN LA AMAZONÍA REGIÓN SELVA PARA SER CONSUMIDOS EN LA MISMA"
  - 2002 "SERVICIOS PRESTADOS EN LA AMAZONÍA REGIÓN SELVA PARA SER CONSUMIDOS EN LA MISMA"
  - 2003 "CONTRATOS DE CONSTRUCCIÓN EJECUTADOS EN LA AMAZONÍA REGIÓN SELVA"

  — [SUNAT, Anexo N.° 8 (2017), Catálogo 52](https://www.sunat.gob.pe/legislacion/superin/2017/anexoE-245-2017.pdf)
- **Código de afectación:** 20 "Exonerado – Operación Onerosa" (Catálogo 07), con tributo 9997 "Exonerado" (VAT, EXO) del Catálogo 05 — [Anexo N.° 8 (2017)](https://www.sunat.gob.pe/legislacion/superin/2017/anexoE-245-2017.pdf); [Anexo VI RS 150-2019](https://www.sunat.gob.pe/legislacion/superin/2019/anexos-150-2019.pdf)
- **Cambios de 2026 a la Ley 27037:** un boletín tributario de abril de 2026 reporta una ley que amplía el ámbito amazónico a las provincias de Cutervo, Jaén y San Ignacio (Cajamarca) y ajusta la exoneración del Impuesto a la Renta agraria. No es una prórroga ni un recorte del IGV — [Cámara de Lima, Boletín Tributario abril 2026](https://www.camaralima.org.pe/wp-content/uploads/2026/06/BOLETIN-TRIBUTARIO-ABRIL.pdf) (vía resumen de búsqueda). Otra ley incluyó en la exoneración del IGV a las empresas de distribución eléctrica de Madre de Dios y otras zonas — [Andina](https://andina.pe/agencia/noticia-publican-ley-exonera-del-igv-a-empresas-energia-electrica-diversas-regiones-989793.aspx) (fecha de la nota no confirmada)
- **Contradicción:** un artículo de Enfoque Derecho, de más de un año de antigüedad, afirma que "únicamente se encuentra vigente la exoneración del IGV aplicable a importación de bienes" de las partidas 84, 85 y 87. Esto contradice el Informe SUNAT de junio de 2026, que trata el numeral 13.1 como vigente. Probablemente se refiere a otro departamento o tramo (San Martín o Loreto tuvieron regímenes sustitutorios) — [Enfoque Derecho](https://enfoquederecho.com/el-regimen-tributario-de-la-amazonia/)
- **ICBPER en la Amazonía.** El Tribunal Fiscal (RTF N.° 02017-11-2026, según la fuente) resolvió que una empresa exonerada del IGV por la Ley 27037 "mantenía la obligación de percibir y pagar el Impuesto al Consumo de las Bolsas de Plástico" — [B&B Consultores](https://bybconsultores.pe/regimen-de-amazonia/amazonia-icbper-obligacion-percepcion-bolsas-plastico/) (secundaria; la numeración de la RTF parece inusual)

### Inferences
- **Configuración del POS en Puerto Maldonado:** un parámetro a nivel de empresa ("Beneficio Amazonía activo") y un tipo de afectación por defecto 20 para bienes vendidos en el local. Cada comprobante lleva la leyenda 2001 (y 2002 si hay servicios, p. ej. corte de vidrio o instalación). El tipo de operación sigue siendo 0101 "Venta interna" (Catálogo 51).
- **Ventas para consumo fuera de la Amazonía** (p. ej. despacho a Cusco o Puno): son gravadas (afectación 10, IGV 18%). Conviene una opción por comprobante para "venta gravada".
- **Ítems que no son simples bienes de consumo:**
  - Combustibles: régimen propio de exoneración IGV/ISC en Madre de Dios.
  - Bienes con ISC (licores, cigarrillos, gaseosas, etc.): la exoneración del IGV de la Ley 27037 no exonera el ISC. El ISC (2000) se calcula si el vendedor es productor o importador; normalmente la bodega no lo es. No verificado en esta sesión.
- **Requisitos del negocio:** si el negocio no cumple los requisitos de "empresa ubicada en la Amazonía", debe facturar con afectación 10 al 18%. El POS no debe asumir la exoneración sin que el usuario la configure.
- **Comunicación a SUNAT:** el Reglamento exige comunicar el acogimiento "bajo la forma y condiciones que establezca la SUNAT" (declaración jurada anual). Es una obligación del contribuyente, no del POS.

### Gaps
- No se encontró la fuente primaria que confirme si la Ley 27037 tiene una fecha de término general (algunas fuentes hablan de 50 años, hasta 2048; no verificado). Tampoco se encontraron normas de 2025–2026 que recorten la exoneración del IGV de ventas internas en Madre de Dios; la ausencia de resultados no prueba que no existan.
- No se verificó el tratamiento del ISC en ventas minoristas de la Amazonía ni la lista vigente de bienes excluidos.
- No se descargó el texto de la RTF 02017-11-2026 sobre ICBPER.

## 6. ICBPER (impuesto al consumo de bolsas de plástico)

### Takeaway
Desde 2023 el ICBPER es **S/ 0.50 por bolsa** (Ley 30884; cronograma 0.10 en 2019, 0.20 en 2020, 0.30 en 2021, 0.40 en 2022 y 0.50 desde 2023 en adelante). No se encontró ningún cambio para 2026. Se informa con el tributo **7152** (código internacional OTH, nombre ICBPER) a nivel de ítem, con cantidad de bolsas y tasa por unidad, y a nivel de totales como "Sumatoria del ICBPER", que se suma al total de tributos e importe total.

### Cited Findings
- **Monto:** "S/ 0.50 por cada bolsa plástica en el 2023 hacia adelante" (Ley 30884, en vigor desde agosto de 2019) — [Noticiero Contable](https://noticierocontable.com/impuesto-al-consumo-de-bolsas-de-plastico/) (secundaria). El ejemplo de Greenter usa 0.20 (tabla de 2020) — [Greenter](https://greenter.dev/examples/icbper/)
- **Contradicción:** Peru Retail afirma que el impuesto "aumentaría progresivamente en 10 céntimos por cada año" hasta S/ 1 en 2028. Ese dato es incorrecto según el cronograma de la Ley 30884 citado por otras fuentes — [Peru Retail](https://www.peru-retail.com/?p=179901)
- **Catálogo 05:** "7152 Impuesto al Consumo de las bolsas de plástico OTH ICBPER" — [Anexo VI RS 150-2019](https://www.sunat.gob.pe/legislacion/superin/2019/anexos-150-2019.pdf)
- **XML por ítem (factura UBL 2.1):**
  - `/Invoice/cac:InvoiceLine/cac:TaxTotal/cac:TaxSubtotal/cbc:TaxAmount`: monto del ICBPER de la línea.
  - `.../cac:TaxSubtotal/cbc:BaseUnitMeasure`: cantidad de bolsas de plástico, con `@unitCode` del Catálogo 03.
  - `.../cac:TaxCategory/cbc:PerUnitAmount`: tasa del ICBPER, con `@currencyID`.
  - `.../cac:TaxScheme/cbc:ID` = código del tributo (Catálogo 05), con `schemeName="Codigo de tributos"`, `schemeAgencyName="PE:SUNAT"` y `schemeURI="urn:pe:gob:sunat:cpe:see:gem:catalogos:catalogo05"`.
  - `cbc:Name` = ICBPER y `cbc:TaxTypeCode` = OTH.

  — [Anexo RS 150-2019](https://www.sunat.gob.pe/legislacion/superin/2019/anexos-150-2019.pdf)
- **Totales.** Campo 40-A "Sumatoria del ICBPER", "Solo de corresponder. En la representación impresa se podrá consignar 'ICBPER'". El "Monto total de tributos" incluye la sumatoria del ICBPER. La misma estructura aplica a boleta, notas y resumen diario ("Total del ICBPER") — [Anexo RS 150-2019](https://www.sunat.gob.pe/legislacion/superin/2019/anexos-150-2019.pdf)
- **Ejemplo práctico:** línea "bolsa" con cantidad 4, valor unitario 0.05, IGV 0.04 e ICBPER 4 × 0.20 = 0.80; total de impuestos de la línea 0.84; en el documento, ICBPER 0.80 sumado a los impuestos totales — [Greenter](https://greenter.dev/examples/icbper/)
- Hay casos exceptuados, como bolsas necesarias por razones de limpieza, higiene o salud — [Actualidad Empresarial](https://actualidadempresarial.pe/tips/que-casos-estan-exceptuados-del-impuesto-al-consumo-de-las-bolsas-de-plastico-icbper/ceac9161-0b59-44d0-8f5f-b15879011059/1) (secundaria)

### Inferences
- **En el POS:**
  - Producto "BOLSA PLÁSTICA" con unidad NIU y precio propio, que puede ser 0 si se entrega sin cobrar el valor; en ese caso puede ir como operación gratuita, pero el ICBPER sí se cobra.
  - Flag `afecto_icbper` y ICBPER de línea = cantidad × 0.50, que se suma al total cobrado.
  - En Puerto Maldonado, la bolsa vendida lleva afectación 20 (exonerada de IGV) y además ICBPER 7152.
- La tasa debe ser un parámetro configurable por año, no un valor fijo en el código.

### Gaps
- No se obtuvo una fuente primaria (El Peruano o SUNAT) que confirme expresamente el monto de S/ 0.50 para 2026. Las fuentes secundarias y el cronograma de la ley lo indican, y no se halló ninguna norma que lo modifique.
- No se verificó qué códigos del Catálogo 07 se aceptan junto con el ICBPER cuando la bolsa es gratuita.

## 7. Unidades de medida (Catálogo 03)

### Takeaway
El Catálogo 03 no es una lista propia de SUNAT: remite a la **UN/ECE Recommendation 20 (Rev. 4)**, por lo que se aceptan sus códigos. En retail se usan sobre todo NIU (unidad), ZZ (servicio o unidad definida por el usuario), KGM, MTR, LTR, GLL, BX, DZN, PK, SET, MTK y MTQ.

### Cited Findings
- "Catálogo No. 03: Códigos de Tipo de Unidad de Medida Comercial — Campo @UnitCode — Catálogo UN/ECE Recommendation 20 Revision 4 – Codes for Units of Measure Used in International Trade" — [SUNAT, Anexo N.° 8 (2017)](https://www.sunat.gob.pe/legislacion/superin/2017/anexoE-245-2017.pdf)
- Las especificaciones de 2026 siguen remitiendo al catálogo N.° 3 del Anexo N.° 8 para la unidad de medida, y advierten que "en el catálogo las medidas pueden…" (nota sobre el uso de unidades) — [Anexo RS 000049-2026](https://www.sunat.gob.pe/legislacion/superin/2026/anexo-000049-2026.pdf)
- La cantidad de bolsas del ICBPER también lleva `@unitCode` del Catálogo 03 — [Anexo RS 150-2019](https://www.sunat.gob.pe/legislacion/superin/2019/anexos-150-2019.pdf)

### Inferences
- **Mapa sugerido para el POS** (códigos estándar UN/ECE Rec 20):

  | Unidad | Código |
  |---|---|
  | Unidad / pieza | NIU |
  | Servicio | ZZ |
  | Kilogramo | KGM |
  | Gramo | GRM |
  | Metro | MTR |
  | Metro cuadrado | MTK |
  | Metro cúbico | MTQ |
  | Litro | LTR |
  | Galón (EE. UU.) | GLL |
  | Caja | BX |
  | Docena | DZN |
  | Paquete | PK |
  | Juego | SET |
  | Par | PR |
  | Rollo | RO |
  | Bolsa | BG |
  | Saco | SA |
  | Millar | MIL |
  | Pie | FOT |
  | Pulgada | INH |
  | Plancha / hoja | ST |

  Validar contra la lista del OSE, porque algunos OSE solo aceptan un subconjunto.
- Las unidades internas del inventario (p. ej. "bolsa de cemento de 42.5 kg") deben mapearse a un código UN/ECE (BG o NIU) y no enviarse como texto libre.

### Gaps
- No se obtuvo la tabla publicada por SUNAT con el subconjunto de códigos de la Rec. 20 que valida (cpe.sunat.gob.pe devolvió 403). Los códigos del mapa son los estándar de UN/ECE y se infieren de la remisión normativa. No se verificó cuáles rechaza el validador.

## 8. Códigos de producto (Catálogo 25 / UNSPSC y GTIN)

### Takeaway
El código de producto SUNAT (Catálogo 25, basado en UNSPSC) **no es requisito mínimo** de la factura ni de la boleta electrónica según la página informativa de SUNAT. El **GTIN/EAN** puede usarse en su lugar. Hay una fuente oficial de 2023 que lo califica de "obligatorio para todos", probablemente referida a otro documento; ese punto debe verificarse.

### Cited Findings
- **Página de SUNAT:** según el resumen de búsqueda, indica que el campo "no tiene la calidad de requisito mínimo en los comprobantes de pago (Factura Electrónica y Boleta de Venta Electrónica)" — [cpe.sunat.gob.pe – Código de producto](https://cpe.sunat.gob.pe/informacion_general/codigoproducto) (la página devolvió 403 al descargarla; dato tomado del resumen de búsqueda)
- **GTIN.** Los anexos de SUNAT indican: "Podrá utilizarse el código GTIN en lugar del Código de producto SUNAT" (código de producto GTIN, Global Trade Item Number) — [Anexo I RS 114-2019](https://ww3.sunat.gob.pe/legislacion/superin/2019/anexoI-114-2019.pdf) (vía resumen de búsqueda)
- **Contradicción:** un anexo de 2023 señala que el campo "es de llenado obligatorio y aplica para todos los contribuyentes" — [Anexo RS 000237-2023](https://ww3.sunat.gob.pe/legislacion/superin/2023/anexo-000237-2023.pdf) (vía resumen de búsqueda; no se verificó a qué documento o campo se refiere)
- Un blog del sector indica que el código no era obligatorio, pero que SUNAT podría cambiarlo — [misha.pe](https://misha.pe/?p=49943) (secundaria, antigua)

### Inferences
- **Producto en el POS:**
  - Código interno (SKU), siempre (`cbc:SellersItemIdentification/cbc:ID`).
  - Código de barras EAN-13/GTIN opcional (`cac:StandardItemIdentification/cbc:ID` con `schemeID` GTIN13/GTIN8/GTIN14).
  - Código UNSPSC opcional (`cac:CommodityClassification/cbc:ItemClassificationCode`).
- Para bodega o ferretería conviene enviar el SKU y, cuando exista, el GTIN. El UNSPSC puede dejarse configurable.

### Gaps
- No se pudo confirmar el contenido de la RS 000237-2023 ni a qué documento aplica la obligatoriedad (posiblemente la guía de remisión, la liquidación de compra o algún contribuyente específico). Se recomienda leer ese anexo.

## 9. Notas de crédito (Catálogo 09) y cómo anular una venta: nota de crédito, comunicación de baja o resumen diario

### Takeaway
- **Factura con CDR aceptado y ya entregada:** para anularla o corregirla se emite una nota de crédito (01 anulación, 06 devolución total, 07 devolución por ítem, 13 ajuste de forma de pago, etc.).
- **Factura no entregada al cliente:** puede darse de baja con la **comunicación de baja** hasta el 7.° día calendario.
- **Boleta no entregada:** se anula en el **resumen diario** con estado "anulado", hasta el 7.° día calendario.

Cada nota de crédito modifica un solo comprobante.

### Cited Findings
- **Catálogo 09 (`cbc:ResponseCode`), versión de 2017:**
  - 01 Anulación de la operación
  - 02 Anulación por error en el RUC
  - 03 Corrección por error en la descripción
  - 04 Descuento global
  - 05 Descuento por ítem
  - 06 Devolución total
  - 07 Devolución por ítem
  - 08 Bonificación
  - 09 Disminución en el valor
  - 10 Otros conceptos

  — [SUNAT, Anexo N.° 8 (2017)](https://www.sunat.gob.pe/legislacion/superin/2017/anexoE-245-2017.pdf)
- **Código 13** (añadido en 2020): "se utiliza para modificar la información rubro Datos adicionales - Forma de pago al crédito". Los códigos '02' y '03' no pueden usarse para modificar ciertos documentos (numeral 24.1 de la RS 097-2012 y 28.2.2 de la RS 117-2017) — [Anexo II RS 193-2020](https://www.sunat.gob.pe/legislacion/superin/2020/anexo2-193-2020.pdf). **Contradicción:** Trámites Perú describe el 13 como "Ajuste por crédito fiscal (operaciones de exportación)", lo que contradice la fuente oficial — [Trámites Perú](https://tramitesperu.com/sunat/notas-credito-debito-electronicas/)
- **Quién puede recibir una nota de crédito.** Se emite "únicamente respecto de la factura electrónica... que cuente con la CDR respectiva con estado de aceptada o la boleta de venta electrónica, que hayan sido otorgadas al mismo adquirente o usuario con anterioridad" (art. 22.1 RS 097-2012) — [RS 000048-2026](https://www.sunat.gob.pe/legislacion/superin/2026/000048-2026.pdf)
- **Notas de crédito excepcionales.** Pueden usarse para (a) anular un comprobante emitido a un sujeto distinto del adquirente (el comprobante "se tiene por no emitido ni otorgado" y su correlativo no puede reasignarse), (b) corregir una descripción y (c) corregir la forma de pago al crédito. Deben emitirse "hasta el décimo (10) día hábil del mes siguiente" de emitido el comprobante — [RS 193-2020/SUNAT](https://www.sunat.gob.pe/legislacion/superin/2020/193-2020.pdf)
- **Comunicación de baja (factura y notas vinculadas).** Se envía "a más tardar hasta el sétimo día calendario contado a partir del día calendario siguiente al de la generación del documento que se da de baja". Una comunicación puede incluir varios documentos "siempre que todos hayan sido generados en un mismo día". Para SEE-OSE la regla es el art. 17.2 b) de la RS 117-2017 — [RS 000048-2026, arts. 9 y 11](https://www.sunat.gob.pe/legislacion/superin/2026/000048-2026.pdf)
- **Baja de boletas.** "Para comunicar la baja de numeración de la boleta de venta electrónica o de la nota electrónica vinculada a aquella no otorgada, el emisor electrónico debe incluir la información del documento cuya baja comunica en el formato digital de un resumen diario correspondiente al día de emisión... como máximo, hasta el sétimo día calendario... Se debe indicar... el estado 'anulado'" (art. 17.4 RS 117-2017) — [RS 000048-2026](https://www.sunat.gob.pe/legislacion/superin/2026/000048-2026.pdf)
- **En el resumen de comprobantes impresos,** solo se puede registrar un comprobante con estado "0" (anulado) o "2" (modificado) si antes se informó como "1" (original) — [Anexo I RS 000049-2026](https://www.sunat.gob.pe/legislacion/superin/2026/anexo-000049-2026.pdf)

### Inferences
- **Flujo de anulación en el POS:**
  1. Error detectado antes de entregar el comprobante y dentro de 7 días: comunicación de baja (factura) o resumen diario con estado anulado (boleta).
  2. Comprobante ya entregado o venta revertida (devolución de mercadería): nota de crédito 07 (por ítem) o 06/01 (total), con la misma serie F/B. Reingresar stock solo en devoluciones físicas.
  3. Factura emitida a un RUC equivocado: nota de crédito 01, o la nota excepcional "anular emitido a sujeto distinto", dentro del 10.° día hábil del mes siguiente. Luego emitir una nueva factura al cliente correcto.
  4. Cambio en cuotas o fechas de un crédito: nota de crédito 13 (montos en cero o según la guía).
- **Descuento posterior a la venta** (pronto pago, rebaja): nota de crédito 04 (global) o 05 (por ítem). **Mercadería de bonificación posterior:** código 08.
- La nota de crédito hereda la afectación (10/20/30) e ICBPER del comprobante original. Si el original es exonerado por Amazonía, la nota también lleva afectación 20.

### Gaps
- No se obtuvo la versión vigente del Catálogo 09 con las descripciones exactas de los códigos 11 (ajustes de exportación), 12 (ajustes IVAP) y 13. El código 13 está confirmado por su uso oficial.
- No se verificó el plazo máximo general para emitir notas de crédito por devoluciones (en general no hay plazo, salvo las excepcionales) ni las reglas de nota de débito (Catálogo 10).

## 10. Descuentos (por ítem o global) y efecto en la base imponible (Catálogo 53)

### Takeaway
Los descuentos se informan con `cac:AllowanceCharge` (`ChargeIndicator=false`) y un código del Catálogo 53. La versión de 2017 descargada solo trae 00 "Otros descuentos" y los cargos 50–55. La versión vigente distingue entre descuentos que afectan la base imponible del IGV y los que no, por ítem y globales. Esto no se pudo verificar con fuente primaria en esta sesión.

### Cited Findings
- **Catálogo 53 (versión 2017):**
  - 00 Otros descuentos
  - 50 Otros cargos
  - 51 Percepción venta interna
  - 52 Percepción a la adquisición de combustible
  - 53 Percepción realizada al agente de percepción con tasa especial
  - 54 Otros cargos relacionados al servicio
  - 55 Otros cargos no relacionados al servicio

  — [SUNAT, Anexo N.° 8 (2017)](https://www.sunat.gob.pe/legislacion/superin/2017/anexoE-245-2017.pdf)
- El Catálogo 53 ("Códigos de cargos o descuentos") se usa en el campo de cargo o descuento por ítem — [Anexo E RS 245-2017](https://www.sunat.gob.pe/legislacion/superin/2017/anexoE-245-2017.pdf)
- **Descuentos después de emitido el comprobante:** las notas de crédito 04 "Descuento global" y 05 "Descuento por ítem" (Catálogo 09) — [Anexo N.° 8 (2017)](https://www.sunat.gob.pe/legislacion/superin/2017/anexoE-245-2017.pdf)

### Inferences
- **Regla práctica para el POS** (pendiente de confirmar con la guía vigente):
  - Descuento comercial en caja, que reduce el precio: descuento por ítem que **sí afecta** la base imponible (código 00 en la versión vigente) o, más simple, rebajar directamente el precio unitario.
  - Descuento global al final del ticket: código 02 (afecta la base). El IGV se recalcula sobre la base neta.
  - Los descuentos que no afectan la base (01 por ítem, 03 global) son para casos financieros o de cortesía, cuando el IGV se calcula sobre el valor sin descuento.
  - Los anticipos usan los códigos 04–06 de la versión vigente.
- Para una bodega, lo más robusto es aplicar el descuento **dentro del precio unitario de la línea** y evitar los descuentos globales, porque estos complican el reparto proporcional entre ítems gravados, exonerados e inafectos.

### Gaps
- **Pendiente principal:** obtener el Catálogo 53 vigente (la lista UBL 2.1 posterior a 2017, con códigos 00/01/02/03/04/05/06 y cargos 45–62). cpe.sunat.gob.pe no fue accesible y las búsquedas solo devolvieron la versión de 2017.

## 11. Detracciones, retenciones y percepciones que pueden afectar a una bodega o ferretería

### Takeaway
- **Detracción:** la ferretería no es sujeto directo en la venta de bienes comunes. Puede alcanzarle si vende **arena y piedra** (código 009) o presta servicios (p. ej. mantenimiento y reparación de bienes muebles, 020) a empresas. Requiere la leyenda 2006 y no se descuenta del total, pero sí del monto neto pendiente.
- **Retención:** si el cliente es agente de retención, retiene 3% del IGV. Con el beneficio Amazonía (operación exonerada) no habría IGV que retener.
- **Percepción:** la bodega o ferretería normalmente la **soporta** como compradora frente a proveedores designados. El nuevo esquema de 2026 (DS 104-2026-EF) se refiere a importaciones.

### Cited Findings
- **Catálogo 54 (bienes y servicios sujetos a detracción), versión 2017.** Incluye 009 Arena y piedra; 010 Residuos, subproductos, desechos, recortes y desperdicios; 019 Arrendamiento de bienes muebles; 020 Mantenimiento y reparación de bienes muebles; 022 Otros servicios empresariales; 025 Fabricación de bienes por encargo; 030 Contratos de construcción; 035 Bienes exonerados del IGV — [SUNAT, Anexo N.° 8 (2017)](https://www.sunat.gob.pe/legislacion/superin/2017/anexoE-245-2017.pdf)
- **Leyendas y tipos de operación.** Catálogo 52, código 2006: "Operación sujeta a detracción". Catálogo 51: 0101 Venta interna; 0104 Venta interna – Anticipos; 0105 Venta itinerante; 0108 Factura – Comprobante de percepción — [Anexo N.° 8 (2017)](https://www.sunat.gob.pe/legislacion/superin/2017/anexoE-245-2017.pdf)
- **Monto neto pendiente.** Excluye "las retenciones del IGV, el monto del depósito [detracción]... y otras deducciones" — [RS 193-2020/SUNAT](https://www.sunat.gob.pe/legislacion/superin/2020/193-2020.pdf)
- **Percepciones (2026).** El DS N.° 104-2026-EF aprueba nuevas reglas de cálculo de la percepción del IGV a la **importación** de "mercancías sensibles al fraude": el mayor entre un porcentaje del valor y un monto fijo por unidad según subpartida. No aborda la venta interna de bodegas — [El Peruano, 23 de junio de 2026](https://www.elperuano.pe/noticia/298530-nuevo-esquema-de-percepcion-del-igv)
- **Códigos de cargo de percepción** en el Catálogo 53 (2017): 51 venta interna, 52 combustible, 53 tasa especial — [Anexo N.° 8 (2017)](https://www.sunat.gob.pe/legislacion/superin/2017/anexoE-245-2017.pdf)

### Inferences
- **Detracción:** el umbral general de S/ 700 para que aplique es conocimiento común, no verificado en esta sesión. El POS debería permitir, en facturas a empresas por servicios del Anexo 3 o bienes del Anexo 2 (arena, piedra), marcar la operación como sujeta a detracción. Eso implica:
  - tipo de operación 1001 (en el Catálogo 51 vigente, no verificado);
  - leyenda 2006;
  - código del bien o servicio, porcentaje, monto y cuenta del Banco de la Nación.
- **Retención:** en ventas gravadas a crédito a un agente de retención, el POS resta el 3% de retención del monto neto pendiente de pago.
- **Percepción:** solo actúan como agentes de percepción los proveedores designados. Una ferretería pequeña difícilmente lo será. Debe registrar en compras las percepciones que le cobren (no es un tema del XML de venta).

### Gaps
- No se verificaron para 2026 el umbral de detracción (S/ 700), los porcentajes vigentes ni la lista vigente del Apéndice 1 de la Ley 29173 (bienes sujetos a percepción en venta interna).
- No se verificaron los códigos de tipo de operación 1001–1004 del Catálogo 51 vigente.

## 12. Nuevo RUS: comprobantes permitidos y obligaciones electrónicas en 2026

### Takeaway
El contribuyente del **Nuevo RUS no puede emitir facturas**. Solo emite boletas de venta y tickets (sin derecho a crédito fiscal), y a 2026 **no está obligado** a la emisión electrónica: puede seguir con boletas impresas o tickets de máquina registradora, u optar por la boleta electrónica. Desde el 1 de junio de 2026 (RS 000075-2026/SUNAT), quien **sale** del Nuevo RUS pasa a ser emisor electrónico desde el primer día del mes siguiente. Los nuevos inscritos en el Régimen MYPE, el Especial o el General son emisores electrónicos desde el mismo día de su inscripción en el RUC.

### Cited Findings
- La redacción vigente del art. 4.1 b) de la RS 300-2014 (modificada) indica: "Los sujetos que pertenecen al Nuevo Régimen Único Simplificado creado por el Decreto Legislativo N.° 937... pueden emitir los comprobantes de pago, las notas de débito y/o las notas de crédito en formato impreso o importado por imprenta autorizada y/o los tickets o cintas de máquinas registradoras" — [RS 000048-2026, art. 8.2](https://www.sunat.gob.pe/legislacion/superin/2026/000048-2026.pdf)
- **RS N.° 000075-2026/SUNAT (vigente desde el 1 de junio de 2026):**
  - Los nuevos inscritos en el RMT, el RER o el Régimen General son emisores electrónicos (factura, boleta y notas) "desde el mismo día de su inscripción en el Registro Único de Contribuyentes". Antes, desde el primer día del tercer mes.
  - Quienes salen del Nuevo RUS lo son "desde el primer día calendario del mes siguiente a aquel en el que dejen de figurar en el RUC como afectos al Nuevo RUS" (facturas, boletas, tickets POS y notas).
  - Uso del SIRE desde el mismo período.
  - Quienes no tenían aún la designación la adquieren automáticamente el 1 de junio de 2026.

  — [B&B Consultores](https://bybconsultores.pe/comprobantes-de-pago/sunat-obligacion-facturas-electronicas-sire-2026/); [Gestión](https://gestion.pe/economia/sunat-nuevos-contribuyentes-tendran-emision-electronica-obligatoria-desde-el-primer-dia-noticia/)
- **NRUS sigue exceptuado.** "Los contribuyentes acogidos al Nuevo RUS no están comprendidos en esa obligación"; la RS 000075-2026 no los incorporó y, "a octubre de 2026 sigue exceptuado" — [Quantum Consultores](https://quantumconsultores.com/boleta-o-factura-que-comprobante-debe-emitir-mi-negocio/). "Puedes usar boletas impresas o tickets, pero nunca facturas", u optar por la boleta electrónica — [Getaluvi](https://getaluvi.com/guias/nuevo-rus-facturacion-electronica/)
- **Contradicción:** Acepta afirma que en el NRUS "la boleta electrónica es la única opción" y que "todos los del NRUS deben emitir" electrónicamente. Esto contradice la RS 300-2014 modificada y las demás fuentes — [Acepta](https://acepta.com/pe/blog/que-es-una-boleta-electronica/)

### Inferences
- **POS en modo "Nuevo RUS":**
  - Deshabilitar la factura.
  - Permitir la boleta electrónica (opcional) y/o la impresión de boletas preimpresas o tickets.
  - Si emite boletas electrónicas, se aplican las mismas reglas: serie B, umbral de S/ 700, resumen diario o envío, ICBPER y Amazonía (el NRUS ubicado en la Amazonía también puede vender exonerado si cumple los requisitos; no verificado específicamente).
  - Debe permitir cambiar de régimen. Al salir del NRUS, el emisor debe facturar electrónicamente desde el mes siguiente, por lo que conviene que el POS pueda "activar" facturas sin reinstalar.
- **Regímenes generales:** un negocio nuevo de Puerto Maldonado que se inscriba desde junio de 2026 en RMT, RER o RG debe emitir electrónicamente desde el primer día. El POS debe estar conectado a OSE, PSE o SEE-Del contribuyente desde el arranque.

### Gaps
- No se leyó el texto primario de la RS 000075-2026/SUNAT (solo fuentes secundarias y prensa).
- No se verificó si el NRUS que opta por emitir de forma electrónica pierde la posibilidad de volver a los comprobantes impresos.
