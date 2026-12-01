# Tablero de Power BI sobre la capa `rpt`

## Conexión
1. **Obtener datos > Base de datos PostgreSQL**. Servidor `localhost:5432` (o el de tu `.env`), base `demo_pipeline`, modo **Importar**.
2. Elegí `rpt.fact_ventas` y `rpt.dim_fecha`. Para la página de calidad sumá `raw.control_cargas` y `raw.control_calidad`.
3. Relación: `dim_fecha[fecha]` 1 → * `fact_ventas[fecha]`. Marcá `dim_fecha` como **tabla de fechas**.

## Medidas DAX

```DAX
Ventas ARS = CALCULATE ( SUM ( fact_ventas[importe_ars] ), fact_ventas[es_venta_efectiva] = TRUE () )

Ventas USD = CALCULATE ( SUM ( fact_ventas[importe_usd] ), fact_ventas[es_venta_efectiva] = TRUE () )

Órdenes pagadas = CALCULATE ( COUNTROWS ( fact_ventas ), fact_ventas[es_venta_efectiva] = TRUE () )

Ticket promedio ARS = DIVIDE ( [Ventas ARS], [Órdenes pagadas] )

Tipo de cambio implícito = DIVIDE ( [Ventas ARS], [Ventas USD] )

% Canceladas = DIVIDE ( CALCULATE ( COUNTROWS ( fact_ventas ), fact_ventas[estado] = "cancelled" ), COUNTROWS ( fact_ventas ) )

% Devueltas = DIVIDE ( CALCULATE ( COUNTROWS ( fact_ventas ), fact_ventas[estado] = "refunded" ), COUNTROWS ( fact_ventas ) )

Ventas USD mes anterior = CALCULATE ( [Ventas USD], DATEADD ( dim_fecha[fecha], -1, MONTH ) )

Var % Ventas USD = DIVIDE ( [Ventas USD] - [Ventas USD mes anterior], [Ventas USD mes anterior] )
```

## Páginas sugeridas
**1. Ventas en pesos y en dólares**
- Tarjetas: Ventas ARS, Ventas USD, Órdenes pagadas, Ticket promedio ARS, Var % Ventas USD.
- Gráfico de líneas por `dim_fecha[fecha]`: Ventas ARS y Ventas USD en eje secundario. Muestra cuánto del crecimiento en pesos es real en dólares.
- Barras por canal y por categoría; barras horizontales por provincia.
- Segmentadores: mes, canal, medio de pago.

**2. Calidad y cargas**
- Tabla de `raw.control_cargas`: carga, desde, hasta, recibidas, nuevas, cotizaciones, reintentos, estado.
- Tabla de `raw.control_calidad` de la última carga, con formato condicional (OK verde, REVISAR rojo, INFO gris).
- Tarjetas: % Canceladas y % Devueltas.

Guardá el archivo como `powerbi/Ventas_pipeline.pbix` y exportá una captura de cada página a `Capturas/`.
