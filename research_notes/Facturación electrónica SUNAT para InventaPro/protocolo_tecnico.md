# Protocolo técnico de envío de CPE a SUNAT (SEE-Del Contribuyente y OSE), estado a diciembre 2026

> Notas de investigación para implementar facturación electrónica en un POS de escritorio en Python. Fuentes oficiales (cpe.sunat.gob.pe, sunat.gob.pe/legislacion, El Peruano) se priorizan; lo que proviene de comunidad/proveedores se marca como **[comunidad]**. Varias páginas HTML de cpe.sunat.gob.pe devolvieron HTTP 403 al fetcher; en esos casos se citan PDFs oficiales del mismo dominio o resúmenes de búsqueda (marcado **[vía resultado de búsqueda]**).

## 1. Estándar de documentos (UBL 2.1, Resumen Diario, Comunicación de Baja) y versiones vigentes de guías, XSD y reglas de validación

### Takeaway
Factura, boleta, nota de crédito y nota de débito se emiten en UBL 2.1 (`cbc:UBLVersionID`="2.1", `cbc:CustomizationID`="2.0"); el Resumen Diario (`SummaryDocuments`) sigue en estándar UBL 2.0 con `CustomizationID`="1.1". Las guías XML UBL 2.1 son de 2017–2018 y no han sido reemplazadas, pero el "Excel de reglas de validación" se actualiza varias veces al año (versiones 2026: febrero, abril, julio y 26/08/2026), y un paquete grande de validaciones de la RS 000048-2026/SUNAT quedó aplazado al **1 de enero de 2027** (RS 000143-2026/SUNAT).

### Cited Findings
- **Factura UBL 2.1 (oficial):** El anexo de la RS 123-2022/SUNAT (Anexo IV, estándar UBL) define `/Invoice/cbc:UBLVersionID` = "2.1" (an3) y `/Invoice/cbc:CustomizationID` = "2.0" con `@schemeAgencyName` "PE:SUNAT"; `cbc:IssueTime` en formato `hh:mm:ss`; `cbc:InvoiceTypeCode` según catálogo 01, con `@listID` según catálogo 51 (tipo de operación); firma en `/Invoice/ext:UBLExtensions/ext:UBLExtension/ext:ExtensionContent/ds:Signature` y referencia en `/Invoice/cac:Signature` — [SUNAT, Anexo RS 123-2022](https://www.sunat.gob.pe/legislacion/superin/2022/anexo-123-2022.pdf)
- La misma estructura aplica a GRE (`DespatchAdvice` 2.1 / CustomizationID 2.0) y liquidación de compra (`SelfBilledInvoice` 2.1 / 2.0) — [SUNAT, Anexo RS 123-2022](https://www.sunat.gob.pe/legislacion/superin/2022/anexo-123-2022.pdf)
- **Guías de elaboración UBL 2.1** publicadas (factura, boleta, nota de crédito, nota de débito); la guía de factura indica que se usó la versión 2.1 del esquema UBL y que cada variación del esquema implica incrementar la versión. Los UBL 2.0 tuvieron "Vigencia hasta el 30.06.2019" — [Orientación SUNAT, 11. Guías y manuales](https://orientacion.sunat.gob.pe/11-guias-y-manuales); [Guía XML Factura UBL 2.1](https://cpe.sunat.gob.pe/sites/default/files/inline-files/guia%2Bxml%2Bfactura%2Bversion%202-1%2B1%2B0%20%282%29_0%20%282%29.pdf)
- Guías UBL 2.1 oficiales (URLs directas): [Boleta 2.1](https://cpe.sunat.gob.pe/sites/default/files/inline-files/guia+xml+boleta+version%202-1+1+0_0_0%20(2).pdf), [Nota de débito 2.1](https://cpe.sunat.gob.pe/sites/default/files/inline-files/guia+xml+nota%20de%20d%C3%A9bito+version%202-1+1+0_0_0%20(2).pdf); la página de orientación lista además la de nota de crédito — [Orientación SUNAT](https://orientacion.sunat.gob.pe/11-guias-y-manuales)
- La página de Orientación (desactualizada) lista "Reglas de validaciones UBL 2.0 y 2.1" (última fecha visible 30/06/2018), archivos XSL y XSD UBL 2.1, todos descargables desde `http://cpe.sunat.gob.pe/informacion_general/operador_servicios_electronicos` — [Orientación SUNAT](https://orientacion.sunat.gob.pe/11-guias-y-manuales)
- **Resumen Diario (oficial):** raíz `/SummaryDocuments`; `cbc:UBLVersionID`="2.0"; `cbc:CustomizationID`="1.1"; `cbc:ID` con patrón `[R][C]-[0-9]{8}-[0-9]{1,5}`; `cbc:IssueDate` = fecha de generación del resumen; `cbc:ReferenceDate` = fecha de emisión de los documentos; líneas `sac:SummaryDocumentsLine` con `cbc:LineID`, `cbc:ID` (`<Serie>-<Número>`), `cbc:DocumentTypeCode` (cat. 01), `cac:AccountingCustomerParty` (doc. adquirente, cat. 06), `cac:BillingReference/cac:InvoiceDocumentReference` (doc. modificado por notas), `cac:Status/cbc:ConditionCode` (cat. 19), `sac:TotalAmount`, `sac:BillingPayment` (`cbc:PaidAmount` + `cbc:InstructionID` cat. 11: gravadas/exoneradas/inafectas/gratuitas/exportación), `cac:AllowanceCharge`, `cac:TaxTotal` (IGV/IVAP obligatorio, ISC y otros opcionales). Título del anexo: "Anexo N.° 9: Estándar UBL 2.0" — [SUNAT, Anexo X RS 114-2019](https://www.sunat.gob.pe/legislacion/superin/2019/anexoX-114-2019.pdf)
- La guía oficial del resumen diario publicada es la de UBL 2.0 (11-01-2018); no hay versión "2.1" del resumen — [Guía Resumen de Boletas 11-01-2018](https://cpe.sunat.gob.pe/sites/default/files/inline-files/GUIA_Resumen_de_Boletas_11-01-2018%20%282%29_2_0%20%281%29_0.pdf); [Orientación SUNAT](https://orientacion.sunat.gob.pe/11-guias-y-manuales)
- El CDR es un `ApplicationResponse` basado en UBL 2.0 — [SUNAT, Manual del Programador (mayo 2021)](https://cpe.sunat.gob.pe/sites/default/files/inline-files/manual_programador%20%281%29.pdf)
- **Versiones 2026 del Excel de reglas de validación [comunidad]:** un proveedor lista "Reglas de validación - actualizado al 26/08/2026 (Nueva versión)" junto con versiones de julio 2026 y varias de 2025 — [Nubefact, Descargas](https://eventos.nubefact.com/descargas) [vía resultado de búsqueda]
- **Febrero 2026 [comunidad]:** actualización vigente desde el 10/02/2026 (el blog cita "Resolución N.° 000047-2026/SUNAT", no verificado): tasas IGV admitidas 00, 10.00 y 10.50 (tasa reducida MYPE restaurantes/hoteles) además de 18 %, con tolerancia "±5" (el blog interpreta S/ 0.05 absoluto — ambiguo); error 3291 por cálculo incorrecto de IGV, observación 4290 por IGV fuera de tolerancia, validación estricta del código de producto SUNAT de 8 dígitos (obs. 3496; no se aceptan 00000000 ni 99999999), error 0151 si el nombre del ZIP no inicia con RUC válido — [NECS POS](https://pos.necs.pe/blog/validacion-cpe-sunat-febrero-2026-errores-xml); para boletas (tipo 03) la tasa debe ser 00 o 10.50 con tolerancia ±5 — [Gosocket](https://gosocket.net/centro-de-recursos/la-sunat-actualiza-las-reglas-de-validacion-de-los-cpe-10-de-febrero-2026/) [vía resultado de búsqueda]
- **Abril 2026 [comunidad]:** archivo "CPE Validation Rules updated April 2026.xlsx" con cambios en códigos de error de código de producto y notas de crédito/débito — [Gosocket (EN)](https://gosocket.net/en/centro-de-recursos/sunat-updates-the-validation-rules-of-the-cpe-april-2026/) [vía resultado de búsqueda]
- **RS 000048-2026/SUNAT y su aplazamiento (oficial):** la RS 000143-2026/SUNAT (emitida 29/07/2026, publicada 31/07/2026) posterga la entrada en vigor de la RS 000048-2026/SUNAT del 1/08/2026 al **1/01/2027** (algunos párrafos al 1/04/2027) y la designación de nuevos emisores del 1/11/2026 al 1/04/2027 — [El Peruano, RS 000143-2026/SUNAT](https://busquedas.elperuano.pe/dispositivo/NL/2538547-1)
- **Contenido técnico que entra el 1/01/2027 [comunidad]:** Resumen diario: operaciones gratuitas se separan en gravadas/exoneradas/inafectas/exportación (código 05 del catálogo 11 reemplazado por 06–09), nuevo campo de tasa IGV, nuevos campos IGV para gratuitas, nuevo campo nombre del adquirente (10.3); NC solo puede modificar **un** comprobante (ERR-3261 extendido) y no puede exceder el monto del referido (ERR-3503 para tipos 01 y 03); ND: nuevo motivo 13 "Penalidades" (inafecto, ERR-3507), motivo 03 renombrado "Otros conceptos", ERR-3194; código de producto SUNAT obligatorio (ERR-3496/ERR-3506 reemplazan OBS-4332/4337); catálogos 01, 09, 10, 11 modificados. Sí quedaron vigentes desde 01/08/2026: cambio en catálogo 51 código 0101, catálogo 25 vuelve a v14, ERR-2992 solo para tributos 1000 y 9996, entre otros — [Nubefact](https://www.nubefact.com/blog/actualizaciones-sunat/sunat-aplaza-algunas-reglas-de-validacion-para-comprobantes-electronicos-hasta-el-1-de-enero-de-2027); NC un solo comprobante con mensaje "No se puede modificar más de un comprobante con la nota"; código de producto 8 dígitos numéricos; campo opcional de contrato de colaboración — [Facele (artículo previo al aplazamiento)](https://facele.pe/resolucion-000048-2026-sunat-cambios-en-facturacion/)
- En el Resumen Diario el campo apellidos/nombres/razón social del adquirente funcionará solo como **observación hasta el 31/12/2026** [comunidad] — [Blog Estela](https://blog.estela.com/per%C3%BA/sunat-actualiza-las-reglas-de-validaci%C3%B3n-de-comprobantes-electr%C3%B3nicos) [vía resultado de búsqueda; no se pudo confirmar cuál de los artículos de Estela lo dice]
- Anexo oficial de la RS 000048-2026 publicado en: [SUNAT, anexo 000048-2026](https://www.sunat.gob.pe/legislacion/superin/2026/anexo-000048-2026.pdf) y norma en [SUNAT, 000048-2026](https://www.sunat.gob.pe/legislacion/superin/2026/000048-2026.pdf) (no se extrajo su contenido)

### Inferences
- Para un POS que salga en 2027, conviene programar contra el Excel de validaciones más reciente (agosto 2026 o posterior) y ya contemplar las reglas que entran el 1/01/2027 (NC a un solo comprobante, código de producto SUNAT de 8 dígitos obligatorio, nuevos campos del resumen diario).
- La "versión de las especificaciones" de SUNAT no es un número único: la guía UBL 2.1 (v1.0, 2017–2018) + catálogos (Anexo 8) + Excel de validaciones (fechado) forman el contrato real; el Excel fechado es el que cambia.
- Con UBL 2.1 + CustomizationID 2.0 en comprobantes y UBL 2.0 + 1.1 en resumen diario, la librería debe soportar ambos espacios de nombres (`urn:oasis:names:specification:ubl:schema:xsd:Invoice-2` y el namespace propio `sac` de SUNAT para resúmenes).

### Gaps
- No se pudo abrir la página HTML actual de cpe.sunat.gob.pe con la lista de XSD/Excel (HTTP 403); la fecha exacta del último Excel oficial (≥ 26/08/2026) proviene de un proveedor.
- No se obtuvo de fuente oficial el namespace exacto de `SummaryDocuments` ni de `VoidedDocuments` ni la estructura oficial de la Comunicación de Baja (RA); la referencia es la guía UBL 2.0 de resumen y los XSD de SUNAT.
- No se verificó la "RS 000047-2026/SUNAT" citada por NECS POS para los cambios de febrero 2026.

## 2. Firma digital (XMLDSig, algoritmos, canonicalización, certificado)

### Takeaway
Firma XMLDSig *enveloped* sobre todo el documento, alojada en `ext:UBLExtensions/ext:UBLExtension/ext:ExtensionContent/ds:Signature`, con certificado X.509 v3 registrado previamente en SOL. Los manuales oficiales no fijan el algoritmo; en la práctica SUNAT sigue aceptando RSA-SHA1/SHA-1 y también RSA-SHA256/SHA-256 (verificado por la comunidad en beta en septiembre 2026).

### Cited Findings
- Todos los documentos deben firmarse con certificado digital; requisitos: formato X.509 v3, clave privada mínima de 1024 bits, identificar al titular (nombre, DNI) y el RUC de la empresa, con el RUC consignado en el campo OU del Subject — [SUNAT, Manual del Programador (mayo 2021)](https://cpe.sunat.gob.pe/sites/default/files/inline-files/manual_programador%20%281%29.pdf)
- El certificado debe comunicarse previamente a SUNAT vía la opción "Actualización de certificado digital" del Menú SOL, y debe estar vigente y no revocado ("el receptor de SUNAT valida estos dos requisitos") — [SUNAT, Manual del Programador](https://cpe.sunat.gob.pe/sites/default/files/inline-files/manual_programador%20%281%29.pdf)
- Proceso de firma: se firma el documento completo (estándar XMLDSig); antes de firmar el XML debe contener toda la información incluyendo `<cac:Signature>`; la firma va en `<ext:ExtensionContent>`; después de firmar no pueden añadirse datos ni extensiones; la firma debe generarse con la misma codificación del XML (p.ej. ISO-8859-1) — [SUNAT, Manual del Programador](https://cpe.sunat.gob.pe/sites/default/files/inline-files/manual_programador%20%281%29.pdf)
- Elementos descritos en el anexo de firma: `ds:Signature@Id`, `ds:CanonicalizationMethod@Algorithm`, `ds:SignatureMethod@Algorithm`, `ds:Reference@URI` (cadena vacía = documento completo), `ds:SignatureValue` en Base64 — [SUNAT, Manual del Programador](https://cpe.sunat.gob.pe/sites/default/files/inline-files/manual_programador%20%281%29.pdf)
- La firma digital "Que sea válida, se encuentre vigente y corresponda al emisor electrónico"; si se usa un PSE, la firma puede ser del PSE inscrito y autorizado por el emisor en SOL — [SUNAT, Anexo RS 123-2022](https://www.sunat.gob.pe/legislacion/superin/2022/anexo-123-2022.pdf)
- **[comunidad]** PR #13 de `greenter/xmldsig` (abierto 30/09/2026, fusionado 04/10/2026): la librería firma por defecto con RSA + SHA-1 ("el default sigue siendo SHA-1"; "SUNAT hoy lo acepta"); el autor reporta que en SUNAT **beta** tanto RSA-SHA256/SHA-256 como SHA-1 devolvieron CDR 0, y un XML SHA-256 alterado devolvió error 2335 — [GitHub thegreenter/xmldsig PR #13](https://github.com/thegreenter/xmldsig/pull/13)
- **[comunidad]** Librería PHP de firma para SUNAT acepta solo RSA-SHA1 y RSA-SHA256, digest SHA-1/SHA-256, transformadas *enveloped-signature* + C14N — [greenter/xmldsig en Packagist](https://root.packagist.org/packages/greenter/xmldsig) [vía resultado de búsqueda]
- **[comunidad]** Proyecto Python `sunat-ubl` usa RSA-SHA256, digest SHA-256 y canonicalización exclusiva C14N, firma en `ext:UBLExtensions/ext:ExtensionContent` — [GitHub Giovanniedu/sunat-ubl](https://github.com/Giovanniedu/sunat-ubl) [vía resultado de búsqueda]
- **[comunidad, secundaria]** Un artículo menciona "firma electrónica X.509 v3 y hash SHA-256" como requisito — [etiqcontrol](https://etiqcontrol.com/comprobantes-de-pago-electronicos-guia-sunat/) (no corroborado con norma)
- Para GRE (REST), el anexo oficial sí exige SHA-256 para el hash del ZIP y del XML enviados — [SUNAT, Anexo RS 123-2022, Anexo 13](https://www.sunat.gob.pe/legislacion/superin/2022/anexo-123-2022.pdf)

### Inferences
- Recomendación para 2026–2027: firmar con `rsa-sha256` + digest `sha256` (ambos aceptados en beta según la comunidad) y mantener la opción de SHA-1 configurable; probar en beta antes de producción.
- El certificado se entrega normalmente como PFX/P12 (contenedor PKCS#12); en Python puede cargarse con `cryptography` (`pkcs12.load_key_and_certificates`) y firmarse con `signxml` o `xmlsec` (inferencia de implementación, no de fuente SUNAT).
- Como la firma debe ir dentro de `ext:ExtensionContent` (no al final del documento), hay que crear ese nodo vacío antes de firmar y usar *enveloped signature* con `Reference URI=""`.

### Gaps
- No se encontró un documento oficial vigente que liste explícitamente los algoritmos aceptados (ni que anuncie la retirada de SHA-1); la aceptación de SHA-256 está confirmada solo por comunidad (beta).
- No se verificó oficialmente qué método de canonicalización (C14N inclusivo vs exclusivo) exige SUNAT; las guías ejemplo usan C14N 1.0 según la comunidad.

## 3. Empaquetado y nombres de archivo (ZIP/XML)

### Takeaway
Cada XML firmado se comprime en un ZIP con el mismo nombre base: `RUC-TT-SSSS-NNNNNNNN` para comprobantes, `RUC-RC-YYYYMMDD-N` para resumen diario y `RUC-RA-YYYYMMDD-N` para comunicación de baja (la fecha es la de **generación** del archivo).

### Cited Findings
- El formato digital firmado debe empaquetarse en un ZIP antes del envío — [SUNAT, Anexo 6 RS 114-2019](https://www.sunat.gob.pe/legislacion/superin/2019/anexoVI-114-2019.pdf)
- Factura, boleta, notas, GRE, DAE (envío individual): `RRRRRRRRRRR-TT-SAAA-CCCCCCCC.ZIP/.XML`; TT según catálogo 01 (01 factura, 03 boleta, 07 NC, 08 ND); serie de 4 caracteres que empieza con "F", "B", "S" (servicios públicos) o "G" (GRE), seguida de 3 alfanuméricos; correlativo de 1 a 8 dígitos (sin ceros a la izquierda obligatorios). Ejemplo: `20100066603-01-F001-1.ZIP` / `20100066603-01-F001-1.XML` — [SUNAT, Anexo 6 RS 114-2019](https://www.sunat.gob.pe/legislacion/superin/2019/anexoVI-114-2019.pdf)
- Comunicación de baja: `RUC-RA-YYYYMMDD-CCCCC` donde YYYYMMDD es la "Fecha de la generación del archivo" y el correlativo es de 1 a 5 dígitos; ej. `20100066603-RA-20110522-1.ZIP` — [SUNAT, Anexo 6 RS 114-2019](https://www.sunat.gob.pe/legislacion/superin/2019/anexoVI-114-2019.pdf)
- Resumen diario: `RUC-RC-YYYYMMDD-CCCCC` (fecha de generación, correlativo 1–5 dígitos); ej. `20100066603-RC-20110522-1.ZIP`; máximo 500 documentos por resumen; desde el 01/01/2018 se envía en bloques de 500 líneas, cada bloque con correlativo distinto; los envíos son complementarios (no sustituyen a los anteriores) — [SUNAT, Anexo 6 RS 114-2019](https://www.sunat.gob.pe/legislacion/superin/2019/anexoVI-114-2019.pdf)
- Lotes (`sendPack`): `RUC-LT-YYYYMMDD-N`, máximo 1000 XML por lote, misma fecha de emisión y mismo RUC, sin numeración duplicada; si un XML falla solo se rechaza ese — [SUNAT, Anexo 6 RS 114-2019](https://www.sunat.gob.pe/legislacion/superin/2019/anexoVI-114-2019.pdf)
- El Manual del Programador muestra que el nombre del ZIP y del XML deben coincidir salvo extensión, y que el CDR viene como `R-<nombre enviado sin extensión>.xml` (ej. `R-20199872761-01-FR92-9882.xml`) — [SUNAT, Manual del Programador](https://cpe.sunat.gob.pe/sites/default/files/inline-files/manual_programador%20%281%29.pdf)
- **[comunidad]** Error 0151: nombre del ZIP incorrecto (el RUC del nombre debe empezar con 1 o 2) — [NECS POS](https://pos.necs.pe/blog/validacion-cpe-sunat-febrero-2026-errores-xml)
- **Contradicción [comunidad]:** una guía de API basada en Greenter afirma que la fecha del identificador RA es la fecha de emisión de los documentos dados de baja — [mintlify yorchavez9 voided documents](https://mintlify.com/yorchavez9/Api-de-facturacion-electronica-sunat-Peru/advanced/voided-documents) [vía resultado de búsqueda]; contradice el anexo oficial que dice "fecha de la generación del archivo" — [SUNAT, Anexo 6 RS 114-2019](https://www.sunat.gob.pe/legislacion/superin/2019/anexoVI-114-2019.pdf)

### Inferences
- En el resumen diario, la fecha de emisión de las boletas va en `cbc:ReferenceDate` y la fecha del nombre RC es la de generación (`cbc:IssueDate`); el POS debe guardar ambas.
- El correlativo RC/RA debe ser único por día y RUC; conviene persistirlo en la BD local para no repetir nombres en reintentos (aunque un resumen rechazado puede reenviarse con el mismo nombre, ver sección 5).

### Gaps
- No se confirmó si SUNAT exige mayúsculas/minúsculas en la extensión (.ZIP vs .zip); los ejemplos SOAP oficiales usan `.zip` en minúsculas y las tablas `.ZIP`.

## 4. Servicios web: endpoints, operaciones, WS-Security, OSE y ¿REST?

### Takeaway
Para facturas, boletas, notas, resúmenes y bajas, el canal SEE-Del Contribuyente sigue siendo **SOAP** (`billService`) con WS-Security UsernameToken (RUC+usuario SOL secundario). SUNAT solo ofrece REST/OAuth2 para la GRE (envío) y para la Consulta Integrada de validez; no se encontró ninguna API REST oficial para enviar facturas/boletas a diciembre 2026. La lista oficial de servicios (PDF fechado 2026-05) confirma los endpoints SOAP.

### Cited Findings
- **Endpoints oficiales (PDF publicado en carpeta 2026-05):**
  - Beta factura/boleta/notas/resúmenes: `https://e-beta.sunat.gob.pe/ol-ti-itcpfegem-beta/billService?wsdl`
  - Beta retenciones/percepciones: `https://e-beta.sunat.gob.pe/ol-ti-itemision-otroscpe-gem-beta/billService?wsdl`
  - Producción factura electrónica: `https://e-factura.sunat.gob.pe/ol-ti-itcpfegem/billService?wsdl`
  - Producción retención y percepción: `https://e-factura.sunat.gob.pe/ol-ti-itemision-otroscpe-gem/billService?wsdl`
  - Consulta de validez: `https://e-factura.sunat.gob.pe/ol-it-wsconsvalidcpe/billValidService?wsdl`
  - Consulta de CDR y estado de envío: `https://e-factura.sunat.gob.pe/ol-it-wsconscpegem/billConsultService?wsdl`
  - Nota: "El 24.05.2019 se actualizó el certificado digital de los Servicios Web del SEE… se le recomienda actualizar las Autoridades de Certificación (CA)" — [SUNAT, Servicios Web disponibles (2026-05)](https://cpe.sunat.gob.pe/sites/default/files/2026-05/Descarga%20aqu%C3%AD%20los%20Servicios%20WEB%20Disponibles%20-%20Incluye%20DDJJ%20de%20Boletos%20a%C3%A9reos.pdf)
- **Operaciones (oficial):** `sendBill` (ZIP con un único XML → devuelve ZIP con CDR, síncrono); `sendSummary` (ZIP con un resumen diario o comunicación de baja → devuelve ticket); `getStatus` (ticket → estado y CDR); `sendPack` (ZIP con varios XML → ticket) — [SUNAT, Anexo 6 RS 114-2019](https://www.sunat.gob.pe/legislacion/superin/2019/anexoVI-114-2019.pdf)
- Envío síncrono: "el servicio web de SUNAT procesa el documento… y responde inmediatamente con una constancia de recepción (CDR)"; asíncrono: "Resumen diario de Boletas de Venta y sus notas… así como la Comunicación de Baja… devolverá un número de ticket" — [SUNAT, Manual del Programador](https://cpe.sunat.gob.pe/sites/default/files/inline-files/manual_programador%20%281%29.pdf)
- Parámetros SOAP: `sendBill`/`sendSummary` reciben `fileName` y `contentFile` (namespace `http://service.sunat.gob.pe`); `getStatus` recibe `ticket` y devuelve `status/statusCode` + `status/content` (ZIP en Base64). Valores de `statusCode`: **0 = Procesó correctamente, 98 = En proceso, 99 = Proceso con errores**; `content` solo viene con 0 o 99 — [SUNAT, Manual del Programador](https://cpe.sunat.gob.pe/sites/default/files/inline-files/manual_programador%20%281%29.pdf)
- `getStatusCdr` (en `billConsultService`, producción): recibe `rucComprobante`, `tipoComprobante` (01, 07, 08), `serieComprobante`, `numeroComprobante`; devuelve `statusCdr/statusCode`, `statusCdr/content` (ZIP con CDR) y `statusCdr/statusMessage`. Para resumen/baja/lotes el CDR se recupera con `getStatus` del ticket — [SUNAT, Manual del Programador](https://cpe.sunat.gob.pe/sites/default/files/inline-files/manual_programador%20%281%29.pdf)
- **WS-Security:** UsernameToken; "se debe concatenar los campos RUC y usuario en el campo Username. La contraseña se consignará en el campo Password"; la clave SOL "Debe ser una clave de tipo secundaria" y "Tener asignado el perfil de 'Envío de documentos electrónicos-Grandes emisores'"; transporte SSL/HTTPS. Ejemplo: `<wsse:Username>20100066603MODDATOS</wsse:Username>` — [SUNAT, Manual del Programador](https://cpe.sunat.gob.pe/sites/default/files/inline-files/manual_programador%20%281%29.pdf)
- Si se usa un PSE, las credenciales WS-Security deben ser las del proveedor — [SUNAT, Anexo 6 RS 114-2019](https://www.sunat.gob.pe/legislacion/superin/2019/anexoVI-114-2019.pdf)
- **Beta:** solo prueba estructuras XML; no requiere certificado registrado en SUNAT; credenciales `Usuario = [RUC]MODDATOS`, `Password: MODDATOS` — [SUNAT, Manual del Programador](https://cpe.sunat.gob.pe/sites/default/files/inline-files/manual_programador%20%281%29.pdf)
- **[comunidad]** No existe `billConsultService` en beta; la consulta de CDR solo está en producción — [resultado de búsqueda sobre endpoints Greenter/SUNAT](https://orientacion.sunat.gob.pe/01-servicios-web-disponibles) (inferencia del buscador, coherente con la lista oficial que solo trae producción)
- **OSE:** el servicio `e-ose.sunat.gob.pe` es de uso exclusivo de los OSE para enviar a SUNAT (los emisores no lo usan); el OSE devuelve en `sendBill` un ZIP con la "CDR - OSE" y en `getStatus` el ZIP con la CDR-OSE — [SUNAT, Manual técnico de operatividad OSE v5.1](https://cpe.sunat.gob.pe/sites/default/files/inline-files/Manual%20tecnico%20de%20operatividad%20OSE%20v5.1.docx%20update%20%281%29.docx); [SUNAT, Anexo XIII-2-C RS 114-2019](https://www.sunat.gob.pe/legislacion/superin/2019/anexoXIII-2-C-114-2019.pdf) [vía resultado de búsqueda]
- **[comunidad]** Implementaciones tipo OSE (p.ej. `beatose` de Greenter) exponen `sendBill`, `sendSummary`, `sendPack`, `getStatus` y `getStatusCdr` con el mismo contrato — [GitHub thegreenter/beatose](https://github.com/thegreenter/beatose) [vía resultado de búsqueda]
- **REST solo para GRE (oficial):** el envío de la GRE se realiza "a través de un servicio REST": POST con ZIP + hash SHA-256 del ZIP y XML → ticket; GET con ticket → JSON con estado y CDR; seguridad OAuth 2.0 con tokens JWT generados con credenciales y Clave SOL — [SUNAT, Anexo RS 123-2022, Anexo 13](https://www.sunat.gob.pe/legislacion/superin/2022/anexo-123-2022.pdf); detalle de flujo token→POST→ticket en `api-cpe.sunat.gob.pe` — [Verifac](https://verifac.pe/blog/gre-api-rest-ticket-cdr-antes-del-traslado/)
- No se encontró fuente que confirme un traslado de facturas/boletas a una API REST de SUNAT en 2026; las "API REST" de facturación encontradas son de terceros (PSE/OSE) — [resultado de búsqueda: sunat-cpe-api, Smart PSE, FactuSmart, etc.](https://github.com/CesarsEren/sunat-cpe-api)

### Inferences
- Para el POS Python: usar `zeep` (o `requests` con sobre SOAP manual) contra `billService`, con cabecera WS-Security UsernameToken en texto plano (PasswordText). El ejemplo oficial usa `contentFile` como `cid:` (adjunto), pero las implementaciones comunitarias envían el ZIP en Base64 dentro del elemento (inferencia; validar en beta).
- Si se opera vía OSE, el contrato SOAP es el mismo (mismas operaciones), cambian la URL del OSE, las credenciales (las que dé el OSE) y el CDR lo firma el OSE.
- Hay que asegurar que el almacén de CAs del cliente confíe en la cadena TLS de SUNAT (aviso de cambio de certificado en 2019).

### Gaps
- No hay URLs públicas genéricas de OSE: cada OSE publica las suyas; no se recopilaron.
- No se verificó el WSDL de `billConsultService` para las operaciones adicionales (`getStatus` por comprobante) ni el comportamiento de `getStatusCdr` para boletas (el manual lista solo 01, 07, 08).

## 5. CDR (Constancia de Recepción) y códigos de respuesta

### Takeaway
El CDR es un `ApplicationResponse` (UBL 2.0) firmado por SUNAT, entregado en ZIP como `R-<nombre>.xml`. Códigos: 0100–999 excepciones de SUNAT, 1000–1999 excepciones de formato del contribuyente (documento "no informado", se corrige y reenvía), 2000–3999 rechazo, 4000+ observaciones (aceptado con advertencias). En facturas/notas un rechazo **quema** la numeración; en resúmenes y bajas no.

### Cited Findings
- Tipos de CDR: CDR-Factura y nota, CDR-Resumen Diario, CDR-Baja, CDR-Resumen de reversión; todos con la misma estructura `ApplicationResponse` UBL 2.0, firmados digitalmente por SUNAT; nombre `R-<archivo enviado sin extensión>.xml` — [SUNAT, Manual del Programador](https://cpe.sunat.gob.pe/sites/default/files/inline-files/manual_programador%20%281%29.pdf)
- Clasificación de códigos (parámetro 742): "Del 0100 al 999 Excepciones propias de SUNAT"; "Del 1000 al 1999 Excepciones (formatos y estructura) propias del contribuyente"; "Del 2000 al 3999 Errores que generan rechazo"; "Del 4000 en adelante Observaciones" — [SUNAT, Manual del Programador](https://cpe.sunat.gob.pe/sites/default/files/inline-files/manual_programador%20%281%29.pdf)
- **Excepciones:** "el documento se considera como no informado, y el emisor deberá corregir el problema para volver a enviar"; el sistema responde como excepción del programa (SOAP Fault con código y descripción), sin CDR — [SUNAT, Manual del Programador](https://cpe.sunat.gob.pe/sites/default/files/inline-files/manual_programador%20%281%29.pdf)
- **Rechazo en facturas y notas:** "la numeración se considera ya utilizada, pero la factura o nota electrónica no es válida… tendrá que generar un nuevo documento… y asignar un nuevo número" — [SUNAT, Manual del Programador](https://cpe.sunat.gob.pe/sites/default/files/inline-files/manual_programador%20%281%29.pdf)
- **Rechazo en resúmenes diarios, comunicación de baja y reversiones:** se rechaza todo el documento, "tampoco se invalidan los números", se corrige y reenvía; "Puede utilizar el mismo nombre de archivo". En lotes, cada documento se valida por separado — [SUNAT, Manual del Programador](https://cpe.sunat.gob.pe/sites/default/files/inline-files/manual_programador%20%281%29.pdf)
- **Observaciones:** "no invalidan el documento… el sistema registrará el comprobante como válido"; CDR "aceptada con advertencias" — [SUNAT, Manual del Programador](https://cpe.sunat.gob.pe/sites/default/files/inline-files/manual_programador%20%281%29.pdf)
- Ejemplos: error 2335 = XML alterado tras la firma (reportado en beta) — [GitHub thegreenter/xmldsig PR #13](https://github.com/thegreenter/xmldsig/pull/13) [comunidad]
- Comunicado SUNAT N° 004-2021: hay códigos de observación sin regla aún (4016, 4017, 4037) y algunos códigos de observación migraron a errores; lista de observaciones por tipo de comprobante en `cpe.sunat.gob.pe/node/88` — [Comunicado N° 004-2021 (copia de tercero)](https://guru-soft.com/wp-content/uploads/2021/06/COMUNICADO_N004-2021_CPE_SUNAT.pdf) [vía resultado de búsqueda]
- La tabla de excepciones del sistema figura como Anexo 6 del manual técnico de operatividad OSE — [SUNAT, Manual técnico OSE v5.1](https://cpe.sunat.gob.pe/sites/default/files/inline-files/Manual%20tecnico%20de%20operatividad%20OSE%20v5.1.docx%20update%20%281%29.docx) [vía resultado de búsqueda]

### Inferences
- Lógica para el POS: (a) SOAP Fault con código 0100–1999 → documento no informado: corregir y reenviar con el **mismo** número; los códigos 0100–999 (lado SUNAT) suelen ser transitorios → reintentar; (b) CDR con `ResponseCode` 2000–3999 → factura/nota anulada de hecho: emitir nuevo comprobante con nuevo número (y en el POS marcar el anterior como rechazado); (c) `ResponseCode` 0 con `cbc:Note` 4000+ → válido, registrar observaciones para corregir en adelante.
- En el CDR, el código y descripción están en `cac:DocumentResponse/cac:Response/cbc:ResponseCode` y `cbc:Description`, y las observaciones en `cbc:Note` (inferencia basada en la estructura `ApplicationResponse`; confirmar con el Anexo 1 del Manual del Programador).
- Con el aplazamiento de la RS 000048-2026 varias observaciones (p.ej. código de producto) pasan a ser errores de rechazo el 1/01/2027: el POS debe tratarlas ya como bloqueantes.

### Gaps
- No se obtuvo el catálogo completo de códigos (está en el Excel de validaciones / "parámetro 742"); no se pudo descargar la versión oficial actual.
- No se extrajo el Anexo 1 del Manual del Programador con las rutas XPath exactas del CDR.

## 6. Boletas: Resumen Diario vs envío individual y flujo asíncrono con ticket

### Takeaway
Las boletas y sus notas pueden informarse por **Resumen Diario** (asíncrono, `sendSummary` + `getStatus`) con estados por línea (catálogo 19: 1 adicionar, 2 modificar, 3 anular) o enviarse **individualmente** por `sendBill` (la nomenclatura oficial lo contempla). Plazo del resumen: el mismo día o hasta el séptimo día calendario siguiente; para envío individual vía OSE, SUNAT indica 5 días calendario.

### Cited Findings
- El Resumen Diario se envía a SUNAT "el día en que se emitieron las boletas de venta electrónicas" o a más tardar hasta el séptimo día calendario siguiente; SUNAT devuelve CDR "ACEPTADA O RECHAZADA" con el motivo — [Orientación SUNAT, Resumen Diario](https://orientacion.sunat.gob.pe/04-resumen-diario-boleta-de-venta-electronica)
- Plazo de 7 días calendario para el resumen según art. 21 de la RS 114-2019/SUNAT [comunidad] — [Nubefact](https://www.nubefact.com/blog/actualizaciones-sunat/resumenes-diarios-envio-correcto-para-cumplir-con-la-sunat) [vía resultado de búsqueda]
- La nomenclatura oficial de envío individual incluye explícitamente "boleta de venta electrónica… enviados individualmente" (`RUC-03-BAAA-N.ZIP`) — [SUNAT, Anexo 6 RS 114-2019](https://www.sunat.gob.pe/legislacion/superin/2019/anexoVI-114-2019.pdf)
- Envío individual de boletas vía OSE: "en la fecha de emisión o hasta cinco (05) días calendario contados desde esa fecha" — [SUNAT, SEE-OSE](https://cpe.sunat.gob.pe/informacion_general/operador_servicios_electronicos) [vía resultado de búsqueda; HTML con 403]
- **Contradicción:** la página de Orientación "Operatividad" (antigua) dice que las boletas no se envían individualmente sino vía Resumen Diario, y que los XML de boletas los conserva el emisor — [Orientación SUNAT, Operatividad](https://orientacion.sunat.gob.pe/3529-operatividad); la normativa técnica posterior (Anexo 6 RS 114-2019) sí prevé el envío individual — [SUNAT, Anexo 6 RS 114-2019](https://www.sunat.gob.pe/legislacion/superin/2019/anexoVI-114-2019.pdf)
- **[comunidad]** Una fuente de 2026 indica envío individual de boletas hasta 5 días calendario y luego solo por resumen diario — [resultado de búsqueda (yo-facturo / tramitesperu)](https://yo-facturo.com/blog/boleta-venta-electronica-como-emitir-peru-2026/)
- Estructura de la línea con `cac:Status/cbc:ConditionCode` (catálogo 19), `cac:BillingReference` para notas que modifican boletas, montos por tipo de operación con `sac:BillingPayment/cbc:InstructionID` (catálogo 11) — [SUNAT, Anexo X RS 114-2019](https://www.sunat.gob.pe/legislacion/superin/2019/anexoX-114-2019.pdf)
- Máximo 500 líneas por resumen; envíos complementarios (varios por día) — [SUNAT, Anexo 6 RS 114-2019](https://www.sunat.gob.pe/legislacion/superin/2019/anexoVI-114-2019.pdf)
- Flujo asíncrono: `sendSummary` → ticket; `getStatus(ticket)` → `statusCode` 98 (en proceso), 0 (CDR disponible) o 99 (procesado con errores, CDR de rechazo) — [SUNAT, Manual del Programador](https://cpe.sunat.gob.pe/sites/default/files/inline-files/manual_programador%20%281%29.pdf)
- Si el resumen es rechazado, "el emisor debe generar un nuevo resumen corrigiendo la información observada" — [Orientación SUNAT, Operatividad](https://orientacion.sunat.gob.pe/3529-operatividad)
- Desde el 1/01/2027 el resumen diario incorpora nuevos campos (tasa IGV, IGV de gratuitas, nombre del adquirente 10.3) y reemplaza el código 05 del catálogo 11 por 06–09 [comunidad] — [Nubefact](https://www.nubefact.com/blog/actualizaciones-sunat/sunat-aplaza-algunas-reglas-de-validacion-para-comprobantes-electronicos-hasta-el-1-de-enero-de-2027)
- Boletas por montos mayores a S/ 700 requieren identificar al adquirente con DNI [comunidad] — [tramitesperu](https://tramitesperu.com/sunat/boleta-venta-electronica/) [vía título de resultado de búsqueda]

### Inferences
- Para un POS con muchas boletas pequeñas, el resumen diario (lotes de hasta 500) es lo más eficiente; el envío individual por `sendBill` da CDR inmediato y simplifica la reconciliación, a costa de más llamadas.
- Hacer polling de `getStatus` con backoff mientras `statusCode`=98; persistir el ticket localmente para reanudar tras cierre de la app.
- No mezclar en un mismo resumen boletas de distintas fechas de emisión: `ReferenceDate` es única por resumen.

### Gaps
- No se encontró el texto oficial vigente que fije el plazo de envío individual de boletas en SEE-Del Contribuyente (solo el dato de 5 días para SEE-OSE).
- No se obtuvo el catálogo 19 oficial con el texto exacto de los estados (1 adicionar, 2 modificar, 3 anulado/anular); los valores se conocen por práctica pero no se descargó el catálogo.

## 7. Comunicación de baja (RA)

### Takeaway
Las facturas y notas asociadas aceptadas se anulan con una Comunicación de Baja (`sendSummary`, asíncrona) dentro de 7 días calendario desde el día siguiente a recibir el CDR aceptado; las boletas se anulan informándolas con estado "anulado" en el Resumen Diario.

### Cited Findings
- Facturas: requieren CDR aceptada; plazo "hasta 7 días calendario, contados desde el día siguiente de haber recibido la CDR-Factura y nota con estado aceptada" — [Orientación SUNAT, Operatividad](https://orientacion.sunat.gob.pe/3529-operatividad)
- Boletas no informadas: 7 días calendario desde el día siguiente a su generación; ya informadas: desde el día siguiente al CDR aceptado del resumen; una misma comunicación puede incluir facturas y boletas solo si son del mismo día — [Orientación SUNAT, Operatividad](https://orientacion.sunat.gob.pe/3529-operatividad) (página antigua)
- Para boletas, la baja se hace dentro de un resumen diario con estado "anulado" — [resultado de búsqueda citando cpe.sunat.gob.pe](https://cpe.sunat.gob.pe/noticias/comprobantes-desde-los-sistemas-del-contribuyente) [HTML con 403]
- `sendSummary` recibe "comunicación de bajas" y devuelve ticket; CDR-Baja vía `getStatus` — [SUNAT, Manual del Programador](https://cpe.sunat.gob.pe/sites/default/files/inline-files/manual_programador%20%281%29.pdf)
- Una comunicación de baja rechazada no invalida números; se corrige y reenvía (puede usar el mismo nombre) — [SUNAT, Manual del Programador](https://cpe.sunat.gob.pe/sites/default/files/inline-files/manual_programador%20%281%29.pdf)
- Motivo de baja: descripción de hasta 100 caracteres (campo `desMotivoBaja` en el formato SFS) — [SUNAT, Anexo 2 RS 182-2016](https://ww3.sunat.gob.pe/legislacion/superin/2016/anexo2-182-2016.pdf) [vía resultado de búsqueda]
- Cambios 2026–2027 en baja [comunidad]: se eliminó ERR-2581 (documentos de SEE-Empresas supervisadas ya no por este receptor) desde 01/08/2026; liquidación de compra: plazo de baja pasa de 7 a 5 días (ERR-2958); desde 1/01/2027 series de 4 caracteres para tipos 25 y 28 en baja (ERR-2310) — [Nubefact](https://www.nubefact.com/blog/actualizaciones-sunat/sunat-aplaza-algunas-reglas-de-validacion-para-comprobantes-electronicos-hasta-el-1-de-enero-de-2027)
- **No confirmado:** un blog afirma que desde el 1/01/2027 las boletas solo se darán de baja vía resumen diario con 7 días desde su generación, citando la RS 000048-2026/SUNAT — [getaluvi](https://getaluvi.com/guias/como-anular-boleta-o-factura-electronica/); el listado de cambios de Nubefact no menciona cambios específicos de baja de boletas — [Nubefact](https://www.nubefact.com/blog/actualizaciones-sunat/sunat-aplaza-algunas-reglas-de-validacion-para-comprobantes-electronicos-hasta-el-1-de-enero-de-2027)

### Inferences
- Regla práctica para el POS: factura/NC/ND aceptadas → RA; boletas (y sus notas) → línea en RC con estado 3; facturas **rechazadas** no se dan de baja (su número ya quedó inutilizado y no son válidas).
- Una alternativa a la baja para corregir montos es la nota de crédito (desde 2027, a un solo comprobante por nota).

### Gaps
- No se obtuvo la estructura oficial de `VoidedDocuments` (namespace, `CustomizationID`, `sac:VoidedDocumentsLine`, `sac:DocumentSerialID`, `sac:DocumentNumberID`, `sac:VoidReasonDescription`); usar la guía/XSD oficial.
- No se confirmó en norma vigente el plazo de baja de facturas (la fuente es la página de Orientación, antigua).

## 8. Representación impresa y código QR

### Takeaway
Desde el 1/01/2019 la representación impresa debe llevar **código QR** (ISO/IEC 18004, nivel de corrección Q, UTF-8, máx. 6×6 cm, parte inferior) con 10 campos separados por `|`: `RUC|TIPO|SERIE|NÚMERO|IGV|TOTAL|FECHA|TIPO DOC ADQ|NÚM DOC ADQ|VALOR RESUMEN`; el valor resumen (DigestValue) puede ponerse fuera del QR. El tipo de documento debe imprimirse como texto ("Factura electrónica") y el RUC con la denominación "RUC".

### Cited Findings
- Simbología: "QR Code 2005 de acuerdo a la Norma ISO/IEC 18004:2006"; no usar Micro QR; corrección de error **Nivel Q**; ancho mínimo de módulo 0,0075 pulgadas (0,190 mm); "Codificación de caracteres UTF8" — [SUNAT, Anexo 6 RS 114-2019](https://www.sunat.gob.pe/legislacion/superin/2019/anexoVI-114-2019.pdf)
- Contenido del QR, en la medida que exista: RUC emisor, tipo de documento, numeración (serie y correlativo), sumatoria IGV, importe total, fecha de emisión, tipo y número de documento del adquirente, valor resumen; orden con separador pipe: `RUC | TIPO DE DOCUMENTO | SERIE | NÚMERO | MTO TOTAL IGV | MTO TOTAL DEL COMPROBANTE | FECHA DE EMISIÓN | TIPO DE DOCUMENTO ADQUIRENTE | NÚMERO DE DOCUMENTO ADQUIRENTE | VALOR RESUMEN`; los datos "con el mismo formato empleado en el comprobante"; "En caso del Valor Resumen, esta información podrá consignarse en la representación impresa, fuera del código QR" — [SUNAT, Anexo 6 RS 114-2019](https://www.sunat.gob.pe/legislacion/superin/2019/anexoVI-114-2019.pdf)
- Impresión del QR: parte inferior, tamaño máximo 6 cm × 6 cm (incluye margen), zona de silencio mínima 1 mm, color negro — [SUNAT, Anexo 6 RS 114-2019](https://www.sunat.gob.pe/legislacion/superin/2019/anexoVI-114-2019.pdf)
- Valor Resumen = "cadena resumen en base 64… Corresponde al valor del elemento `<ds:DigestValue>`" — [SUNAT, Anexo 6 RS 114-2019](https://www.sunat.gob.pe/legislacion/superin/2019/anexoVI-114-2019.pdf)
- PDF417 (alternativa histórica): ISO/IEC 15438:2010, nivel de corrección 5, 11 campos incluyendo `VALOR DE LA FIRMA` (`ds:SignatureValue`), terminando en pipe; máx. 2×6 cm — [SUNAT, Anexo 6 RS 114-2019](https://www.sunat.gob.pe/legislacion/superin/2019/anexoVI-114-2019.pdf)
- Obligatoriedad: se podía colocar "el valor resumen, el código de barras o el código QR… A partir del 1.1.2019 solo se debe colocar el código QR" (SEE-OSE) y "A partir del 1.1.2019, en la representación impresa… se debe colocar el código QR" (SEE-Del contribuyente); la RS 340-2017 amplió el plazo original del 1/01/2018 — [SUNAT, RS 340-2017](https://www.sunat.gob.pe/legislacion/superin/2017/340-2017.pdf); otra fuente indica aplicación desde 1/01/2020 — [GPM Consultores](https://www.gpmconsultores.com/actualidades/sunat-difiere-aplicacion-de-codigos-en-comprobantes-de-pago-y-en-registros-contables) [vía resultado de búsqueda; conflicto no resuelto]
- Campos de la representación impresa (anexo de factura): fecha de emisión ("fecha de emisión"), razón social, nombre comercial si lo tuviera, RUC con la denominación "RUC" seguida del número, y "debe sustituirse el código de tipo de documento por la denominación 'Factura electrónica'"; leyendas según catálogo 52 (p.ej. código 1002 cuando todas las operaciones son gratuitas); monto de redondeo opcional — [SUNAT, Anexo RS 123-2022](https://www.sunat.gob.pe/legislacion/superin/2022/anexo-123-2022.pdf)
- Leyenda "Representación impresa de la factura electrónica" — "Solo en la representación impresa" — [SUNAT, Anexos RS 318-2017](https://www.sunat.gob.pe/legislacion/superin/2017/anexosI-II-III-IV-318-2017.pdf) [vía resultado de búsqueda]
- El anexo de 2022 menciona el código "12 Ticket o cinta emitido por máquina registradora" (en una lista de tipos de documento; no se verificó el contexto exacto). No se encontró en las fuentes revisadas un "formato ticket" específico para la representación impresa del CPE — [SUNAT, Anexo RS 123-2022](https://www.sunat.gob.pe/legislacion/superin/2022/anexo-123-2022.pdf)
- **[comunidad]** Una librería PHP arma el QR con exactamente esos 10 campos en ese orden — [djasoft/sunat-comprobantes](https://root.packagist.org/packages/djasoft/sunat-comprobantes) [vía resultado de búsqueda]

### Inferences
- Imprimir el hash (DigestValue) **no es obligatorio** si va dentro del QR; si se excluye del QR, debe imprimirse aparte. Muchos sistemas lo imprimen en texto igualmente.
- Para ticketera térmica de 58/80 mm, el QR debe caber en ≤ 6 cm con módulo ≥ 0,19 mm (impresoras de 203 dpi: módulo de 2 puntos ≈ 0,25 mm cumple). Usar nivel de corrección Q (`qrcode` en Python: `ERROR_CORRECT_Q`).
- Los montos y fecha en el QR deben usar el formato del XML (p.ej. `2026-12-01`, `118.00`).

### Gaps
- No se obtuvo el texto vigente completo de la norma que lista el contenido mínimo de la representación impresa en SEE-Del Contribuyente (p.ej. obligación de indicar dirección web de consulta); no se verificó si existe un formato de "ticket" específico más allá de que el formato es libre siempre que cumpla el contenido mínimo.

## 9. Consulta de validez del CPE

### Takeaway
Existen dos mecanismos oficiales: el SOAP `billValidService` (producción) y la API REST "Consulta Integrada" `POST https://api.sunat.gob.pe/v1/contribuyente/contribuyentes/{RUC}/validarcomprobante` con token OAuth2 `client_credentials`; el estado del CPE se devuelve en `estadoCp` (0 no existe, 1 aceptado, 2 anulado, 3 autorizado, 4 no autorizado).

### Cited Findings
- SOAP: "WS de consultas de validez y verificación de facturas electrónicas" `https://e-factura.sunat.gob.pe/ol-it-wsconsvalidcpe/billValidService?wsdl` — [SUNAT, Servicios Web disponibles (2026-05)](https://cpe.sunat.gob.pe/sites/default/files/2026-05/Descarga%20aqu%C3%AD%20los%20Servicios%20WEB%20Disponibles%20-%20Incluye%20DDJJ%20de%20Boletos%20a%C3%A9reos.pdf)
- REST Consulta Integrada (Manual v2.0): credenciales generadas en SOL "Empresas / Comprobantes de pago / Consulta de Validez de Comprobantes de Pago / Credenciales de API SUNAT" (registrar aplicación → Id y Clave) — [SUNAT, Manual de Consulta Integrada v2.0](https://cpe.sunat.gob.pe/sites/default/files/inline-files/Manual-de-Consulta-Integrada-de-Comprobante-de-Pago-por-ServicioWEB_v2_0.pdf)
- Token: `POST https://api-seguridad.sunat.gob.pe/v1/clientesextranet/{client_id}/oauth2/token/`, body `x-www-form-urlencoded` con `grant_type=client_credentials`, `scope=https://api.sunat.gob.pe/v1/contribuyente/contribuyentes`, `client_id`, `client_secret`; respuesta `access_token`, `token_type`, `expires_in` (segundos) — [SUNAT, Manual de Consulta Integrada v2.0](https://cpe.sunat.gob.pe/sites/default/files/inline-files/Manual-de-Consulta-Integrada-de-Comprobante-de-Pago-por-ServicioWEB_v2_0.pdf)
- Consulta: `POST https://api.sunat.gob.pe/v1/contribuyente/contribuyentes/{RUC}/validarcomprobante` (RUC de quien consulta), header `Authorization: Bearer <token>`, JSON con `numRuc` (11), `codComp` (an2), `numeroSerie` (an4), `numero` (entero hasta 8), `fechaEmision` (`dd/mm/yyyy`), `monto` (n(8,2), solo para electrónicos); respuesta `success`, `message`, `data.estadoCp`, `data.estadoRuc`, `data.condDomiRuc`, `data.Observaciones`, `errorCode` — [SUNAT, Manual de Consulta Integrada v2.0](https://cpe.sunat.gob.pe/sites/default/files/inline-files/Manual-de-Consulta-Integrada-de-Comprobante-de-Pago-por-ServicioWEB_v2_0.pdf)
- Códigos `estadoCp`: "0" NO EXISTE (no informado), "1" ACEPTADO, "2" ANULADO (comunicado en una baja), "3" AUTORIZADO (imprenta), "4" NO AUTORIZADO; `estadoRuc` 00 activo, 01/02 baja provisional, 03 suspensión temporal, 10/11 baja definitiva/de oficio, 22 inhabilitado; `condDomiRuc` 00 habido, 09 pendiente, 11 por verificar, 12 no habido, 20 no hallado; `codComp`: 01, 03, 04, 07, 08, R1, R7 — [SUNAT, Manual de Consulta Integrada v2.0](https://cpe.sunat.gob.pe/sites/default/files/inline-files/Manual-de-Consulta-Integrada-de-Comprobante-de-Pago-por-ServicioWEB_v2_0.pdf)
- **Diferencia con otros manuales:** otras APIs de SUNAT (SIRE, GRE) usan `grant_type=password` con `username` (RUC+usuario SOL) y `password` contra `https://api-seguridad.sunat.gob.pe/v1/clientessol/{client_id}/oauth2/token/` — [resultado de búsqueda sobre manuales SIRE](https://cpe.sunat.gob.pe/sites/default/files/2026-10/Manual%20de%20servicios%20Web%20Api%20-%20SIRE_Ventas%20v32.pdf)
- `getStatusCdr` en `billConsultService` permite recuperar el CDR de facturas/notas en producción — [SUNAT, Manual del Programador](https://cpe.sunat.gob.pe/sites/default/files/inline-files/manual_programador%20%281%29.pdf)

### Inferences
- El POS puede ofrecer al cliente final la verificación vía portal SUNAT (consulta de validez) y, internamente, usar la Consulta Integrada para conciliar boletas enviadas por resumen (estadoCp=1) o confirmar anulaciones (estadoCp=2).
- Nota: los endpoints `clientesextranet` (consulta integrada) y `clientessol` (GRE/SIRE) son distintos; no reutilizar el mismo flujo de token.

### Gaps
- No se encontraron límites de tasa (rate limits) ni tiempo de expiración típico del token para la Consulta Integrada.
- No se extrajo el WSDL de `billValidService` (operaciones y parámetros).

## 10. Problemas prácticos (redondeo, tolerancias, codificación, namespaces, zona horaria, certificado)

### Takeaway
Los errores más frecuentes vienen de: tasa/IGV mal calculado (tolerancias estrictas desde febrero 2026), códigos de producto SUNAT inválidos, codificación (ISO-8859-1 recomendada oficialmente si hay tildes/ñ; firma con la misma codificación), nombres de archivo mal formados, plazos vencidos y certificados no registrados o vencidos.

### Cited Findings
- Codificación: "En el caso de utilizarse acentos o letras propias del alfabeto español como la eñe, se debe generar el archivo XML con la codificación ISO-8859-1" declarándolo en la primera línea (`<?xml version="1.0" encoding="ISO-8859-1" standalone="no" ?>`); la firma debe generarse con la misma codificación — [SUNAT, Manual del Programador](https://cpe.sunat.gob.pe/sites/default/files/inline-files/manual_programador%20%281%29.pdf); **en contraste** una fuente secundaria afirma que el formato requiere UTF-8 — [etiqcontrol](https://etiqcontrol.com/comprobantes-de-pago-electronicos-guia-sunat/) [comunidad]; el QR sí exige UTF-8 — [SUNAT, Anexo 6 RS 114-2019](https://www.sunat.gob.pe/legislacion/superin/2019/anexoVI-114-2019.pdf)
- Validar contra XSD antes de enviar: "Este proceso denominado 'parseo'… debería realizarse siempre luego de construido un documento electrónico y antes de realizar su envío" — [SUNAT, Manual del Programador](https://cpe.sunat.gob.pe/sites/default/files/inline-files/manual_programador%20%281%29.pdf)
- Tolerancias IGV y tasas 2026 [comunidad]: tasas 00/10.00/10.50 (+18 %), tolerancia "±5", error 3291 y obs. 4290; recomendación: hacer la tasa dependiente de actividad y fecha, redondear IGV a 2 decimales y comprobar base+IGV = total incluyendo descuentos — [NECS POS](https://pos.necs.pe/blog/validacion-cpe-sunat-febrero-2026-errores-xml)
- Código de producto SUNAT de 8 dígitos numéricos ("El Código producto de SUNAT no es válido porque no posee 8 dígitos numéricos") — [Facele](https://facele.pe/resolucion-000048-2026-sunat-cambios-en-facturacion/) [comunidad]; obligatorio desde 1/01/2027 (ERR-3496/3506) — [Nubefact](https://www.nubefact.com/blog/actualizaciones-sunat/sunat-aplaza-algunas-reglas-de-validacion-para-comprobantes-electronicos-hasta-el-1-de-enero-de-2027) [comunidad]
- Hora de emisión `hh:mm:ss` "no mayor a 24:00:00"; fecha `yyyy-mm-dd` — [SUNAT, Anexo RS 123-2022](https://www.sunat.gob.pe/legislacion/superin/2022/anexo-123-2022.pdf)
- Plazo de factura: SUNAT indica "plazo máximo de tres (3) días calendario contado desde el día calendario siguiente a la fecha de emisión"; "Pasado dicho plazo, el documento electrónico será rechazado" (la misma página también menciona 7 días en otra sección, desactualizado) — [Orientación SUNAT, Operatividad](https://orientacion.sunat.gob.pe/3529-operatividad); la FAQ oficial atribuye el plazo de 3 días a la RS 003-2023/SUNAT, desde el 05/01/2023 — [SUNAT, Preguntas frecuentes](https://cpe.sunat.gob.pe/informacion_general/preguntas_frecuentes) [vía resultado de búsqueda; HTML con 403]
- Certificado: debe estar registrado en SOL, vigente y no revocado — [SUNAT, Manual del Programador](https://cpe.sunat.gob.pe/sites/default/files/inline-files/manual_programador%20%281%29.pdf); XML alterado tras firmar → error 2335 — [GitHub thegreenter/xmldsig PR #13](https://github.com/thegreenter/xmldsig/pull/13) [comunidad]
- Certificado TLS de SUNAT actualizado el 24/05/2019: actualizar CAs en los sistemas de emisión — [SUNAT, Servicios Web disponibles (2026-05)](https://cpe.sunat.gob.pe/sites/default/files/2026-05/Descarga%20aqu%C3%AD%20los%20Servicios%20WEB%20Disponibles%20-%20Incluye%20DDJJ%20de%20Boletos%20a%C3%A9reos.pdf)
- Beta solo valida estructura: no garantiza el comportamiento de producción (certificado registrado, usuario secundario con perfil, padrones) — [SUNAT, Manual del Programador](https://cpe.sunat.gob.pe/sites/default/files/inline-files/manual_programador%20%281%29.pdf); los padrones de SUNAT intervienen en la validación de comprobantes [comunidad] — [Verifac, padrones](https://verifac.pe/blog/padrones-sunat-validacion-comprobantes/) [vía resultado de búsqueda]
- Desde 1/01/2027 una NC solo puede modificar un comprobante y no exceder su monto — [Nubefact](https://www.nubefact.com/blog/actualizaciones-sunat/sunat-aplaza-algunas-reglas-de-validacion-para-comprobantes-electronicos-hasta-el-1-de-enero-de-2027) [comunidad]

### Inferences
- Zona horaria: generar `IssueDate`/`IssueTime` en hora de Perú (UTC−5, sin horario de verano) independientemente de la configuración del PC; un PC con zona errónea puede producir fechas "futuras" o fuera de plazo (inferencia, sin fuente específica).
- En Python, usar `Decimal` con `ROUND_HALF_UP` y 2 decimales en totales (los precios unitarios admiten más decimales según el anexo), calcular IGV por línea y totalizar, y validar la suma contra el total antes de firmar.
- Si se usa UTF-8 (lo habitual en librerías modernas), firmar y serializar con exactamente los mismos bytes que se comprimen en el ZIP; cualquier re-serialización (pretty-print, cambio de encoding) después de firmar rompe el digest (→ 2335).
- Programar alertas de vencimiento del certificado PFX (vigencia típica 1–3 años) y del token OAuth2 (`expires_in`).

### Gaps
- No se encontró fuente oficial con la tolerancia exacta de redondeo por línea/total (p.ej. ±1 unidad) ni el listado de códigos asociados (3271, 4288, etc.); está en el Excel de validaciones que no pudo descargarse.
- No hay fuente oficial reciente que confirme que UTF-8 es aceptado sin restricciones (la práctica comunitaria indica que sí; el manual oficial recomienda ISO-8859-1).
- No se verificó el texto de la RS 003-2023/SUNAT (URL de sunat.gob.pe devolvió 404).
