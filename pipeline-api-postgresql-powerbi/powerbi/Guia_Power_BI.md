# Tablero de Power BI (`Ventas_pipeline.pbip`)

El tablero está guardado como **proyecto de Power BI (PBIP)**: el modelo en TMDL y el informe en PBIR, en texto plano, para poder versionarlo en Git y revisar cada cambio.

## Cómo abrirlo

1. Copiá la carpeta `powerbi/datos/` a `C:\Demo\pipeline-api-postgresql-powerbi\powerbi\datos\`, o abrí el proyecto y cambiá el parámetro **CarpetaDatos** (Transformar datos > Editar parámetros) por la ruta de tu carpeta `datos\`.
2. Abrí `Ventas_pipeline.pbip` con Power BI Desktop y tocá **Actualizar**.
3. Para tener un único archivo: **Archivo > Guardar como > .pbix**.

Los CSV de `datos/` son una exportación de la capa `rpt` (y de la bitácora `raw`) que generó `ejecutar_demo.py`, para abrir el tablero sin instalar PostgreSQL. Para conectarlo directo a la base, se reemplaza el origen de cada tabla por **PostgreSQL** (`localhost`, base `demo_pipeline`) apuntando a `rpt.fact_ventas`, `rpt.dim_fecha`, `raw.control_cargas` y `raw.control_calidad`.

## Modelo

- `fact_ventas` (17.033 órdenes) → `dim_fecha` (marcada como tabla de fechas), relación por `fecha`.
- `control_calidad` → `control_cargas`, relación por `id_carga`.
- Power Query traduce los estados (`paid` → Pagada, `cancelled` → Cancelada, `refunded` → Devuelta) y los medios de pago.

## Medidas DAX

```DAX
Ventas ARS = CALCULATE ( SUM ( fact_ventas[importe_ars] ), fact_ventas[es_venta_efectiva] = TRUE () )
Ventas USD = CALCULATE ( SUM ( fact_ventas[importe_usd] ), fact_ventas[es_venta_efectiva] = TRUE () )
Órdenes pagadas = CALCULATE ( COUNTROWS ( fact_ventas ), fact_ventas[es_venta_efectiva] = TRUE () )
Ticket promedio ARS = DIVIDE ( [Ventas ARS], [Órdenes pagadas] )
Tipo de cambio implícito = DIVIDE ( [Ventas ARS], [Ventas USD] )
% Canceladas = DIVIDE ( CALCULATE ( COUNTROWS ( fact_ventas ), fact_ventas[estado] = "Cancelada" ), COUNTROWS ( fact_ventas ) )
% Devueltas = DIVIDE ( CALCULATE ( COUNTROWS ( fact_ventas ), fact_ventas[estado] = "Devuelta" ), COUNTROWS ( fact_ventas ) )
Ventas USD mes anterior = CALCULATE ( [Ventas USD], DATEADD ( dim_fecha[fecha], -1, MONTH ) )
Var % Ventas USD = DIVIDE ( [Ventas USD] - [Ventas USD mes anterior], [Ventas USD mes anterior] )
```

## Páginas

1. **Ventas en pesos y en dólares:** tarjetas (ventas en pesos y en dólares, órdenes pagadas, ticket promedio, tipo de cambio implícito), ventas diarias en pesos (columnas) y en dólares (línea), ventas por canal y por categoría, y segmentadores de mes, canal y medio de pago.
2. **Calidad y cargas:** bitácora de cada ejecución del pipeline, controles de calidad por carga, % de órdenes canceladas y devueltas y tipo de cambio implícito por mes.

La caída del último día en el gráfico diario es esperable: son órdenes del 30/11 que al momento del corte todavía estaban pendientes de pago.
