# Opciones para integrar InventaPro (Python + Flet + SQLite, Windows, offline-first) con la facturación electrónica SUNAT: rutas, proveedores, costos y esfuerzo (al 1 de diciembre de 2026)

> Precios y páginas revisados el **01/12/2026**, salvo que se indique otra fecha. "inc. IGV" = el precio incluye el IGV del 18 %; "+ IGV" = hay que sumar el 18 %. Moneda: soles (S/). Las cifras que no pude confirmar en una fuente primaria se marcan como **[no verificado]**.

---

## 1. Ruta A: PSE/OSE con API REST/JSON (el proveedor arma el XML, lo firma, lo envía y devuelve XML, CDR y PDF)

### Takeaway
Para una bodega o ferretería con menos de 500 comprobantes al mes, varios proveedores con API JSON cuestan entre **S/ 0 y S/ 70 al mes**. Nubefact es el más establecido: está autorizado como PSE y como OSE, cobra S/ 70 al mes inc. IGV por hasta 500 documentos, incluye el certificado y tiene una versión "OFFLINE" local. Las opciones más baratas (APISUNAT, Lucode, APIsPERU, Facturalo, FactuSmart) son proveedores pequeños o nuevos, y varios no aparecen por su nombre en el padrón oficial de PSE. Integrar desde Python es sencillo: un POST con JSON y `requests`. El límite principal de esta ruta es que, sin internet, el POS no puede producir el XML firmado, el hash ni el QR, salvo con la versión local de Nubefact.

### Cited Findings

**Contexto: PSE frente a OSE y padrones oficiales**
- El PSE (Proveedor de Servicios Electrónicos) firma con su propio certificado (CDT) los comprobantes de otras empresas. El OSE (Operador de Servicios Electrónicos) valida los comprobantes en lugar de SUNAT. En SEE-Del Contribuyente, el propio contribuyente envía sus comprobantes directamente a SUNAT — [APISUNAT docs, Definiciones](https://docs.apisunat.com/master.md)
- El **padrón de OSE de SUNAT, actualizado al 25/11/2026**, incluye entre otros: Paperless/Sovos (autorizado el 13/09/2017), **Efact S.A.C.** (02/10/2017), Escontech, The Factory HKA, **Digiflow** (estela.com, 09/03/2018), **Bizlinks** (15/06/2018), Acepta Perú, SERES, Telefónica del Perú, Carvajal (02/04/2019), **Nubefact S.A.** (02/04/2019), Conose (09/04/2019), Soft & Net, Siempresoft, Gior Technology, **Pecano Software**, South Consulting Signature (gosocket), Luganis, Factura-X y Core Andina Group — [Padrón OSE SUNAT (PDF)](https://www.sunat.gob.pe/padronesnotificaciones/ose/ose-281217.pdf)
- El **padrón de PSE de SUNAT** que descargué el 01/12/2026 tiene aproximadamente 90 proveedores (conté 89 por expresión regular entre unos 115 RUC presentes en el texto, así que es un recuento aproximado). Las autorizaciones más recientes son del 25/09/2026 y el 20/10/2026. Incluye a Efact (PSE desde el 22/10/2015), Bizlinks (03/02/2016), Nubefact (24/05/2016), Digiflow (18/08/2016), Wally POS (17/12/2019) y Pecano (11/12/2023). **Lucode, APIsPERU, FactuSmart y Consultia Digital (Facturalo) no aparecen por su nombre** en ese padrón — [Padrón PSE SUNAT (PDF)](https://www.sunat.gob.pe/orientacion/padrones/pse/ProveedoresServiciosElectronicos-PSE.pdf)

**Nubefact (PSE y OSE)**
- Precios (página revisada el 01/12/2026):
  - **NUBEFACT ONLINE**: S/ 70.00 al mes (antes S/ 118) o S/ 700 al año, hasta 500 documentos al mes, **IGV incluido**, certificado digital incluido.
  - **INTEGRACIÓN VÍA TXT-JSON (API REST)**: el mismo precio, S/ 70 al mes o S/ 700 al año, hasta 500 documentos al mes, IGV incluido, "sin costo de inicio ni de implementación" y certificado incluido.
  - **VALIDACIÓN XML WEBSERVICE (OSE)**: S/ 40 al mes o S/ 400 al año, hasta 500 documentos al mes.
  - **Reseller OSE**: pago por consumo, con un mínimo de S/ 40 al mes inc. IGV.
  - El precio por documento adicional no se publica; se pide por cotización. No hay plan gratuito de uso: la cuenta demo es gratis y hay garantía de devolución de 7 días.
  - Fuente: [Nubefact Precios](https://www.nubefact.com/precios)
- API:
  - Cada cliente recibe una **RUTA** única (por ejemplo `https://api.nubefact.com/api/v1/<uuid>`; para los revendedores, `https://api.pse.pe/api/v1/...`) y uno o varios **TOKEN**.
  - Todas las llamadas son **POST** con los encabezados `Authorization: <token>` y `Content-Type: application/json`, y la respuesta es inmediata.
  - La cuenta DEMO se crea gratis en nubefact.com/register. Si la opción API no está activa, se pide por ticket.
  - Fuente: [Manual API Nubefact (GRE, Google Doc v1.7 del 01/06/2026)](https://docs.google.com/document/d/1GCmIJNJVmuOD3LC0itdhdTu6260nJBIEmOwFdnIu5II/edit)
- Manual JSON de facturas, boletas y notas (la versión 3.0 del 07/09/2026 es la última de su historial):
  - Operación `generar_comprobante` con `tipo_de_comprobante`: 1 = factura, 2 = boleta, 3 = nota de crédito, 4 = nota de débito.
  - Otras operaciones: `consultar_comprobante`; `generar_anulacion` (devuelve `sunat_ticket_numero`, porque la baja es asíncrona); `consultar_anulacion`.
  - Fuente: [Manual JSON Nubefact (Google Doc; enlace "MANUAL Facturas, Boletas, Notas con archivo JSON" de nubefact.com/integracion)](https://docs.google.com/document/d/1QWWSILBbjd4MDkJl7vCkL2RZvkPh0IC7Wa67BvoYIhA/edit)
- Campos de ese manual relevantes para una bodega o ferretería de Madre de Dios:
  - ICBPER: `impuesto_bolsas` en cada ítem y `total_impuestos_bolsas` en la cabecera.
  - Selva: `bienes_region_selva` y `servicios_region_selva` (booleanos).
  - `tipo_de_igv` 8 = "Exonerado – Operación Onerosa".
  - Contingencia: `generado_por_contingencia`; las series de contingencia deben empezar con "0" y no con F ni B.
  - `fecha_de_emision`: el manual dice "Debe ser la fecha actual".
  - La respuesta trae `codigo_hash`, `cadena_para_codigo_qr`, `aceptada_por_sunat`, `sunat_responsecode` y enlaces o base64 del PDF, el XML y el CDR.
  - Fuente: [Manual JSON Nubefact](https://docs.google.com/document/d/1QWWSILBbjd4MDkJl7vCkL2RZvkPh0IC7Wa67BvoYIhA/edit)
- **Versión OFFLINE de Nubefact**: "Instalamos nuestra aplicación en el servidor o PC de la empresa para que consumas nuestra WEB SERVICE vía LOCALHOST. NO es necesario contar con internet para generar el documento." El mismo manual JSON "funciona para versión ONLINE, OFFLINE y Revendedor" — [Manual JSON Nubefact](https://docs.google.com/document/d/1QWWSILBbjd4MDkJl7vCkL2RZvkPh0IC7Wa67BvoYIhA/edit)
- Nubefact publica ejemplos de código para PHP, C#, Java, VB.NET, VB6, Visual FoxPro y PowerBuilder (no para Python), además de archivos JSON y TXT de ejemplo para operaciones gravadas, gratuitas, exoneradas y de exportación. Para producción hay que dar de alta a Nubefact como PSE u OSE en SOL; tiene manuales para ambos — [Nubefact Integración](https://www.nubefact.com/integracion)
- El SLA de Nubefact fija una disponibilidad del 99.9 % anual para la generación y el envío, con soporte por tickets según criticidad. Advierte que los tiempos pueden verse afectados por la inestabilidad de los servidores de SUNAT — [SLA Nubefact (PDF)](https://repositorio.nubefact.com/doc/6bdcfa.pdf) (dato tomado del resumen de búsqueda; no abrí el PDF).

**APISUNAT (apisunat.com): servicio SEE-Del Contribuyente en la nube; firma con el CDT del cliente y no es PSE por defecto**
- Precios (documento "ANEXO I - PRECIOS GENERALES", **válido desde el 01/01/2023**, que "se actualiza cada mes"; **[posiblemente desactualizado]**). Todos los montos son **sin IGV**:
  - Afiliación S/ 0 (precio normal S/ 50).
  - Por documento: **S/ 0.05** del 0 al 1000, S/ 0.03 del 1001 al 2000, S/ 0.01 desde el 2001. Se cobra lo mismo por API, apps o plugins; por ejemplo, 1000 documentos = S/ 50 + IGV.
  - **Tarifa mínima de S/ 5 al mes**.
  - Validación OSE opcional: S/ 0.01 por documento.
  - CDT: S/ 100 por 1 año, S/ 170 por 2 años, S/ 240 por 3 años (Nuevo RUS: S/ 50).
  - Fuente: [Precios APISUNAT (Google Doc, redirigido desde apisunat.com/precios)](https://docs.google.com/document/d/1ky2XwWkBOyl1Lh7YT8yjYP46tHNtu0LJqINhHYY6NME/)
- Documentos que admite: 01 factura, 03 boleta, 04 liquidación de compra, 07 nota de crédito, 08 nota de débito, 09 y 31 GRE, **RA comunicación de baja** y RR reversión. APISUNAT se describe a sí mismo como un "Sistema de Emisión Electrónica ... SEE - Del Contribuyente" — [APISUNAT docs](https://docs.apisunat.com/master.md)
- Tiene dos ambientes, DESARROLLO (sandbox, sin firma) y PRODUCCIÓN. Para pasar a producción hay que subir el **CDT propio**, un **usuario secundario SOL** y las credenciales GRE, y no se puede volver a DESARROLLO — [Pase a producción](https://docs.apisunat.com/otras-guias/pase-a-produccion.md); el CDT puede ser el gratuito de SUNAT — [CDT](https://docs.apisunat.com/otras-guias/pase-a-produccion/certificado-digital-tributario-cdt.md)
- API:
  - `POST /personas/v1/sendBill` con `personaId`, `personaToken`, `fileName` (RUC-TT-SSSS-CCCCCCCC) y `documentBody`. La anulación devuelve `status: PENDIENTE`. `lastDocument` sugiere el siguiente correlativo — [/personas](https://docs.apisunat.com/api-rest/personas.md)
  - El `documentBody` "se construye según las Reglas de Validación CPE de SUNAT siguiendo el estándar UBL", es decir, es un UBL expresado en JSON y no un JSON simplificado — [documentBody](https://docs.apisunat.com/api-rest/personas/documentbody.md)
- El último registro del changelog público de su aplicación web es la versión 1.79.0, del 27/11/2024 — [índice de docs (llms.txt)](https://docs.apisunat.com/llms.txt)

**Lucode (lucode.pe): se presenta como PSE**
- Planes mensuales **inc. IGV**: Free (20 comprobantes), S/ 8 (100), S/ 15 (200), S/ 21 (300), S/ 26 (400), **S/ 30 (500)**, S/ 33 (600) y S/ 35 (700). Incluye CDT, varios RUC sin costo y un ambiente de pruebas gratuito y permanente — [Lucode API](https://lucode.pe/sunat/api-facturacion-electronica)
- Funcionamiento:
  - No hace falta certificado: basta autorizar a Lucode como PSE en el portal SUNAT. La autenticación es por token.
  - Ofrece un "plan de contingencia": si SUNAT está saturada, genera tareas asíncronas que reintentan el envío.
  - Admite factura, boleta, ticket, GRE, notas de crédito y notas de débito.
  - Fuente: [Lucode API](https://lucode.pe/sunat/api-facturacion-electronica)

**APIsPERU (apisperu.com)**
- Plan Gratis de S/ 0 con 200 comprobantes al mes y sin soporte. Plan **Premium de S/ 25 al mes por empresa, con comprobantes ilimitados** y soporte por WhatsApp (anual: S/ 250). **Los precios no incluyen IGV**. Dice tener "2,000+ empresas" y ofrece la herramienta "Certificado de prueba SUNAT Beta" — [APIsPERU Facturación](https://apisperu.com/servicios/facturacion)

**Facturalo (facturalo.pe; Consultia Digital S.A.C., RUC 20614694557, Lambayeque)**
- Firma como PSE (sin certificado del cliente). Planes:
  - Plan Gratis de 20 comprobantes al mes, desde la consola y **sin API de producción**.
  - **Básico: S/ 29 + IGV, 300 comprobantes**; Pro: S/ 49 + IGV, 500; Negocio: S/ 99 + IGV, 2000.
  - Cada comprobante adicional cuesta S/ 0.10 + IGV.
  - Fuente: [Facturalo](https://www.facturalo.pe/)
- Funciones:
  - API REST JSON con demo y producción en la misma URL; en demo firma con un certificado de pruebas propio.
  - Webhooks firmados con HMAC-SHA256, PDF A4 y ticket de 58/80 mm, y ejemplo de boleta con ICBPER.
  - Para producción se "activa el PSE con tu Clave SOL".
  - Afirma tener "+15,000 comprobantes aceptados ... al 1 de diciembre de 2026", lo que indica un volumen pequeño.
  - Fuente: [Facturalo](https://www.facturalo.pe/)

**FactuSmart (factusmart.pe)**
- Modo de prueba gratis (200 al día contra SUNAT beta), 50 comprobantes gratis en producción, **desde S/ 29 al mes + IGV**, en prepago.
- **SDK oficial de Python** (además de PHP, Node, Java y C#).
- Firma con **tu certificado** o, aparte, con un servicio PSE ("Smart PSE"). Según la página, "La mayoría de RUCs ya tiene certificado gratis de SUNAT".
- En facturas, boletas y notas, la respuesta de SUNAT llega en la misma llamada; las anulaciones se siguen por consulta de estado.
- Fuente: [FactuSmart API](https://factusmart.pe/api-facturacion-electronica/). El repositorio del SDK es `factusmart/factusmart-python` (actualizado el 21/11/2026) — [GitHub](https://github.com/factusmart/factusmart-python)

**Sistema Facturación Perú (sistemafacturacionperu.com)**
- Tarifa anual desde **S/ 37 al mes + IGV**. La API v1 se incluye "desde el Plan PRO". Para socios, bolsas prepago desde **S/ 0.048 por comprobante**.
- Modo de pruebas contra SUNAT beta, OpenAPI 3.1, colección de Postman, webhooks firmados, OAuth2 + PKCE y ejemplos en Python. Su documentación explica la diferencia entre "resumen diario y envío directo".
- Vende certificado digital a S/ 259 al año, IGV incluido.
- Fuente: [SFP Desarrolladores](https://www.sistemafacturacionperu.com/desarrolladores/)

**FacturaLibre (facturalibre.org)**
- API REST JSON con firma PSE (sin certificado), "validación OSE o SUNAT", reenvío automático de pendientes, anulación de facturas, boletas y resumen, y documentación en Postman. No vi precios en la página — [FacturaLibre API](https://facturalibre.org/api-de-facturacion-electronica-peru/)

**OSE y PSE corporativos (Bizlinks, Efact, Digiflow)**
- Bizlinks es OSE y PSE y no publica precios ("¡Cotizar ahora!").
  - Dice resolver el 86 % de los requerimientos de soporte en menos de 2 horas y tener un 95 % de satisfacción (julio a diciembre de 2024); son datos que publica la propia empresa.
  - Alegra aparece como cliente OSE en un testimonio.
  - Fuente: [Bizlinks](https://bizlinks.com.pe/)
- Efact (efact.pe) y Digiflow/Estela aparecen como OSE y PSE en los padrones oficiales ([OSE](https://www.sunat.gob.pe/padronesnotificaciones/ose/ose-281217.pdf), [PSE](https://www.sunat.gob.pe/orientacion/padrones/pse/ProveedoresServiciosElectronicos-PSE.pdf)). No encontré precios públicos para ninguno de los dos; la búsqueda específica no devolvió nada — [búsqueda sin resultados relevantes](https://www.b2brouter.net/es/b2brouter-top-10-de-soluciones-de-facturacion-electronica/)

**Tabla resumen para unos 300 a 500 comprobantes al mes (precios al 01/12/2026)**

| Proveedor | Modelo | ¿Certificado propio? | Precio aprox. para unos 500/mes | Sandbox | Fuente |
|---|---|---|---|---|---|
| Nubefact | PSE + OSE autorizado | No (incluido) | S/ 70 inc. IGV (≤500) | Cuenta DEMO gratis | [precios](https://www.nubefact.com/precios) |
| APISUNAT | SEE-Del Contribuyente en la nube | Sí (CDT del cliente) | 500 × S/ 0.05 = S/ 25 + IGV (mínimo S/ 5 + IGV) [lista de 2023] | DESARROLLO | [precios](https://docs.google.com/document/d/1ky2XwWkBOyl1Lh7YT8yjYP46tHNtu0LJqINhHYY6NME/) |
| Lucode | PSE (no figura por nombre en el padrón) | No | S/ 30 inc. IGV | Sí, permanente | [lucode](https://lucode.pe/sunat/api-facturacion-electronica) |
| APIsPERU | No especificado | No especificado (ofrece cert. de prueba beta) | S/ 25 + IGV, ilimitado (o gratis hasta 200) | Sí | [apisperu](https://apisperu.com/servicios/facturacion) |
| Facturalo | PSE (no figura por nombre en el padrón) | No | S/ 49 + IGV (500) / S/ 29 + IGV (300) | Demo | [facturalo](https://www.facturalo.pe/) |
| FactuSmart | API; el PSE es un servicio aparte | Sí (o PSE aparte) | Desde S/ 29 + IGV | Sí (beta) | [factusmart](https://factusmart.pe/api-facturacion-electronica/) |
| Sist. Facturación Perú | API (plan PRO) | No especificado | Desde S/ 37 + IGV al mes (anual); API desde plan PRO | Sí | [sfp](https://www.sistemafacturacionperu.com/desarrolladores/) |
| Bizlinks / Efact / Digiflow | OSE + PSE | Varía | Por cotización | No determinado | [bizlinks](https://bizlinks.com.pe/) |

### Inferences
- Para InventaPro, la integración por API se reduce a un módulo que transforma la venta de SQLite al JSON del proveedor, la envía con `requests.post(...)` y guarda la respuesta. Calculo entre **1 y 3 semanas** de desarrollo: mapeo de afectaciones IGV y ICBPER, series, notas de crédito, anulaciones, cola de reintentos e impresión del ticket. Es una estimación propia.
- Nubefact es la opción de menor riesgo institucional: es PSE desde 2016 y OSE desde 2019, tiene un manual JSON maduro con campos para selva, exoneración, ICBPER y contingencia, y una versión OFFLINE. Es, sin embargo, unas 2 a 3 veces más cara que las opciones pequeñas.
- Los proveedores más baratos (Lucode, APIsPERU, Facturalo) no aparecen por su nombre en el padrón de PSE. Probablemente revenden la firma de un PSE autorizado o operan con otra razón social. Antes de contratar conviene pedir el RUC del PSE que firma y comprobarlo en el padrón.
- APISUNAT y FactuSmart no son "PSE puro": requieren el CDT del cliente. Como SUNAT entrega el CDT gratis (ver la sección 3), esto no añade costo, pero sí trámite.
- Ninguna API en la nube permite emitir el comprobante válido (con hash y QR) sin internet. Para un POS offline-first hace falta: (a) la versión OFFLINE de Nubefact; (b) encolar y emitir más tarde, si el proveedor acepta fechas anteriores; o (c) usar comprobantes de contingencia impresos (ver la sección 4).

### Gaps
- No encontré los precios públicos de Efact, Digiflow, Bizlinks ni de otros OSE corporativos (Carvajal, The Factory HKA, Pecano): todos venden por cotización.
- No encontré el precio de la **versión OFFLINE de Nubefact** ni sus requisitos técnicos (sistema operativo, base de datos, cómo sincroniza con SUNAT).
- No pude confirmar si cada proveedor acepta `fecha_de_emision` de días anteriores, dentro de los 3 días para facturas y los 7 para boletas. Nubefact dice "debe ser la fecha actual" para el envío normal.
- No verifiqué si los proveedores pequeños tratan bien las boletas exoneradas en la Amazonía (tipo de afectación 20 más la leyenda 2001). Solo Nubefact documenta campos explícitos para ello.
- La lista de precios de APISUNAT es de 2023. No hallé una versión de 2026.
- No pude confirmar la razón social y el RUC del PSE detrás de Lucode, APIsPERU, Facturalo y FactuSmart (Smart PSE).

---

## 2. Ruta B: software gratuito de SUNAT, SEE-Facturador SUNAT (SFS), con SEE-SOL y App Emprender como respaldo

### Takeaway
El SFS sigue vigente y actualizado en 2026: SUNAT publicó el instalador **SFS v2.4** en junio de 2026, y la RS 000048-2026 modifica su norma (RS 182-2016). Se integra con un sistema propio dejando archivos **TXT (separados por "|"), JSON o XML** en su carpeta `DATA`. El SFS firma con el CDT del contribuyente, guardado en la carpeta `CERT`. Requiere Java (JDK 1.8 o superior) y una instalación local. Genera el comprobante sin internet y lo envía cuando hay conexión. Es gratis, pero operar e integrar la "bandeja" es frágil. SEE-SOL (web) y la App Emprender (celular) son respaldos manuales gratuitos, sin integración.

### Cited Findings
- El PDF oficial "Instaladores del Sistema Facturador SUNAT" está publicado en una carpeta de **junio de 2026** (`/files/2026-06/`). Indica **"SFS v 2.4"**, con descarga en `http://www2.sunat.gob.pe/facturador/SFS_v-2.4.zip`, y la estructura de los archivos en "AnexosIyII_Formato1.5.xlsx" — [Instalador SFS (PDF, SUNAT)](https://cpe.sunat.gob.pe/sites/default/files/2026-06/Instalador%20del%20Sistema%20Facturador.pdf)
- Las especificaciones técnicas de instalación de SUNAT piden instalar **JDK 1.8 o superior**, configurar `JAVA_HOME` y el PATH, y descargar "SFS_v1.3.3 o última versión vigente" — [Especificaciones Técnicas de Instalación (SUNAT)](https://cpe.sunat.gob.pe/sites/default/files/inline-files/Especificaciones%20T%C3%A9cnicas%20de%20Instalaci%C3%B3n%20(1).pdf) (según el resumen de búsqueda; el portal cpe.sunat.gob.pe me devolvió 403). Una guía de terceros recomienda específicamente **JDK 8u202** por problemas de compatibilidad con versiones recientes de Java; es una recomendación de la comunidad, no de SUNAT — [llama.pe](https://llama.pe/facturador-sunat-see-sfs-certificado-digital)
- Flujo oficial:
  - Generar el comprobante en TXT, JSON o XML y grabarlo en la carpeta **DATA** según la estructura de SUNAT.
  - Cargar el certificado digital en la carpeta **CERT**; ese certificado debe estar registrado también en SUNAT Operaciones en Línea.
  - Fuente: [SUNAT, página del Facturador SUNAT](https://cpe.sunat.gob.pe/sistema_emision/facturador_sunat) (contenido tomado del resumen de búsqueda; acceso directo bloqueado con 403)
- El Anexo XI de la RS 114-2019 indica que el Facturador acepta archivos de texto en 3 formatos: separados por pipes ("|"), JSON o XML — [Anexo XI RS 114-2019](https://www.sunat.gob.pe/legislacion/superin/2019/anexoXI-114-2019.pdf)
- Las guías antiguas (v1.2) describen descomprimir Jetty y data0, iniciar con `iniciarSistema.bat` y abrir la bandeja con `abrirBandeja.bat`. El SFS **no necesita internet para generar** el comprobante, pero sí para enviarlo a SUNAT — [Noticiero Contable](https://noticierocontable.com/facturador-sunat/); [SUNAT Orientación, requisitos](https://orientacion.sunat.gob.pe/6785-03-requisitos-para-su-uso) (según los resúmenes de búsqueda)
- La **RS 000048-2026/SUNAT (art. 10)** modifica la RS 182-2016 (SEE-SFS): la comunicación de baja "es enviada a la SUNAT a través de la aplicación SFS a más tardar hasta el séptimo día calendario". Esto confirma que el SFS sigue siendo un sistema regulado y vigente en 2026 — [RS 000048-2026 (PDF)](https://www.sunat.gob.pe/legislacion/superin/2026/000048-2026.pdf)
- La RS 000075-2026 enumera el SEE vigente: "SEE-SOL, el SEE-Del contribuyente, el SEE-Facturador SUNAT (SFS) y el SEE-OSE" — [RS 000075-2026 (PDF)](https://www.sunat.gob.pe/legislacion/superin/2026/000075-2026.pdf)
- Hay un repositorio PHP de terceros (F72X) con una clase `FSInputGenerator` que escribe archivos para la carpeta DATA del SFS (cabecera y detalle separados por "|"). Es un ejemplo de integración por archivos — [F72X FSInputGenerator](https://scrutinizer-ci.com/g/jDelta/F72X/code-structure/master/class/F72X%5CTools%5CFSInputGenerator)
- **App Emprender**:
  - Es una app gratuita de SUNAT ("Emprender SUNAT", en Google Play y App Store) para emitir boletas, facturas y notas de crédito y débito desde el celular con Clave SOL.
  - Está dirigida a emprendedores que, "por su frecuencia de emisión de comprobantes de pago, no requieren de un operador de servicios".
  - Fuentes: [SUNAT Emprender](https://emprender.sunat.gob.pe/acciones-contribuyente/formalizacion/app-emprender); [Gestión](https://gestion.pe/economia/mas-de-336000-emprendedores-ya-pueden-emitir-comprobantes-de-pago-electronicos-desde-un-celular-noticia/) (según el resumen de búsqueda)
- **SEE-SOL** es el portal web gratuito de SUNAT con Clave SOL — [SUNAT SEE-SOL](https://cpe.sunat.gob.pe/sistema_emision/see_sol). La normativa de 2026 lo usa también para la declaración jurada informativa de los comprobantes impresos emitidos en contingencia — [RS 000048-2026](https://www.sunat.gob.pe/legislacion/superin/2026/000048-2026.pdf)

### Inferences
- Para InventaPro, integrar el SFS significa escribir archivos TXT o JSON con el formato de "AnexosIyII_Formato1.5.xlsx" en la carpeta DATA y luego leer el estado y el XML/CDR que genera el SFS. Hay que distribuir e instalar Java 8, Jetty y el SFS en cada PC, y mantener corriendo el servicio local. Es gratis y firma localmente, lo que sirve para trabajar offline, pero agrega una pieza Java que el desarrollador no controla y cuyos formatos cambian con cada versión (de 1.3.x a 2.4).
- El SFS conviene si el negocio no quiere pagar mensualidad y el desarrollador acepta mantener esa integración por archivos. Si se va a firmar localmente de todos modos, la Ruta C da más control dentro del mismo Python.
- SEE-SOL y App Emprender no sirven para integrar InventaPro, pero son el **respaldo manual** razonable: si el PC del POS falla, se emite la boleta o factura desde el celular o la web.

### Gaps
- No pude abrir la página oficial del SFS ni sus manuales en cpe.sunat.gob.pe, porque el sitio bloquea los accesos automatizados con Cloudflare (403). Por eso no confirmé:
  - las novedades de v2.x frente a 1.3.x;
  - el requisito exacto de Java en v2.4;
  - si sigue usando Jetty y el puerto local;
  - si el formato JSON cambió;
  - los límites de volumen;
  - si admite varios RUC por instalación;
  - cómo maneja los resúmenes diarios de boletas.
- Vi el título de un documento de SUNAT, "Pasos para corregir la versión 7.0 que no permite validar archivos – instalaciones anteriores al 05/02/2026" ([enlace](https://cpe.sunat.gob.pe/sites/default/files/inline-files/Pasos%20para%20corregir%20la%20versi%C3%B3n%207_REV%201_1.docx)), pero no verifiqué a qué aplicativo corresponde.
- No hallé un límite numérico oficial de comprobantes ni de ingresos para usar App Emprender o SEE-SOL.

---

## 3. Ruta C: implementar SEE-Del Contribuyente directamente en Python

### Takeaway
Un contribuyente pequeño **puede enviar directamente a SUNAT** (SEE-Del Contribuyente) sin OSE. El OSE es obligatorio solo para ciertos PRICO (300 UIT o más) o para quienes SUNAT designe individualmente. El certificado es **gratis**: SUNAT entrega el CDT hasta el 31/12/2027, con 3 años de vigencia. Técnicamente se necesitan `lxml` (UBL 2.1), `signxml` o `xmlsec` (XMLDSig RSA-SHA256), `zeep` o `requests` (SOAP `sendBill`, `sendSummary` y `getStatus`) y `qrcode`. El ecosistema Python es **inmaduro**: hay paquetes de 2026 con 1 a 4 estrellas y un solo mantenedor. La referencia sólida es **Greenter (PHP)**. Es la ruta más barata en dinero, la más costosa en esfuerzo y la que más mantenimiento exige, porque SUNAT cambia sus reglas de validación varias veces al año.

### Cited Findings
**Marco legal y costos**
- Quiénes deben usar OSE:
  - Los emisores que al 31/12/2024 eran PRICO y tuvieron ingresos en 2023 de **300 UIT o más** (unos S/ 1 545 000) deben emitir mediante OSE (o SEE-SOL) desde el 01/07/2025, según la RS 044-2019 — [Nubefact blog, 24/06/2025](https://www.nubefact.com/blog/actualizaciones-sunat/pricos-2025-sunat-los-obliga-a-contratar-un-ose-desde-julio)
  - SUNAT también puede designar individualmente a quienes deban usar OSE, y un contribuyente que no es PRICO ni fue designado puede, en principio, usar SEE-Del Contribuyente — [Alegra blog](https://blog.alegra.com/peru/ose-operador-de-servicios-electronicos/); [SUNAT OSE](https://cpe.sunat.gob.pe/aliados/ose) (según el resumen de búsqueda)
- **CDT gratuito**:
  - SUNAT facilita gratuitamente el Certificado Digital Tributario **hasta el 31/12/2027**, con **3 años de vigencia**.
  - Se pide en SOL (Empresas → Comprobantes de pago → Certificado Digital Tributario).
  - Sirve para SEE-Del Contribuyente, SFS u OSE y solo para firmar comprobantes electrónicos.
  - Fuente: [SUNAT CDT](https://cpe.sunat.gob.pe/certificado-digital-tributario) (según el resumen de búsqueda; el sitio bloquea el acceso directo)
  - APISUNAT confirma la opción gratuita ("emitido por RENIEC gratuitamente para el contribuyente") — [APISUNAT CDT](https://docs.apisunat.com/otras-guias/pase-a-produccion/certificado-digital-tributario-cdt.md)
  - Precio de mercado de un certificado pagado: S/ 259 al año, IGV incluido ([SFP](https://www.sistemafacturacionperu.com/desarrolladores/)), o S/ 100 + IGV al año ([APISUNAT, lista de 2023](https://docs.google.com/document/d/1ky2XwWkBOyl1Lh7YT8yjYP46tHNtu0LJqINhHYY6NME/))
- La RS 000075-2026 (29/04/2026) establece que quienes se inscriban en el RUC en el MYPE Tributario, el RER o el Régimen General son emisores electrónicos **desde el día de su inscripción**, y quienes dejen el Nuevo RUS, desde el mes siguiente — [RS 000075-2026](https://www.sunat.gob.pe/legislacion/superin/2026/000075-2026.pdf); está vigente desde el 01/06/2026 según [El Peruano, 25/05/2026](https://elperuano.pe/noticia/296489-sin-marcha-blanca-sunat-exige-facturacion-electronica-desde-el-primer-dia)

**Endpoints y protocolo**
- SOAP `billService` de beta: `https://e-beta.sunat.gob.pe/ol-ti-itcpfegem-beta/billService`. Las credenciales beta de prueba son `RUC+MODDATOS` / `moddatos` — [Lycet README](https://github.com/giansalex/lycet)
- Producción: `e-factura.sunat.gob.pe` para comprobantes y la REST "Nueva GRE" en `api-cpe.sunat.gob.pe` para guías — [SIS-Facturador README](https://github.com/userDKX/SIS-Facturador)
- `sendSummary` (resumen diario y bajas) devuelve un **ticket**, que luego se consulta con `getStatus` para obtener el CDR — [Greenter FeSunat](https://scrutinizer-ci.com/g/giansalex/greenter/inspections/8ca13f02-3fa8-4698-893a-bbb973590c7e/code-structure/class/Greenter%5CWs%5CServices%5CFeSunat); [SUNAT Servicios web disponibles](https://orientacion.sunat.gob.pe/01-servicios-web-disponibles)

**Librerías base de Python (estado en PyPI al 01/12/2026)**
- `lxml` 6.2.1 (29/11/2026), `signxml` 5.3.1 (22/11/2026; XML Signature y XAdES), `xmlsec` 1.3.18 (29/10/2026) y `zeep` 4.3.3 (18/06/2026; cliente SOAP). Todas están activamente mantenidas — [lxml](https://pypi.org/project/lxml/), [signxml](https://pypi.org/project/signxml/), [xmlsec](https://pypi.org/project/xmlsec/), [zeep](https://pypi.org/project/zeep/)

**Proyectos Python específicos de SUNAT (todos nuevos y poco adoptados)**
- **`sunat-py`** 0.5.0, MIT:
  - Solo 2 versiones publicadas (11/05 y 15/05/2026).
  - Builders UBL 2.1 para factura, boleta, NC, ND, GRE, baja y resumen; firma con `signxml`; SOAP con `zeep`.
  - Repositorio `userDKX/SIS-Facturador`: **4 estrellas**, creado el 08/05/2026, último push el 18/05/2026.
  - El README declara envíos aceptados en producción (boleta, factura, NC, ND, resumen RC y baja RA) en mayo de 2026.
  - Fuentes: [PyPI sunat-py](https://pypi.org/project/sunat-py/); [GitHub SIS-Facturador](https://github.com/userDKX/SIS-Facturador)
- **`openubl`** 1.1.0: 9 versiones publicadas entre el 11/06 y el 14/06/2026. Genera, firma y valida UBL 2.1 para SUNAT. El repositorio `darvin2c/openUBL` tiene 1 estrella — [PyPI openubl](https://pypi.org/project/openubl/); [GitHub openUBL](https://github.com/darvin2c/openUBL)
- **`xfep-xml`, `xfep-sign` y `xfep-ws`** 0.1.0 (Apache-2.0): una sola versión, del 17/04/2026. UBL 2.1, firma XMLDSig con .p12/.pfx (exc-c14n, RSA-SHA256) y cliente SOAP/REST. El repositorio tiene 1 estrella — [PyPI xfep-xml](https://pypi.org/project/xfep-xml/); [PyPI xfep-sign](https://pypi.org/project/xfep-sign/); [GitHub xfep-ws](https://github.com/xpertik/xfep-ws)
- Una búsqueda en GitHub de repositorios Python con "sunat" devuelve unos 275 resultados. La mayoría son de consultas, RPA o SIRE. Los de facturación tienen entre 0 y 4 estrellas. Hay localizaciones de Odoo con UBL 2.1 (por ejemplo `martinezint/odoo18-peru-localization`, 3 estrellas) que pueden servir como código de referencia — [GitHub API search](https://api.github.com/search/repositories?q=sunat+facturacion+language:python&sort=stars)

**Implementación de referencia (PHP)**
- **Greenter**: 378 estrellas, licencia MIT, último push el **01/12/2026**. Genera UBL, firma, envía a SUNAT y procesa el CDR. Requiere PHP 8.1 o superior con las extensiones soap, zlib, openssl y curl — [GitHub Greenter](https://github.com/thegreenter/greenter)
- **Lycet**: 106 estrellas, último push el 27/11/2026. Es una **API REST sobre Greenter** pensada para usarse desde otros lenguajes. Requiere PHP 7.4 o superior, wkhtmltopdf y el certificado en PEM — [GitHub Lycet](https://github.com/giansalex/lycet)
- OpenInvoicePeru (C#) está **archivado**; su último push fue en 2022 — [GitHub openinvoiceperu](https://github.com/erickorlando/openinvoiceperu)

**Carga de mantenimiento: cambios de SUNAT en 2026 y 2027**
- Nubefact (27/11/2026) informa nuevas reglas de validación **vigentes desde el 01/01/2027**: ERR-3504, OBS-4019 (la tolerancia del IGV en el resumen diario baja a 1 sol), ERR-2993, ERR-3291, ERR-3279, OBS-4310 y otras. Se deben al cambio de la tasa al 15 % para las MYPE de hoteles. Nubefact añade que "se suman a las reglas de validación comunicadas anteriormente durante el 2026" (incluidas las de GRE desde el 01/06/2026) — [Nubefact blog](https://www.nubefact.com/blog/actualizaciones-sunat/sunat-nuevas-reglas-de-validacion-para-comprobantes-electronicos-actualizado-al-25-11-2026)
- La RS 000143-2026 (29/07/2026) **posterga** la entrada en vigor de la RS 000048-2026, que trae nuevas validaciones, catálogos y cambios técnicos del SEE, del 01/08/2026 al **01/01/2027**. Las nuevas designaciones pasan al 01/04/2027 — [RS 000143-2026](https://www.sunat.gob.pe/legislacion/superin/2026/000143-2026.pdf); [Edicom, 14/08/2026](https://edicomgroup.com/es/blog/como-es-la-factura-electronica-peru)

### Inferences
- **Esfuerzo estimado (propio):** para factura, boleta, NC, baja y resumen diario con ICBPER y exoneración amazónica, calculo **6 a 12 semanas** de una persona hasta la homologación práctica en beta y producción, y luego unos días por cada cambio de reglas de SUNAT (varios al año). Las partes difíciles son la firma XMLDSig exacta (canonicalización, `ds:Signature` dentro de `ext:UBLExtensions`), los cálculos de totales que SUNAT valida al céntimo, los catálogos y el flujo asíncrono de resúmenes y bajas con tickets.
- Ventaja real para el caso offline-first: todo ocurre **dentro del mismo proceso Python y en el mismo PC**. El XML se firma localmente, el hash y el QR se generan al vender, y los envíos se encolan en SQLite para mandarlos cuando vuelva internet. No hay costo mensual: el CDT es gratis y SUNAT no cobra.
- Riesgos:
  - Los paquetes Python existentes tienen un solo autor, pocas semanas de historia y casi nula adopción. Sirven como referencia o punto de partida, no como dependencia crítica; si se usan, conviene fijar la versión y hacer un fork.
  - La disponibilidad del servicio de SUNAT es la del propio SUNAT, sin el reintento ni el soporte de un PSE.
  - El desarrollador asume la responsabilidad legal y técnica de cada rechazo.
- Hay una alternativa híbrida: ejecutar Lycet (PHP) como servicio local. Daría firma offline con un motor maduro, pero obliga a instalar PHP, la extensión soap y wkhtmltopdf en el Windows del cliente, una complejidad parecida a la del SFS con Java.
- Otro híbrido: firmar localmente en Python y enviar a un OSE (por ejemplo el webservice OSE de Nubefact, S/ 40 al mes inc. IGV) en lugar de a SUNAT, si se quiere validación con soporte. No es obligatorio para una bodega que no sea PRICO.

### Gaps
- No obtuve el texto de la RS 044-2019 ni una confirmación oficial de 2026 de que un contribuyente no PRICO pueda seguir usando SEE-Del Contribuyente sin trámites adicionales. Hoy no hay "homologación" previa, pero no lo verifiqué en una fuente primaria de 2026.
- No verifiqué en una fuente oficial los hosts exactos de producción (por ejemplo, la ruta completa `.../ol-ti-itcpfegem/billService`). Un resumen de búsqueda señalaba discrepancias en los hosts REST beta de GRE.
- No encontré un estudio ni testimonios sobre la disponibilidad real (uptime) de los servicios de SUNAT en 2026.
- No evalué en detalle la calidad del código de `sunat-py`, `openubl` ni `xfep`: si tienen pruebas, si cubren ICBPER y Amazonía, ni sus licencias (`openubl` no declara licencia en PyPI).

---

## 4. Operación offline-first: periodos sin internet, plazos legales, contingencia y datos que deben guardarse localmente

### Takeaway
Los plazos de envío permiten trabajar sin conexión unas horas o días, **siempre que el comprobante pueda generarse y firmarse localmente** (Rutas B y C, o la versión OFFLINE de Nubefact). Las **facturas** y sus notas se envían el mismo día o hasta **3 días calendario** después; las **boletas** se informan individualmente o por **resumen diario hasta el 7.º día calendario**. Con una API en la nube, sin internet no se obtienen el hash ni el QR. Lo que queda es emitir **comprobantes impresos de contingencia** (imprenta autorizada, series que empiezan con "0") y declararlos después, también hasta el 7.º día. Para reimprimir hay que guardar en SQLite o en disco el XML firmado, el CDR, el hash, la cadena del QR, el estado y los tickets.

### Cited Findings
- **Plazos** en el texto normativo vigente que cita y modifica la RS 000048-2026:
  - La factura electrónica y su nota se envían "en la fecha de emisión ... o incluso hasta en un plazo máximo de tres días calendario contado desde el día calendario siguiente".
  - El resumen diario de boletas y notas vinculadas se envía "hasta el séptimo día calendario contado a partir del día calendario siguiente al de su generación".
  - La baja de boletas se comunica mediante el resumen diario, con el mismo límite de 7 días.
  - Fuente: [RS 000048-2026 (PDF)](https://www.sunat.gob.pe/legislacion/superin/2026/000048-2026.pdf)
  - Edicom resume que los comprobantes deben enviarse "dentro de los tres días calendario siguientes a su emisión" — [Edicom](https://edicomgroup.com/es/blog/como-es-la-factura-electronica-peru)
- **Contingencia**:
  - La RS 000048-2026 dispone que, cuando el emisor electrónico no pueda emitir el comprobante electrónico, "solo se permita que este emita un comprobante de pago en formato impreso o importado por imprenta autorizada". También deroga algunos documentos autorizados que antes se usaban en contingencia.
  - La declaración jurada informativa de esos comprobantes impresos se envía a SUNAT, directamente o mediante el OSE, a más tardar "hasta el séptimo día calendario contado desde el día calendario siguiente al de su emisión".
  - Fuente: [RS 000048-2026](https://www.sunat.gob.pe/legislacion/superin/2026/000048-2026.pdf)
  - Entrada en vigor: la RS 000048-2026 iba a regir desde el 01/08/2026 (algunos párrafos desde el 01/11/2026), pero la RS 000143-2026 la **postergó al 01/01/2027** — [RS 000143-2026](https://www.sunat.gob.pe/legislacion/superin/2026/000143-2026.pdf)
- El JSON de Nubefact permite comunicar comprobantes de contingencia (`generado_por_contingencia: true`, series que empiezan con "0"). La función existe desde la versión 1.2 del manual (10/10/2018): "Comunicar facturas físicas emitidas como medida de Contingencia" — [Manual JSON Nubefact](https://docs.google.com/document/d/1QWWSILBbjd4MDkJl7vCkL2RZvkPh0IC7Wa67BvoYIhA/edit)
- Nubefact ONLINE: "Es necesario contar con internet para generar el documento". Nubefact OFFLINE: "NO es necesario contar con internet para generar el documento" (instalación local vía localhost) — [Manual JSON Nubefact](https://docs.google.com/document/d/1QWWSILBbjd4MDkJl7vCkL2RZvkPh0IC7Wa67BvoYIhA/edit)
- El SFS no requiere internet para emitir, pero sí para enviar a SUNAT — [SUNAT Orientación](https://orientacion.sunat.gob.pe/6785-03-requisitos-para-su-uso) (según el resumen de búsqueda)
- Lucode ofrece reintento automático asíncrono cuando SUNAT está saturada — [Lucode](https://lucode.pe/sunat/api-facturacion-electronica); FacturaLibre ofrece "reenvío automático de comprobantes pendientes" — [FacturaLibre](https://facturalibre.org/api-de-facturacion-electronica-peru/)
- **Datos que devuelve un proveedor y conviene persistir**: `codigo_hash` (por ejemplo `"xMLFMnbgp1/bHEy572RKRTE9hPY="`), `cadena_para_codigo_qr` (`"20600695771 | 01 | FFF1 | 000001 | ..."`), `aceptada_por_sunat`, `sunat_responsecode`, `sunat_description`, `sunat_note`, los enlaces o base64 del PDF, el XML y el CDR, y `sunat_ticket_numero` para las anulaciones — [Manual JSON Nubefact](https://docs.google.com/document/d/1QWWSILBbjd4MDkJl7vCkL2RZvkPh0IC7Wa67BvoYIhA/edit). Facturalo también devuelve `hash`, PDF A4 y ticket de 58 mm, XML y CDR — [Facturalo](https://www.facturalo.pe/)
- **QR y hash en la representación impresa**:
  - SUNAT exige un código QR en la representación impresa de facturas, boletas y notas electrónicas; la RS 340-2017 prorrogó esa exigencia — [RS 340-2017](https://www.sunat.gob.pe/legislacion/superin/2017/340-2017.pdf)
  - El "valor resumen" (hash) corresponde al `DigestValue` del XML firmado, en base64 — [Anexo A RS 113-2018](https://ww3.sunat.gob.pe/legislacion/superin/2018/anexoA-113-2018.pdf) (según el resumen de búsqueda)
- **Amazonía (Madre de Dios)**:
  - El catálogo 15 de SUNAT asigna la leyenda **2001** a "bienes transferidos en la Amazonía región selva para ser consumidos en la misma" y la **2002** a los servicios prestados en la Amazonía. En el catálogo 07, el código **20** es "Exonerado – Operación Onerosa" — [Anexos RS 245-2017](https://www.sunat.gob.pe/legislacion/superin/2017/anexoB,C,D-245-2017.pdf) (según el resumen de búsqueda)
  - El Oficio 103-2013 de SUNAT cita la exoneración del art. 13.1 a) de la Ley 27037 — [Informe SUNAT 103-2013](https://www.sunat.gob.pe/legislacion/oficios/2013/informe-oficios/i103-2013.pdf)
  - La exoneración del IGV a la *importación* de bienes para consumo en la Amazonía quedó sin efecto desde el 01/01/2020 (Ley 30896), con excepciones — [SUNAT DESPA-PE.01.15](https://www.sunat.gob.pe/legislacion/procedim/despacho/importacion/importac/procEspecif/ctrlCambios/anexos/despa-pe.01.15-28.07.2025.docx) (según el resumen de búsqueda)

### Inferences
- **Diseño recomendado para InventaPro, sea cual sea la ruta:**
  1. Tabla `comprobantes` en SQLite con: serie, correlativo, tipo, fecha y hora, totales por afectación, ICBPER, estado (`pendiente_envio`, `enviado`, `aceptado`, `observado`, `rechazado`, `anulado`), hash, cadena del QR, código y mensaje de SUNAT, ticket (resumen o baja), número de intentos y fecha límite legal (fecha de emisión + 3 días para facturas, + 7 para boletas).
  2. Archivos en disco: XML firmado (y su .zip), CDR (`R-*.zip`) y PDF opcional, con nombre `RUC-TT-SERIE-NUMERO`.
  3. Un hilo o tarea de sincronización que reintente con backoff y alerte cuando falte poco para vencer un plazo. Para boletas, conviene enviar cada una individualmente o en un resumen diario al final del día.
  4. Reimpresión desde los datos guardados (hash y QR), sin depender del proveedor.
- Con la Ruta A en la nube, la experiencia sin internet tiene que resolverse con un talonario físico de contingencia o con datos móviles de respaldo, o bien con la versión OFFLINE de Nubefact. Esto afecta directamente a una bodega de Puerto Maldonado si la conectividad es intermitente.
- Con las Rutas B y C, la venta queda emitida y firmada en el momento, y solo el envío se difiere. Es el comportamiento offline-first "verdadero".
- Lo relativo a Amazonía debe validarse con un contador: qué bienes de la bodega o ferretería están exonerados y si alguno queda gravado. Lo mismo vale para la interacción entre el ICBPER de las bolsas y la exoneración.

### Gaps
- No confirmé en una fuente primaria la estructura exacta y completa del contenido del QR (orden de los campos y si el hash es obligatorio en la boleta).
- No confirmé si SUNAT exige al emisor de SEE-Del Contribuyente poner los comprobantes a disposición del adquirente en una web durante un tiempo, ni cuánto tiempo hay que conservar el XML y el CDR. Probablemente sea el plazo de prescripción tributaria, pero no lo verifiqué.
- No verifiqué la vigencia actual (2026) de la exoneración del IGV de la Ley 27037 para ventas internas en Madre de Dios, ni qué productos excluye.
- No verifiqué si las APIs de la Ruta A aceptan emitir una boleta con fecha de días anteriores, dentro de los 7 días, cuando el POS estuvo offline.

---

## 5. Qué hacen los POS típicos para pequeños negocios en Perú (2026) y feedback de confiabilidad

### Takeaway
Lo más común en 2026 es un **POS SaaS con facturación incluida**, a través de su propio PSE o de un PSE/OSE asociado, por **S/ 39 a S/ 233 al mes**. Pocos POS anuncian un modo offline real; Scrampi, PANCA y FácilVenta lo publicitan. Los desarrolladores de software propio suelen usar la API JSON de un PSE (el patrón de Nubefact) o Greenter (PHP). No encontré reseñas independientes y verificables sobre la confiabilidad de Nubefact, Bizlinks ni Efact: lo disponible son SLA y métricas publicadas por los propios proveedores.

### Cited Findings
- Comparativa de Scrampi (precios revisados el **08/10/2026**; Scrampi declara conflicto de interés porque es uno de los sistemas comparados):
  - Loyverse: núcleo gratis, sin facturación SUNAT propia.
  - Scrampi: S/ 45 al mes, "offline-first".
  - TumiSoft: S/ 550 al año inc. IGV, PSE autorizado.
  - NIOPOS: S/ 599 al año inc. IGV.
  - Wally: S/ 49 + IGV al mes, PSE autorizado con OSE sin costo extra.
  - PANCA: desde S/ 99 al mes, offline publicado.
  - Fudo: US$ 35 al mes.
  - INVY: S/ 169 al mes inc. IGV, 500 comprobantes.
  - Bsale: S/ 233 al mes inc. IGV, 1000 comprobantes.
  - Fuente: [Scrampi, Mejor POS Perú 2026](https://scrampi.com/mejor-pos-peru/)
- Wally POS S.A.C. figura en el padrón de PSE desde el 17/12/2019 — [Padrón PSE](https://www.sunat.gob.pe/orientacion/padrones/pse/ProveedoresServiciosElectronicos-PSE.pdf)
- Otros sistemas orientados a bodegas y ferreterías:
  - CPESUNAT para bodegas: desde S/ 39 al mes (Crecimiento S/ 69, Pro S/ 99) — [CPESUNAT](https://cpesunat.com/sistema-para-bodegas/)
  - INVY: Pyme S/ 169, Negocio S/ 229 y Corporativo S/ 289 al mes — [INVY](https://www.invyperu.com/sistema-para-ferreterias)
  - Ferretero: S/ 89 al mes más S/ 599 de implementación, o S/ 148 al mes más S/ 999 — [Ferretero](https://ferretero.pe/)
  - PANCA: desde S/ 190 al mes en el plan Profesional — [PANCA](https://www.panca.pe/sistema-para-bodegas)
  - FacturaGo: desde S/ 50 al mes — [FacturaGo](https://facturago.pe/)
  - FácilVenta: destaca que funciona sin internet — [FácilVenta blog](https://facilventa.pe/blog/mejores-sistemas-pos-peru-2026)
  - Todos estos datos provienen del resumen de búsqueda y de páginas de los propios proveedores.
- Alegra (software contable y de facturación) usa a Bizlinks como OSE, según un testimonio en el sitio de Bizlinks — [Bizlinks](https://bizlinks.com.pe/)
- Bizlinks publica sus propias métricas: el 86 % del soporte se resuelve en menos de 2 horas y tiene un 95 % de satisfacción (julio a diciembre de 2024) — [Bizlinks](https://bizlinks.com.pe/)
- Nubefact publica un SLA de 99.9 % de disponibilidad y soporte por tickets, y advierte sobre la inestabilidad de SUNAT — [SLA Nubefact](https://repositorio.nubefact.com/doc/6bdcfa.pdf) (según el resumen de búsqueda)
- Una búsqueda de reseñas de Nubefact devolvió solo resultados de otras empresas (Nubox, en Chile) y ninguna reseña verificable de Nubefact — [búsqueda: Trustpilot y reclamos.cl sin resultados de Nubefact](https://www.reclamos.cl/taxonomy/term/2441)
- El autor de SIS-Facturador observa que casi todo el ecosistema de facturación SUNAT para desarrolladores está en PHP: menciona Greenter, Mifact, q8factura y NubeFacT — [SIS-Facturador README](https://github.com/userDKX/SIS-Facturador)
- Las páginas de proveedores de API de 2026 se dirigen expresamente a "Software y ERP", "POS" y "e-commerce", y Facturalo usa como ejemplo "Desde la bodega que emite boletas" — [Facturalo](https://www.facturalo.pe/); [FactuSmart](https://factusmart.pe/api-facturacion-electronica/)
- Los proveedores ya integran agentes de IA, con documentación para Claude, ChatGPT o Cursor — [FactuSmart](https://factusmart.pe/api-facturacion-electronica/); [Facturalo](https://www.facturalo.pe/)

### Inferences
- Para un sistema propio como InventaPro, la práctica dominante es delegar en un PSE con API JSON (Ruta A). La ventaja diferencial de InventaPro, ser offline-first, solo se aprovecha del todo con firma local: Ruta C, SFS o Nubefact OFFLINE.
- **Matriz de decisión** (síntesis propia):
  - **Prioridad en el menor riesgo y el menor esfuerzo:** Nubefact API (S/ 70 al mes inc. IGV), más un talonario de contingencia o datos móviles de respaldo. Conviene cotizar la versión OFFLINE.
  - **Prioridad en el menor costo con API:** Lucode (unos S/ 30 al mes inc. IGV por 500), APIsPERU (S/ 25 + IGV, ilimitado) o APISUNAT (unos S/ 25 + IGV por 500, con CDT propio). Antes hay que verificar el PSE detrás de cada uno y la calidad de su soporte.
  - **Prioridad en el offline real y costo cero recurrente:** Ruta C en Python con el CDT gratuito de SUNAT, usando Greenter y `sunat-py` como referencias. Exige asumir el mantenimiento de las reglas de validación (por ejemplo, los cambios del 01/01/2027).
  - **SFS:** solo si se acepta instalar y mantener Java y la integración por archivos.
- Una estrategia escalonada razonable: empezar con un PSE con API para salir rápido a producción, abstraer el "emisor" detrás de una interfaz en InventaPro y, si la conectividad es un problema real, migrar más adelante a firma local. El cambio de modalidad se hace en SOL.

### Gaps
- No hallé estadísticas de cuota de mercado sobre qué proporción de pequeños negocios usa PSE frente a SFS, SEE-SOL o App Emprender en 2026.
- No hallé reseñas independientes (foros de desarrolladores, grupos de contadores, Reddit o Facebook) sobre caídas o soporte de Nubefact, Efact, Bizlinks ni de los proveedores de bajo costo.
- No verifiqué la conectividad típica ni la disponibilidad de internet móvil en Puerto Maldonado, que es clave para elegir entre la nube y la firma local.
