# Normativa y requisitos para emitir comprobantes de pago electrónicos (CPE) ante SUNAT: situación a diciembre de 2026

> Alcance: lo que una pequeña empresa peruana necesita tener y hacer para emitir facturas, boletas, notas de crédito y notas de débito electrónicas desde su propio software de punto de venta (POS), y los cambios de 2024 a 2026.
> Fecha de corte: 1 de diciembre de 2026.
> Nota sobre las fuentes: el portal cpe.sunat.gob.pe bloqueó la descarga directa (HTTP 403). Su contenido solo se conoce por los fragmentos que devolvió el buscador; esas citas se señalan como "fragmento de búsqueda". Los textos de las Resoluciones de Superintendencia (RS) de 2018, 2020, 2023 y 2026 se leyeron completos a partir de los PDF oficiales de sunat.gob.pe.

## 1. Sistemas de emisión (SEE) existentes y su vigencia en 2026

### Takeaway
En 2026 el Sistema de Emisión Electrónica (SEE, creado por la RS 300-2014/SUNAT) sigue formado por cuatro sistemas: SEE-SOL (portal y app de SUNAT), SEE-Del contribuyente (software propio que envía directamente a SUNAT), SEE-Facturador SUNAT (SFS) y SEE-OSE. Hay además sistemas sectoriales, como el SEE-Empresas Supervisadas. Ninguna norma revisada de 2026 deroga el SFS ni el SEE-Del contribuyente; al contrario, las RS de 2026 los siguen regulando. Para un POS propio, los caminos posibles son SEE-Del contribuyente (envío directo a SUNAT) o SEE-OSE.

### Cited Findings
- La RS 000075-2026/SUNAT (29 de abril de 2026) dice en su parte considerativa: "la Resolución de Superintendencia N.° 300-2014/SUNAT crea el Sistema de Emisión Electrónica (SEE) compuesto, entre otros, por el SEE-SOL, el SEE-Del contribuyente, el SEE-Facturador SUNAT (SFS) y el SEE-Operador de Servicios Electrónicos (OSE), regulados por las Resoluciones de Superintendencia N.os 188-2010/SUNAT, 097-2012/SUNAT, 182-2016/SUNAT y 117-2017/SUNAT, respectivamente" — [RS 000075-2026/SUNAT (PDF oficial)](https://www.sunat.gob.pe/legislacion/superin/2026/000075-2026.pdf)
- Normas base de cada sistema: SEE-SOL, RS 188-2010; SEE-Del contribuyente, RS 097-2012; SFS, RS 182-2016; SEE-OSE, RS 117-2017. Todas están vigentes y se citan como marco en 2026 — [RS 000075-2026/SUNAT](https://www.sunat.gob.pe/legislacion/superin/2026/000075-2026.pdf)
- La RS 000048-2026/SUNAT (26 de marzo de 2026) modifica en su artículo 10 las reglas del SFS (comunicación de baja "a través de la aplicación SFS"), así como la RS 097-2012 (SEE-Del contribuyente), la RS 117-2017 (SEE-OSE) y la RS 206-2019 (SEE-Empresas Supervisadas). Esto confirma que el SFS sigue regulado como sistema activo — [RS 000048-2026/SUNAT (PDF oficial)](https://www.sunat.gob.pe/legislacion/superin/2026/000048-2026.pdf)
- La RS 000048-2026 explica que, para los documentos que regula, "los sistemas de emisión electrónica idóneos, para ambos casos, [son] el SEE-Del Contribuyente y el SEE-OSE, debido a que se adaptan a la operatividad de los sujetos que emiten los mencionados documentos". Es decir, son los sistemas pensados para emitir desde software propio — [RS 000048-2026/SUNAT](https://www.sunat.gob.pe/legislacion/superin/2026/000048-2026.pdf)
- La app "Emprender SUNAT" (Google Play) es una "aplicación desarrollada especialmente para micro y pequeños emprendedores (MYPE)". Según blogs de 2026, permite emitir facturas, boletas y notas por el canal SEE-SOL desde el móvil — [Google Play: Emprender SUNAT](https://play.google.com/store/apps/details?id=pe.gob.sunat.contribuyente.servicio.movil.android.emprender&hl=en_US)
- Varias guías de 2026, todas secundarias, siguen describiendo el SFS como un programa gratuito de SUNAT que se instala en el equipo y requiere certificado digital. No encontré ninguna fuente que anuncie su retiro en 2026 — [Cómo emitir factura electrónica SUNAT 2026 (invyperu)](https://www.invyperu.com/blog/como-emitir-factura-electronica-sunat); [Facturación Electrónica SUNAT 2026 (aypdigital)](https://aypdigital.com/blog/facturacion-electronica-sunat-2026-guia-completa/)
- Funcionamiento general, según SUNAT:
  - En SEE-Del contribuyente y SEE-SFS, el emisor genera el XML (UBL), lo firma con su certificado y lo envía a SUNAT, que devuelve una CDR (Constancia de Recepción). La CDR puede ser "aceptada", "aceptada con observación" o "rechazada"; solo las dos primeras tienen validez tributaria.
  - Las boletas pueden informarse mediante Resumen Diario en lugar de enviar cada ejemplar.

  — [SUNAT Orientación: Operatividad](https://orientacion.sunat.gob.pe/3529-operatividad)

### Inferences
- Para un POS propio como InventaPro, las dos opciones técnicas son las mismas:
  - **SEE-Del contribuyente:** el software firma el XML y lo envía directamente a los servicios web de SUNAT.
  - **SEE-OSE:** el software firma el XML y lo envía a un OSE contratado, que valida y emite la CDR.
  - SEE-SOL, la app Emprender y el SFS son alternativas manuales o de escritorio de SUNAT, sin integración con el POS.
- El SFS y el SEE-SOL siguen siendo útiles como plan B (contingencia operativa) o para volúmenes muy bajos.

### Gaps
- No pude leer las páginas de cpe.sunat.gob.pe (HTTP 403), así que no confirmé si SUNAT publicó en 2025 o 2026 algún aviso de descontinuación, o de una nueva versión del SFS.
- No encontré ninguna norma ni página oficial que use la denominación "SEE-Programas de facturación de SUNAT". Puede ser un nombre comercial o informal del SFS o de la app.

## 2. OSE frente a PSE: ¿se puede enviar directo a SUNAT? ¿Quién está obligado a usar un OSE?

### Takeaway
- **OSE (Operador de Servicios Electrónicos):** está inscrito y homologado ante SUNAT. Hace la "comprobación material" de cada comprobante y emite la CDR en lugar de SUNAT (RS 117-2017).
- **PSE (Proveedor de Servicios Electrónicos):** está inscrito en un registro creado por la RS 199-2015. Es un tercero que realiza por cuenta del emisor tareas de la emisión (generar, firmar, enviar), pero no valida.
- **Envío directo:** una pequeña empresa que no sea Principal Contribuyente (PRICO) puede enviar directamente a SUNAT por SEE-Del contribuyente.
- **Obligación de usar OSE:** según fuentes secundarias, la tienen los PRICO con ingresos de 300 UIT o más en el año anterior (deben usar SEE-SOL y/o SEE-OSE desde el 1 de julio del año siguiente).

### Cited Findings
- **El OSE valida.** Si recibe los documentos fuera de plazo, "el OSE no puede realizar la comprobación material de las condiciones de emisión de esos documentos y, en consecuencia, lo que reciba no tendrá la calidad de factura electrónica, DAE ni nota electrónica" — [RS 000003-2023/SUNAT, art. 5, que modifica el art. 15.1 de la RS 117-2017](https://www.sunat.gob.pe/legislacion/superin/2023/000003-2023.pdf)
- **Requisitos del emisor que usa OSE:** "Cargar un certificado digital y un correo electrónico" y "Vincular o autorizar a 1 o más operadores de servicios electrónicos - OSE" en SUNAT Operaciones en Línea — [SUNAT CPE: SEE-OSE (fragmento de búsqueda)](https://cpe.sunat.gob.pe/informacion_general/operador_servicios_electronicos)
- **El OSE se acredita** ante SUNAT "previo proceso de inscripción y homologación" — [SUNAT CPE: OSE (fragmento de búsqueda)](https://cpe.sunat.gob.pe/aliados/ose); [RS 117-2017/SUNAT](https://www.sunat.gob.pe/legislacion/superin/2017/117-2017.pdf)
- **Qué es el PSE según SUNAT:** presta servicios al emisor electrónico "para la realización de alguna o todas las actividades inherentes a la modalidad de emisión electrónica de comprobantes de pago, en nombre del emisor" y "ofrecerá sus servicios utilizando su propio certificado digital para la firma de los comprobantes de pago electrónicos, y no el del contribuyente". El registro de PSE se dispone en la RS 199-2015/SUNAT — [SUNAT CPE: PSE (fragmento de búsqueda)](https://cpe.sunat.gob.pe/aliados/pse); [RS 199-2015/SUNAT](https://ww3.sunat.gob.pe/legislacion/superin/2015/199-2015.pdf)
- **Resumen práctico de la diferencia:** el PSE facilita la emisión y el OSE valida y autoriza los comprobantes — [Alegra (blog comercial)](https://blog.alegra.com/peru/ose-operador-de-servicios-electronicos/)
- **PRICO y OSE (fuente secundaria que cita la norma):** "Los emisores electrónicos que al 31 de diciembre de cada año tengan la calidad de principales contribuyentes (…) y cuyos ingresos anuales en el año anterior sean iguales o mayores a 300 UIT deberán utilizar el SEE-SOL y/o SEE-OSE para emitir sus comprobantes de pago electrónicos (…) desde el 1 de julio del año siguiente". Para 2025, eso afectó a quienes eran PRICO al 31/12/2024 con ingresos de 2023 de al menos 300 UIT, con obligación desde el 1/07/2025 — [Nubefact: PRICOS 2025](https://www.nubefact.com/blog/actualizaciones-sunat/pricos-2025-sunat-los-obliga-a-contratar-un-ose-desde-julio); [Bizlinks](https://bizlinks.com.pe/pricos-2025-nueva-obligacion/)
- **Envío directo permitido:** la RS 000003-2023 regula los plazos de envío "a la SUNAT o al Operador de Servicios Electrónicos (OSE), según corresponda", para facturas emitidas en el SEE-Del contribuyente, el SEE-SFS y el SEE-OSE. Esto confirma que el envío directo a SUNAT desde sistemas propios sigue existiendo — [RS 000003-2023/SUNAT](https://www.sunat.gob.pe/legislacion/superin/2023/000003-2023.pdf)

### Inferences
- Una MYPE que no es PRICO puede integrar su POS directamente con SUNAT (SEE-Del contribuyente) sin pagar un OSE. Si en el futuro la empresa pasa a ser PRICO con ingresos de 300 UIT o más, deberá migrar a OSE (o a SEE-SOL) desde el 1 de julio del año siguiente.
- Un PSE solo tiene sentido si se tercerizan la firma y el envío. En ese caso firma con su propio certificado, así que el emisor no necesitaría certificado propio. Si InventaPro firma y envía por sí mismo, no hace falta un PSE.

### Gaps
- No pude verificar en el texto oficial el número de la resolución que fija la regla PRICO + 300 UIT. Nubefact la atribuye a una "RS 044-2019", dato que no confirmé; también podría estar en las modificatorias de la RS 117-2017. Hay que verificarlo antes de citarlo como norma.
- No encontré la definición normativa completa del PSE (el texto de la RS 199-2015 no se descargó) ni el procedimiento exacto para "comunicar" o "autorizar" un PSE en SOL.

## 3. Homologación y pasos de registro para SEE-Del contribuyente

### Takeaway
La homologación para emitir desde sistemas propios (SEE-Del contribuyente) se eliminó con la RS 287-2017/SUNAT. Hoy los pasos son:
1. Tener la condición de emisor electrónico, por designación de SUNAT (la regla general desde el 1/06/2026) o por elección.
2. Registrar en SUNAT Operaciones en Línea (SOL) al menos un certificado digital vigente e indicar que se usará el SEE-Del contribuyente.
3. Si se usa OSE o PSE, vincularlo o autorizarlo en SOL.
4. Crear un usuario secundario SOL para los servicios web. Es práctica técnica habitual, pero su perfil exacto no pude verificarlo en fuente oficial.

### Cited Findings
- La RS 287-2017/SUNAT elimina el proceso de homologación para emitir comprobantes electrónicos desde el SEE-Del contribuyente ("eliminándose la homologación") — [RS 287-2017/SUNAT (PDF oficial)](https://www.sunat.gob.pe/legislacion/superin/2017/287-2017.pdf); [Noticiero Contable: Adiós al proceso de homologación](https://noticierocontable.com/adios-al-proceso-homologacion/)
- **Requisitos vigentes según fuentes secundarias:**
  - "registrar por lo menos un certificado digital vigente en el SEE a través de SUNAT [Operaciones en Línea]".
  - "Indicar en SUNAT Operaciones en Línea que utilizará el SEE – Del contribuyente".

  — [Lookuptax: SUNAT SEE e-invoicing](https://lookuptax.com/docs/einvoicing/sunat-see-einvoicing-peru); [Caballero Contadores: Sistemas de emisión (feb. 2025, PDF)](https://www.caballerocontadores.com/wp-content/uploads/2025/02/Sistemas-de-Emision-de-Comprobantes-de-Pago-Electronicos.pdf)
- **Contradicción:** un blog de proveedor (Alanube) sigue afirmando que el SEE-Contribuyente exige enviar documentos de prueba y pasar un proceso de certificación. Esto contradice la RS 287-2017; debe prevalecer la norma oficial — [Alanube](https://blog.alanube.co/peru/habilitacion-emisor-electronico-sunat/)
- **Emisor por elección:** la incorporación voluntaria se solicita con Clave SOL, y la condición se obtiene desde el día siguiente a la notificación que aprueba la solicitud. El emisor por elección puede seguir usando comprobantes impresos o tickets durante el plazo del numeral 2.2 del art. 2 de la RS 300-2014 — [Lookuptax](https://lookuptax.com/docs/einvoicing/sunat-see-einvoicing-peru); [RS 113-2018/SUNAT, art. 4.1 b)](https://www.sunat.gob.pe/legislacion/superin/2018/113-2018.pdf)
- **Emisor por designación (RS 000075-2026):** desde el 1/06/2026, los nuevos inscritos en el RUC que optan por el Régimen MYPE Tributario, el RER o el Régimen General son emisores electrónicos "desde el día de su inscripción en el RUC" — [RS 000075-2026/SUNAT, art. 3](https://www.sunat.gob.pe/legislacion/superin/2026/000075-2026.pdf)
- **Usuario secundario:** el manual del programador de SUNAT para SEE-Del contribuyente existe en el portal CPE, pero no pude leerlo — [SUNAT CPE: manual del programador (PDF)](https://cpe.sunat.gob.pe/sites/default/files/inline-files/manual_programador%20(1).pdf)

### Inferences
- Lista de pasos para InventaPro (inferida de las fuentes; conviene validarla con el manual del programador):
  1. RUC activo, en régimen MYPE, RER o General.
  2. Condición de emisor electrónico. Los nuevos RUC la tienen automáticamente desde la inscripción.
  3. Compra del certificado digital y registro en SOL ("Comprobantes de pago > SEE-Del contribuyente > Registro de certificado").
  4. Declaración en SOL de que se usará el SEE-Del contribuyente.
  5. Creación de un usuario secundario SOL con perfil para el envío de comprobantes electrónicos, cuyas credenciales (RUC + usuario + clave) usan los servicios web de envío.
  6. Pruebas en el entorno beta de SUNAT. Ya no hay homologación obligatoria.

### Gaps
- No pude verificar en fuente oficial cómo se llama hoy el perfil o la opción del usuario secundario necesaria para los servicios web, ni si en 2025 o 2026 cambió la autenticación (por ejemplo, la migración de servicios SOAP a API REST con token, que SUNAT ya aplica a la Guía de Remisión Electrónica). Hay que verificarlo en el manual del programador y en las guías de cpe.sunat.gob.pe.

## 4. Certificado digital: cuáles son válidos, su costo y el certificado gratuito de SUNAT

### Takeaway
Para SEE-Del contribuyente, SFS y SEE-OSE se necesita un certificado digital válido y vigente con clave privada de 2048 bits. SEE-SOL no lo exige, porque el comprobante se genera dentro de SUNAT. SUNAT puede entregar gratis un Certificado Digital Tributario (CDT) hasta el 31/12/2027, a quien no tenga uno vigente y no haya obtenido ya más de dos. En 2019 y 2020 el CDT gratuito se dirigía a MYPE con ventas de hasta 300 UIT; no pude confirmar si ese límite sigue vigente.

### Cited Findings
- Deben usar certificado digital los contribuyentes que emiten por el SEE-Del contribuyente, el SEE-Facturador y el SEE-OSE — [SUNAT CPE: certificado digital (fragmento de búsqueda)](https://cpe.sunat.gob.pe/certificado-digital)
- "El Certificado digital debe ser válido y vigente". Una página de SUNAT dice "2028 bits", que parece una errata; otra indica que los certificados "deben tener 2048 bits" — [SUNAT CPE: SEE-OSE (fragmento de búsqueda)](https://cpe.sunat.gob.pe/informacion_general/operador_servicios_electronicos)
- "Con la finalidad de mejorar el cumplimiento tributario, la SUNAT se encuentra autorizada hasta el 31 de diciembre del 2027, a facilitar la obtención del Certificado Digital Tributario en la emisión de comprobantes de pago electrónico". Requisitos: "No poseer un Certificado Digital Tributario vigente emitido" y "No haber obtenido más de dos Certificados Digitales Tributarios en virtud de la norma" — [SUNAT CPE: Certificado Digital Tributario (fragmento de búsqueda)](https://cpe.sunat.gob.pe/certificado-digital-tributario)
- Según los términos y condiciones de SUNAT, el CDT sirve para firmar documentos emitidos por el SEE-Del contribuyente, el SEE-Facturador y el SEE-OSE — [Términos y condiciones del CDT (PDF SUNAT)](https://ww1.sunat.gob.pe/cdt/terminos/terminos.pdf)
- Criterio histórico (2020): "Unas 140 mil MYPE con ventas iguales o menores a 300 UIT (S/ 1 260 000) podrán utilizar el CDT gratuito". Se solicita con Clave SOL — [Andina (2020)](https://andina.pe/ingles/noticia-sunat-unas-140000-mypes-pueden-usar-certificado-digital-tributario-gratuito-784718.aspx); [Andina: obtén tu CDT gratuito](https://andina.pe/agencia/noticia-mype-obten-tu-certificado-digital-tributario-gratuito-para-emitir-facturas-electronicas-881773.aspx); [El Peruano: amplían plazo del CDT gratuito](https://elperuano.pe/noticia/135043-amplian-plazo-para-que-las-mypes-obtengan-el-certificado-digital-tributario-gratuito)

### Inferences
- Una MYPE que emite desde su POS puede intentar obtener el CDT gratuito por SOL antes de comprar uno comercial. Si no califica, necesitará un certificado comercial en formato .pfx/.p12 con clave de 2048 bits.

### Gaps
- **Entidades válidas:** no verifiqué en fuente oficial de 2026 la regla exacta (si debe ser una entidad acreditada ante INDECOPI/IOFE o si se aceptan otros proveedores). Hay que confirmarlo en cpe.sunat.gob.pe/certificado-digital, que estaba bloqueada.
- **Precio:** no encontré ninguna fuente fiable con el precio actual de un certificado comercial. Como referencia de mercado no verificada, suele costar unos cientos de soles al año.
- **Límite de ingresos:** no confirmé si el CDT gratuito mantiene en 2026 el límite de ingresos (≤ 300 UIT) ni qué año de ingresos se toma como referencia.

## 5. Plazos de envío vigentes (diciembre de 2026) y cambios de 2020 a 2027

### Takeaway
Plazos vigentes al 1/12/2026:
- **Factura y notas vinculadas** (SEE-Del contribuyente, SFS u OSE): en la fecha de emisión o hasta 3 días calendario contados desde el día siguiente (RS 000003-2023, vigente desde el 6/01/2023).
- **Boletas y notas vinculadas, por Resumen Diario:** el día de emisión o hasta el 7.º día calendario siguiente.
- **Boletas enviadas una por una al OSE:** fecha de emisión o hasta 5 días calendario.
- **Comunicación de baja de facturas:** hasta el 7.º día calendario siguiente a la recepción de la CDR.

La RS 000048-2026 iba a cambiar el cómputo de la baja (contar desde la generación del documento) y otras reglas desde el 1/08/2026, pero la RS 000143-2026 aplazó su entrada en vigor al 1/01/2027. En diciembre de 2026 aún no rige.

### Cited Findings
- **Factura (vigente), RS 000003-2023/SUNAT (4 de enero de 2023):** sustituye el art. 12.1 c) de la RS 097-2012: "La factura y la nota electrónica vinculada a aquella en la fecha de emisión consignada en dichos documentos o, incluso, hasta en un plazo máximo de tres días calendario contado desde el día calendario siguiente a esa fecha".
  - Aplica igual al SFS (art. 12.2 de la RS 182-2016) y al OSE (art. 15.1 a) de la RS 117-2017).
  - Entró en vigencia al día siguiente de su publicación y se aplica a las facturas emitidas desde la fecha de publicación.
  - Consecuencia del incumplimiento: "Vencido ese plazo lo no enviado no tendrá la calidad de factura electrónica ni de nota electrónica, aun cuando hubiera sido entregada al adquirente o usuario".

  — [RS 000003-2023/SUNAT (PDF oficial)](https://www.sunat.gob.pe/legislacion/superin/2023/000003-2023.pdf)
- **Fecha de publicación de la RS 000003-2023:** 5 de enero de 2023, vigente desde el 6 de enero de 2023 — [El Peruano: RS 000003-2023](https://busquedas.elperuano.pe/dispositivo/NL/2140551-1); [LP Derecho](https://lpderecho.pe/sunat-modifican-plazo-envio-comprobantes-electronicos-resolucion-superintendencia-000003-2023-sunat/)
- **Antecedente superado, RS 000193-2020/SUNAT (noviembre de 2020):** había reducido el plazo de la factura a "la fecha de emisión (…) o incluso hasta el día calendario siguiente a esa fecha", frente a los 7 días anteriores. La RS 000003-2023 lo amplió a 3 días porque las facturas enviadas hasta el día siguiente eran menos del 90 % del total. Los blogs que todavía dicen "hasta el día siguiente" (por ejemplo, Noticiero Contable) reflejan esa regla superada — [RS 000193-2020/SUNAT (PDF oficial)](https://www.sunat.gob.pe/legislacion/superin/2020/193-2020.pdf); [RS 000003-2023, considerandos](https://www.sunat.gob.pe/legislacion/superin/2023/000003-2023.pdf); [Noticiero Contable (desactualizado)](https://noticierocontable.com/obligacion-emitir-comprobantes-electronicos/)
- **Vigencia de la RS 193-2020:** según Forvis Mazars, el plazo de 1 día entraba en vigor el 1/04/2021. Otra resolución de 2021 suspendió las disposiciones sobre plazos, en el contexto de los DU 050-2021 y 113-2021 — [Forvis Mazars](https://www.forvismazars.com/pe/es/insights/tax-alerts/resolucion-de-superintendencia-n-0001932020-sunat); [El Peruano: modificaciones a la RS 193-2020](https://busquedas.elperuano.pe/api/visor_html/2026775-1)
- **Boletas por Resumen Diario (vigente):** "El emisor electrónico deberá enviar a la SUNAT el resumen diario el día en que se emitieron las boletas de venta electrónicas y las notas de crédito y débito electrónicas relacionadas o a más tardar hasta el sétimo día calendario siguiente". Con el resumen no se envían los XML: el emisor los conserva — [SUNAT Orientación: Resumen Diario](https://orientacion.sunat.gob.pe/04-resumen-diario-boleta-de-venta-electronica); [SUNAT Orientación: Operatividad](https://orientacion.sunat.gob.pe/3529-operatividad)
- **Boletas enviadas una por una al OSE:** "debe hacerlo en la fecha de emisión o hasta cinco (05) días calendario contados desde esa fecha". Si el emisor no envía los ejemplares, debe ponerlos a disposición del adquirente por medio electrónico durante un año — [SUNAT CPE: SEE-OSE (fragmento de búsqueda)](https://cpe.sunat.gob.pe/informacion_general/operador_servicios_electronicos)
- **Comunicación de baja (vigente):**
  - Facturas: requieren CDR aceptada previa; el plazo es de 7 días calendario desde el día siguiente a la recepción de la CDR.
  - Boletas no informadas: 7 días desde el día siguiente a su generación.
  - Boletas informadas: 7 días desde el día siguiente a la CDR aceptada del Resumen Diario.
  - Una comunicación puede incluir varios documentos siempre que sean del mismo día.

  — [SUNAT Orientación: Operatividad](https://orientacion.sunat.gob.pe/3529-operatividad); [SUNAT CPE: SEE-OSE (fragmento de búsqueda)](https://cpe.sunat.gob.pe/informacion_general/operador_servicios_electronicos)
- **Cambio aprobado pero aún no vigente, RS 000048-2026/SUNAT (26/03/2026):**
  - Mantiene en 3 días el plazo de las facturas (art. 9, que modifica el art. 12.1 a) de la RS 097-2012).
  - Cambia la baja de facturas a: "a más tardar hasta el sétimo día calendario contado a partir del día calendario siguiente al de la generación del documento que se da de baja". Lo mismo para el OSE (art. 17.2 b) de la RS 117-2017) y el SFS.
  - Para boletas, la baja va en el resumen diario "hasta el sétimo día calendario contado a partir del día calendario siguiente al de su generación".
  - Modifica los anexos 1, 2, 3, 4, 5-A, 6, 8, 9, 9-A, 10, 23 a 26 de la RS 097-2012 (estructura y validaciones del XML) y las reglas de la nota de crédito (art. 22).

  — [RS 000048-2026/SUNAT](https://www.sunat.gob.pe/legislacion/superin/2026/000048-2026.pdf)
- **Aplazamiento, RS 000143-2026/SUNAT (29/07/2026):** "postergar la fecha de la entrada en vigor de la Resolución del 1 de agosto de 2026 al 1 de enero de 2027, así como de las designaciones (…) del 1 de noviembre de 2026 al 1 de abril de 2027". Se publicó en El Peruano el 31/07/2026, según fuentes secundarias — [RS 000143-2026/SUNAT (PDF oficial)](https://www.sunat.gob.pe/legislacion/superin/2026/000143-2026.pdf); [LP Derecho](https://lpderecho.pe/sunat-oficializa-prorroga-de-plazo-para-la-emision-obligatoria-electronica-res-000143-2026-sunat/); [Lookuptax: RS 48-2026 nunca entró en vigor el 1/08](https://lookuptax.com/tax-changes/peru/rs-48-2026-never-in-force-correction)
- **Resumen comercial de la RS 48-2026 (secundario):** nuevas validaciones del Código de Producto (Catálogo N.° 25), ajustes en las notas de crédito y débito, y los nuevos DAE/DOAE. Los comprobantes que no cumplan las nuevas validaciones serán rechazados — [Perusoftware](https://perusoftware.net.pe/blog/actualizacion-facturacion-electronica-sunat-1-agosto-2026); [Revista de Consultoría](https://revistadeconsultoria.com/resolucion-000048-2026-sunat-los-cambios-que-impactaran-la-facturacion-electronica-2026/); [Facele](https://facele.pe/resolucion-000048-2026-sunat-cambios-en-facturacion/)
- **Otras normas de 2026, de menor impacto para un POS:**
  - RS 000049-2026 creó el PEI-WEB (envío de información de documentos no emitidos en el SEE). La RS 000141-2026 (27/07/2026) aplazó su vigencia al 1/01/2027 — [RS 000141-2026/SUNAT](https://www.sunat.gob.pe/legislacion/superin/2026/000141-2026.pdf)
  - RS 000108-2026 (29/05/2026) solo modifica las reglas de la Guía de Remisión — [RS 000108-2026/SUNAT](https://www.sunat.gob.pe/legislacion/superin/2026/000108-2026.pdf)

### Inferences
- En diciembre de 2026 el POS debe programar estos plazos:
  - Factura y notas: enviar el mismo día (lo recomendable) y, como máximo, al 3.er día.
  - Boletas: envío individual (hasta 5 días por OSE) o Resumen Diario (hasta el 7.º día).
  - Baja de facturas: 7 días desde la CDR.
- Desde el 1/01/2027 hay que adaptar el cómputo de la baja (desde la generación) y los nuevos anexos y validaciones del XML de la RS 48-2026.
- No encontré ninguna norma de 2024 a 2026 que elimine el Resumen Diario de boletas ni que obligue a enviar las boletas de forma individual. El Resumen Diario aparece todavía en el texto de la RS 48-2026 (art. 14.2 y 17.4), así que sigue existiendo en 2027.

### Gaps
- No obtuve el texto oficial consolidado del art. 12 de la RS 097-2012 para las boletas enviadas una por una por SEE-Del contribuyente (no OSE). Una fuente secundaria habla de "5 días para boletas, en caso el envío sea de uno en uno, y 7 días para el resto" — [micomprobante.com.pe](https://micomprobante.com.pe/2021/09/20/resolucion-de-superintendencia-n-000193-2020-sunat/). Queda por verificar.
- No verifiqué si existe un umbral de importe que obligue a enviar una boleta individualmente. Solo encontré el requisito de identificar al adquirente (DNI) cuando la boleta supera S/ 700, en una fuente secundaria — [TrámitesPerú](https://tramitesperu.com/sunat/boleta-venta-electronica/).

## 6. Contingencia (sin internet o con caída del sistema)

### Takeaway
Hoy rige la RS 300-2014, art. 4, según la RS 113-2018, vigente desde el 1/08/2018. Si el emisor por designación no puede emitir electrónicamente por causas no imputables a él, puede emitir facturas, boletas y notas en formato impreso por imprenta autorizada, con series propias de contingencia. Esos documentos deben llevar las leyendas "Comprobante de pago emitido en contingencia" y "Emisor electrónico obligado". Además debe enviar a SUNAT (o al OSE) una declaración jurada informativa (el "resumen de comprobantes impresos") el mismo día de la emisión o, a más tardar, hasta el 7.º día calendario siguiente. Desde el 1/01/2027 (RS 48-2026, aplazada) los designados ya no podrán usar ciertos documentos autorizados en contingencia: deberán emitir factura o boleta impresa.

### Cited Findings
- "El emisor electrónico por determinación de la SUNAT que, por causas no imputables a él, esté imposibilitado de emitir los comprobantes de pago electrónicos y/o las notas electrónicas puede emitir los comprobantes de pago, las notas de débito y/o las notas de crédito en formato impreso y/o importado por imprenta autorizada (…) debe presentar a la SUNAT, directamente o a través del Operador de Servicios Electrónicos (…) la declaración jurada informativa" — [RS 113-2018/SUNAT, art. 4.1 a) de la RS 300-2014](https://www.sunat.gob.pe/legislacion/superin/2018/113-2018.pdf)
- **Requisitos preimpresos:** la leyenda "Comprobante de pago emitido en contingencia" (o "Nota de débito/crédito emitida en contingencia") en horizontal y en la parte superior, y la frase "Emisor electrónico obligado" dentro del recuadro del RUC — [RS 113-2018/SUNAT, art. 4.2.3](https://www.sunat.gob.pe/legislacion/superin/2018/113-2018.pdf)
- **Plazo de la declaración jurada:** "el día en que emitió, en formato impreso (…) la factura, la boleta de venta, la nota de crédito o la nota de débito o, a más tardar, hasta el sétimo día calendario contado desde el día calendario siguiente al de su emisión".
  - Las declaraciones posteriores dentro del plazo son sustitutorias; las que se envían fuera de plazo son rectificatorias.
  - Medio de envío: el anexo 6 de la RS 097-2012 (SEE-Del contribuyente), el anexo B de la RS 117-2017 (OSE), el SFS o SOL.
  - Las boletas de contingencia pueden declararse dentro del "resumen diario BVE-NE".

  — [RS 113-2018/SUNAT, art. 4.2.4](https://www.sunat.gob.pe/legislacion/superin/2018/113-2018.pdf)
- **Límite de autorización de comprobantes de contingencia:** como máximo, el 10 % del promedio mensual emitido en el SEE en los 6 meses anteriores, o 100 formatos por tipo y por establecimiento, lo que resulte mayor. Para pedir una nueva autorización hay que haber informado al menos el 90 % de la anterior — [RS 113-2018/SUNAT, art. 4.2.2](https://www.sunat.gob.pe/legislacion/superin/2018/113-2018.pdf)
- SUNAT exige remitir el "Resumen de comprobantes impresos" cada vez que se aplica el "procedimiento de contingencia" — [Guía oficial: resumen de contingencia (PDF)](https://cpe.sunat.gob.pe/sites/default/files/inline-files/guia_resumen_de_contingencia.pdf)
- **Cambio desde el 1/01/2027:** los designados "no pueden emitir los documentos autorizados previstos en los literales b), c) y k) del inciso 6.1 (…) cuando corresponda emitir una factura electrónica o una boleta de venta electrónica (…), debiendo emitir en tal caso una factura o una boleta en formato impreso o importado por imprenta autorizada". Es decir, en contingencia solo se permite el comprobante impreso — [RS 000048-2026/SUNAT, art. 8.1](https://www.sunat.gob.pe/legislacion/superin/2026/000048-2026.pdf); [RS 000143-2026/SUNAT (aplazamiento)](https://www.sunat.gob.pe/legislacion/superin/2026/000143-2026.pdf)
- **Sanción por no informar comprobantes de contingencia:** según un blog contable, 30 % de la UIT para el Régimen General o MYPE Tributario. Es una fuente secundaria — [Noticiero Contable](https://noticierocontable.com/multa-informar-comprobantes-contingencia)

### Inferences
- Para un POS: si no hay internet pero el POS puede firmar localmente, en la práctica el XML se puede generar y enviar después, dentro del plazo. Las facturas tienen 3 días y las boletas 7 días por Resumen Diario.
- La contingencia "física" (talonarios impresos por imprenta autorizada, con series de contingencia) solo hace falta si no se puede emitir el comprobante electrónico en absoluto. Conviene que la empresa tenga un pequeño stock autorizado y que el POS permita registrar luego esos comprobantes para generar la declaración jurada informativa.

### Gaps
- No verifiqué la sanción exacta vigente (tabla y numeral del art. 174 o 176 del Código Tributario) por no presentar o presentar tarde la declaración jurada de contingencia.

## 7. Quién debe ser emisor electrónico en 2026; Nuevo RUS, RER y MYPE Tributario

### Takeaway
- **Desde el 1/06/2026 (RS 000075-2026):** todo nuevo inscrito en el RUC que opte por el Régimen MYPE Tributario, el RER o el Régimen General es emisor electrónico desde el día de su inscripción. Quien deja el Nuevo RUS lo es desde el primer día del mes siguiente.
- **Rezagados:** los que al 31/05/2026 aún no tenían operativa su designación la adquirieron el 1/06/2026.
- **Nuevo RUS:** no está obligado. Puede seguir emitiendo boletas y tickets impresos o de máquina registradora, o adherirse voluntariamente al SEE.

### Cited Findings
- **Nuevos inscritos en el RUC:** "Desde el día de la inscripción en el Registro Único de Contribuyentes (RUC), para los nuevos inscritos en dicho registro que en el rubro de tributos afectos opten por el Régimen MYPE Tributario, Régimen Especial del impuesto a la renta o Régimen General" — [RS 000075-2026/SUNAT, art. 1 a) i](https://www.sunat.gob.pe/legislacion/superin/2026/000075-2026.pdf)
- **Salida del Nuevo RUS:** "Desde el primer día calendario del mes siguiente a aquel en el que dejen de figurar en el RUC como afectos al Nuevo RUS", siempre que deban emitir facturas, boletas o notas — [RS 000075-2026/SUNAT, art. 1 a) ii y art. 4 (modifica la RS 279-2019)](https://www.sunat.gob.pe/legislacion/superin/2026/000075-2026.pdf)
- **Régimen anterior, ya superado:**
  - Para los nuevos RUC (RS 155-2017), la designación operaba desde el primer día del tercer mes siguiente a la inscripción.
  - Para quienes salían del NRUS (RS 279-2019): desde el 1 de julio del año siguiente para las facturas y desde el 1 de enero del año subsiguiente para las boletas.

  — [RS 000075-2026/SUNAT, considerandos](https://www.sunat.gob.pe/legislacion/superin/2026/000075-2026.pdf)
- **Disposiciones transitorias:** los sujetos de la RS 155-2017 y de la RS 279-2019 cuya designación no hubiera operado al 31/05/2026 "adquieren la calidad de emisores electrónicos por determinación de la SUNAT a partir del 1 de junio de 2026". La RS 75-2026 entró en vigor el 1/06/2026 — [RS 000075-2026/SUNAT](https://www.sunat.gob.pe/legislacion/superin/2026/000075-2026.pdf)
- **SIRE:** quienes, a partir del 1/06/2026, estén obligados a llevar el Registro de Ventas e Ingresos y el Registro de Compras deben llevarlos en el SIRE desde el período en que adquieran esa obligación. La justificación es que las propuestas del SIRE se alimentan de los CPE emitidos — [RS 000075-2026/SUNAT, art. 5](https://www.sunat.gob.pe/legislacion/superin/2026/000075-2026.pdf); [B&B Abogados y Contadores](https://bybconsultores.pe/comprobantes-de-pago/sunat-obligacion-facturas-electronicas-sire-2026/)
- **Publicación:** El Peruano informó que se publicó el 30/04/2026 en edición extraordinaria. Según un análisis comercial, desde el 1/06/2026 ya no está disponible la consulta al "Padrón de Obligados a la Emisión Electrónica" — [El Peruano: Sunat adelanta la facturación digital](https://elperuano.pe/noticia/296910-atencion-contribuyentes-sunat-adelanta-la-facturacion-digital); [Mifact](https://mifact.net/facturacion-electronica-sunat-2026-se-acabo-la-marcha-blanca-para-nuevos-contribuyentes/)
- **Nuevo RUS:** "Los sujetos que pertenecen al Nuevo Régimen Único Simplificado (…) pueden emitir los comprobantes de pago, las notas de débito y/o las notas de crédito en formato impreso o importado por imprenta autorizada y/o los tickets o cintas de máquinas registradoras". Esta regla figura en el art. 4.1 b) de la RS 300-2014 según la redacción de la RS 48-2026, y en la versión de la RS 113-2018 se aplica al emisor por elección — [RS 000048-2026/SUNAT, art. 8.2](https://www.sunat.gob.pe/legislacion/superin/2026/000048-2026.pdf); [RS 113-2018/SUNAT](https://www.sunat.gob.pe/legislacion/superin/2018/113-2018.pdf)
- **Ticket POS:** para quienes salen del NRUS, "tratándose del ticket POS se debe tener en cuenta lo dispuesto en la Resolución de Superintendencia N.° 141-2017/SUNAT" — [RS 000075-2026/SUNAT, art. 4](https://www.sunat.gob.pe/legislacion/superin/2026/000075-2026.pdf)

### Inferences
- En diciembre de 2026, cualquier pequeña empresa del RER, MYPE Tributario o Régimen General que use un POS debe emitir sus facturas, boletas y notas de forma electrónica. En la práctica ya no hay "marcha blanca" para los nuevos RUC.
- Un negocio del NRUS puede usar el POS para boletas electrónicas solo si se incorpora voluntariamente al SEE. Si migra al RER o MYPE, queda obligado desde el mes siguiente.
- Si el POS se ofrece a NRUS, debería bloquear la emisión de facturas (ver Gaps).

### Gaps
- No obtuve una cita oficial de esta sesión que confirme que el NRUS no puede emitir facturas. Es la regla conocida del Decreto Legislativo 937 (el NRUS solo emite boletas, tickets sin derecho a crédito fiscal y otros comprobantes permitidos), pero hay que verificarla en el D. Leg. 937 o en orientacion.sunat.gob.pe antes de citarla.
- No pude leer la página oficial "¿Quiénes están obligados a emitir comprobantes de pago electrónicos?" (cpe.sunat.gob.pe/informacion_general/obligados_cpe, bloqueada). Por eso no confirmé si quedan contribuyentes antiguos (inscritos antes de 2018, en RER o MYPE con ingresos bajos) aún no designados.

## 8. Conservación del XML y la CDR, representación impresa y consulta por el cliente

### Takeaway
El emisor debe conservar los comprobantes electrónicos (XML), los resúmenes diarios y las comunicaciones de baja, junto con sus CDR, según el numeral 7 del art. 87 del Código Tributario, es decir, mientras el tributo no prescriba. Además debe ofrecer al adquirente, al menos durante un año y con autenticación, un medio web para leer, descargar o imprimir sus comprobantes.
- **Boletas:** se entregan impresas (representación impresa) salvo que el cliente acepte el medio electrónico.
- **Facturas:** se entregan por medio electrónico, incluso a receptores no electrónicos.

### Cited Findings
- **Conservación y puesta a disposición:** el emisor debe conservar los comprobantes, resúmenes diarios y comunicaciones de baja, y ofrecer al adquirente, "por al menos un año y con autenticación", una página web para descargar, leer o imprimir sus comprobantes — [SUNAT Orientación: Operatividad](https://orientacion.sunat.gob.pe/3529-operatividad)
- **Receptor no electrónico:** debe conservar la factura en formato digital. La boleta la conserva como representación impresa o como archivo digital si se acordó ese medio — [SUNAT Orientación: Operatividad](https://orientacion.sunat.gob.pe/3529-operatividad)
- **Base legal (OSE):** "De conformidad con el numeral 7 del artículo 87 del Código Tributario (…) El adquirente o usuario no electrónico debe almacenar, archivar y conservar la representación impresa o el ejemplar del comprobante de pago electrónico y de la nota electrónica que reciba, cuando tengan efectos tributarios" — [RS 000048-2026/SUNAT, art. 29.1 de la RS 117-2017](https://www.sunat.gob.pe/legislacion/superin/2026/000048-2026.pdf)
- **Entrega:** "Las boletas se entregan impresas, salvo que el comprador acepte el medio electrónico"; "Las facturas se entregan electrónicamente, aunque el receptor no sea electrónico"; "Una impresión o resumen no tiene valor tributario" — [SUNAT Orientación: Operatividad](https://orientacion.sunat.gob.pe/3529-operatividad)
- **Consulta:** sin Clave SOL se puede verificar si un comprobante fue informado a SUNAT; con Clave SOL se ve la información tributaria (solo facturas y sus notas) — [SUNAT Orientación: Operatividad](https://orientacion.sunat.gob.pe/3529-operatividad)
- **Boletas no enviadas al OSE una por una:** el emisor debe ponerlas a disposición del adquirente por medio electrónico durante un año desde su emisión — [SUNAT CPE: SEE-OSE (fragmento de búsqueda)](https://cpe.sunat.gob.pe/informacion_general/operador_servicios_electronicos)

### Inferences
- El POS o el backend debe guardar el XML firmado y la CDR (ZIP) de cada documento, los resúmenes y las bajas, durante al menos el plazo de prescripción. Por regla general son 4 años, contados desde el 1 de enero siguiente al vencimiento de la declaración anual, y pueden llegar a 6 años si no se declaró; hay que verificarlo.
- También debe imprimir una representación impresa (ticket o A4) con los datos mínimos (código QR, hash o valor resumen) y ofrecer un portal o enlace de consulta y descarga para el cliente durante al menos un año.

### Gaps
- No verifiqué en esta sesión el texto vigente del art. 87 numeral 7 ni del art. 43 del Código Tributario (plazos exactos de conservación y prescripción).
- No verifiqué los requisitos mínimos actuales de la representación impresa (QR, valor resumen). Están en los anexos de la RS 097-2012, que la RS 48-2026 modificará desde el 1/01/2027.

## 9. Sanciones y riesgos de emitir documentos internos o no validados (por ejemplo, una "nota de venta")

### Takeaway
Solo son comprobantes de pago los documentos previstos en el Reglamento de Comprobantes de Pago que cumplan todos sus requisitos. Una "nota de venta" interna o un comprobante electrónico no enviado o rechazado no tienen calidad de comprobante. Entregarlos en lugar de una boleta o factura expone a la infracción del art. 174, numeral 1, del Código Tributario (no emitir o no otorgar comprobantes), sancionada con cierre (con gradualidad), además de otros numerales del art. 174.

### Cited Findings
- "Conforme al artículo 2 del Reglamento de Comprobantes de Pago (…) solo se consideran comprobantes de pago, siempre que cumplan con todas las características y los requisitos mínimos establecidos en dicho reglamento", los documentos que enumera el art. 4 del RCP — [RS 000048-2026/SUNAT, considerandos](https://www.sunat.gob.pe/legislacion/superin/2026/000048-2026.pdf)
- **Factura fuera de plazo:** "lo no enviado no tendrá la calidad de factura electrónica ni de nota electrónica, aun cuando hubiera sido entregada al adquirente o usuario" — [RS 000003-2023/SUNAT](https://www.sunat.gob.pe/legislacion/superin/2023/000003-2023.pdf)
- **CDR rechazada:** "No tiene validez tributaria; debe emitirse un nuevo comprobante corregido" — [SUNAT Orientación: Operatividad](https://orientacion.sunat.gob.pe/3529-operatividad)
- **El OSE no puede validar** documentos de sujetos publicados como "sin capacidad operativa" (D. Leg. 1532); lo recibido en ese caso no tiene calidad de factura — [RS 000048-2026/SUNAT, art. 11 (art. 15.1 de la RS 117-2017)](https://www.sunat.gob.pe/legislacion/superin/2026/000048-2026.pdf)
- **Art. 174 numeral 1 del Código Tributario:** "No emitir y/o no otorgar comprobantes de pago o documentos complementarios a éstos, distintos a la guía de remisión", sancionado con cierre según la tabla de SUNAT — [SUNAT: Tabla II de infracciones y sanciones](https://www.sunat.gob.pe/legislacion/codigo/tablaII.pdf)
- **Modificaciones y gradualidad:** el D. Leg. 1420 modificó los numerales 1, 2 y 3 del art. 174 y las Tablas I, II y III. Existe un régimen de gradualidad con acta de reconocimiento para la primera infracción — [D. Leg. 1420](https://www.congreso.gob.pe/Docs/comisiones2023/sub-comision-control-politico/files/dl_1420[r].pdf); [Guía de infracciones y sanciones tributarias SUNAT 2023](https://cultura.sunat.gob.pe/sites/default/files/Guia_infraciones-sanciones-tributarias_2023.pdf)

### Inferences
- Para InventaPro, una "nota de venta" o "ticket interno" puede existir como documento de control (por ejemplo, una proforma), pero nunca debe sustituir a la boleta o factura electrónica en una venta. El flujo de cobro debería generar siempre el CPE.
- El POS debería alertar sobre los documentos no enviados o rechazados antes de que venza el plazo (3 días para facturas, 7 para resúmenes), porque si vence, el comprobante pierde su calidad aunque ya se haya entregado al cliente.

### Gaps
- No verifiqué los montos vigentes de 2026 (la UIT de 2026 y las multas alternativas al cierre por régimen) ni el texto actual de los criterios de gradualidad.
- No encontré ningún pronunciamiento oficial específico de SUNAT sobre la "nota de venta". La conclusión se apoya en el art. 2 del RCP (lista cerrada de comprobantes) y en el art. 174.1 del Código Tributario.
