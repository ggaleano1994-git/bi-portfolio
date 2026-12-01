# Gabriel Galeano — Portfolio de Datos, BI y Automatización

Analista de datos y BI con más de 8 años en administración y finanzas (ex tesorero de un grupo de 3 empresas). Armo tableros en Power BI que cierran con la fuente, concilio ventas, medios de pago y bancos, automatizo Excel y Google Sheets, e integro APIs con PostgreSQL. Escribo el SQL y el Python con IA (Claude Code) y valido cada resultado contra los datos de origen.

📧 g.galeano1994@gmail.com · 💼 [linkedin.com/in/gabrielgaleanoo1994](http://www.linkedin.com/in/gabrielgaleanoo1994) · 📍 Corrientes, Argentina · trabajo remoto

> **English summary:** Data & BI analyst with a finance and treasury background (Argentina, remote). Power BI dashboards validated against the source, sales and bank reconciliations, Excel / Google Sheets automation and API → PostgreSQL pipelines, built with AI-assisted development. The [pipeline project](./pipeline-api-postgresql-powerbi/README.en.md) has a full English README; the others are in Spanish, with English summaries below each one.

---

## Proyectos

### 🧾 [Conciliación de ventas contra medios de pago](./conciliacion-ventas-medios-de-pago)
Cruce automático de 2.400 órdenes del sistema contra Mercado Pago, Payway (tarjetas) y el extracto bancario. Detecta cobros faltantes, duplicados, devoluciones, diferencias de importe y cobros sin orden, y entrega un Excel con cada diferencia clasificada y su acción sugerida, hasta llegar a **diferencia sin explicar $ 0**. Basado en un caso real de 11.405 órdenes; datos ficticios, publicados completos.

*Sales vs. payment-provider reconciliation: 2,400 orders matched against Mercado Pago, card settlements and the bank statement; every difference classified with a suggested action; zero unexplained difference.*

**Stack:** Python (pandas, openpyxl) desarrollado con IA · Excel

### 🏦 [Conciliación bancaria multi-cuenta en Excel con Power Query](./conciliacion-bancaria-excel-power-query)
Tres extractos bancarios con formatos distintos (CSV con coma decimal, Excel con encabezados de más, Excel con renglón de totales) y el mayor del ERP, unificados con Power Query y cruzados uno a uno con fórmulas. La hoja de conciliación arma el formato clásico con cheques no cobrados, depósitos en tránsito y gastos bancarios sin registrar, y detecta un error de tipeo en el mayor. Diferencia sin explicar: $ 0 en las tres cuentas.

*Multi-account bank reconciliation in Excel: three bank statements in different formats plus the ERP ledger, normalized with Power Query and matched one-to-one; classic reconciliation statement with zero unexplained difference.*

**Stack:** Excel · Power Query (M) · Tablas estructuradas · Fórmulas de búsqueda y conteo

### ⚙️ [Automatización de Google Sheets con Apps Script](./automatizacion-google-sheets-apps-script)
Consolida las planillas de ventas de 4 sucursales que cargan cada una a su manera, corrige fechas e importes escritos como texto, avisa de días sin cargar y filas duplicadas, arma un resumen semanal y manda un mail HTML automático todas las mañanas.

*Google Sheets automation: consolidates four branches' sales sheets, fixes formats, flags missing days and duplicates, builds a weekly summary and emails a daily HTML report.*

**Stack:** Google Apps Script desarrollado con IA · Google Sheets · Python (validación de la lógica)

### 🔄 [Pipeline incremental: API → PostgreSQL → Power BI](./pipeline-api-postgresql-powerbi) · [English](./pipeline-api-postgresql-powerbi/README.en.md)
Pipeline de 9 pasos que trae de una API (paginada, con token y límite de pedidos) solo lo que cambió desde la última carga, guarda el historial completo en PostgreSQL por capas (raw, stg, rpt), cruza las ventas con el dólar oficial de la API pública del BCRA y deja un modelo estrella para Power BI, con bitácora y controles de calidad en cada ejecución.

**Stack:** Python (requests, psycopg2) desarrollado con IA · PostgreSQL · APIs REST · Power BI

### 🧮 [Tablero de KPIs en Excel con Power Query — Fábrica de pastas](./tablero-excel-fabrica-pastas)
Unificación automática de 6 planillas mensuales de ventas con formatos distintos (encabezados, mayúsculas, fechas y números como texto, columnas faltantes) más catálogo y producción. Power Query normaliza y une todo, las fórmulas cruzan cada venta con el catálogo y un tablero con segmentadores muestra ventas, margen y merma. Se actualiza con un solo clic. Datos ficticios, publicados completos.

*Excel KPI dashboard: six monthly sales sheets with inconsistent formats unified with Power Query, one-click refresh, slicers and charts.*

**Stack:** Excel · Power Query (M) · Tablas y gráficos dinámicos · Segmentadores

### 📊 [Modelo Comercial desde Datos Sucios](./proyecto-modelo-comercial-datos-sucios)
Construcción de un modelo analítico desde cero a partir de 4 fuentes CSV con errores reales de calidad de datos. Auditoría y limpieza en Power Query, modelado en estrella, librería de medidas DAX y dashboard comercial de 2 páginas (rentabilidad + análisis temporal/segmentación).

*Power BI sales model built from four messy CSV sources: data-quality audit, star schema, DAX measure library and a two-page dashboard.*

**Stack:** Power BI · Power Query · DAX · Modelado dimensional

### 📈 [Catman Review — Análisis de Categoría (Bebidas)](./catman-review-categoria-bebidas)
Catman Review completo de una categoría de bebidas con 7 marcas competidoras: desempeño general, por plaza, marca, segmento, sabor y mililitraje. Librería extensa de medidas DAX, detección de oportunidades y dashboard ejecutivo de 4 páginas.

*Category management review of a beverage category with seven competing brands: four-page executive Power BI report.*

**Stack:** Power BI · Power Query (unpivot) · DAX · Category Management

---

## Sobre los datos

- Los dos proyectos de Power BI surgieron de pruebas técnicas para procesos de selección laboral. Por confidencialidad no se publican los archivos de datos originales ni los nombres de las empresas evaluadoras: cada README documenta la metodología, las decisiones técnicas y los resultados agregados.
- Los demás proyectos usan **datos ficticios** generados con scripts incluidos en cada carpeta, por eso se publican completos. Reproducen problemas y métodos de trabajos reales, sin datos de ningún cliente. La única fuente real es la cotización del dólar de la API pública del BCRA.

## Stack técnico general

`Power BI (DAX, Power Query, modelado dimensional, Service)` · `Excel (Power Query, tablas dinámicas, fórmulas)` · `PostgreSQL` · `Python y SQL con IA (Claude Code)` · `Google Apps Script` · `APIs REST` · `Conciliaciones y tesorería`
