-- Capa STG: lógica de negocio sobre la capa RAW. Las vistas se recrean en cada ejecución.

-- Última versión de cada orden (la foto más reciente que llegó de la API).
CREATE OR REPLACE VIEW stg.ordenes AS
SELECT DISTINCT ON (order_id)
    order_id,
    (payload ->> 'created_at')::timestamp          AS creada_en,
    (payload ->> 'created_at')::date               AS fecha,
    updated_at                                     AS actualizada_en,
    payload ->> 'status'                           AS estado,
    payload ->> 'channel'                          AS canal,
    payload ->> 'province'                         AS provincia,
    payload ->> 'category'                         AS categoria,
    (payload ->> 'items')::int                     AS unidades,
    (payload ->> 'amount_ars')::numeric(14, 2)     AS importe_ars,
    payload ->> 'payment_method'                   AS medio_pago
FROM raw.ordenes_historial
ORDER BY order_id, updated_at DESC, id DESC;

-- Cotización para todos los días del período: fines de semana y feriados toman la última cotización publicada.
CREATE OR REPLACE VIEW stg.cotizacion_diaria AS
WITH dias AS (
    SELECT generate_series((SELECT min(fecha) FROM stg.ordenes), (SELECT max(fecha) FROM stg.ordenes), interval '1 day')::date AS fecha
)
SELECT d.fecha,
       c.tipo_cotizacion,
       c.fecha AS fecha_cotizacion,
       (c.fecha <> d.fecha) AS es_arrastre
FROM dias d
LEFT JOIN LATERAL (
    SELECT fecha, tipo_cotizacion FROM raw.cotizaciones_bcra
    WHERE fecha <= d.fecha ORDER BY fecha DESC LIMIT 1
) c ON true;

-- Capa RPT: modelo estrella listo para Power BI.
CREATE OR REPLACE VIEW rpt.fact_ventas AS
SELECT o.order_id,
       o.fecha,
       o.canal,
       o.provincia,
       o.categoria,
       o.medio_pago,
       o.estado,
       o.unidades,
       o.importe_ars,
       c.tipo_cotizacion                                   AS cotizacion_usd,
       round(o.importe_ars / NULLIF(c.tipo_cotizacion, 0), 2) AS importe_usd,
       (o.estado = 'paid')                                 AS es_venta_efectiva
FROM stg.ordenes o
LEFT JOIN stg.cotizacion_diaria c USING (fecha);

CREATE OR REPLACE VIEW rpt.dim_fecha AS
SELECT fecha,
       extract(year FROM fecha)::int                       AS anio,
       extract(month FROM fecha)::int                      AS mes,
       to_char(fecha, 'YYYY-MM')                           AS anio_mes,
       extract(isodow FROM fecha)::int                     AS dia_semana,
       (extract(isodow FROM fecha) >= 6)                   AS es_fin_de_semana
FROM stg.cotizacion_diaria;

-- Resumen mensual para control rápido (y para quien no use Power BI).
CREATE OR REPLACE VIEW rpt.resumen_mensual AS
SELECT to_char(fecha, 'YYYY-MM')                                        AS mes,
       count(*) FILTER (WHERE es_venta_efectiva)                         AS ordenes_pagadas,
       round(sum(importe_ars) FILTER (WHERE es_venta_efectiva), 0)       AS ventas_ars,
       round(sum(importe_usd) FILTER (WHERE es_venta_efectiva), 0)       AS ventas_usd,
       round(avg(importe_ars) FILTER (WHERE es_venta_efectiva), 0)       AS ticket_promedio_ars,
       round(100.0 * count(*) FILTER (WHERE estado = 'cancelled') / count(*), 1) AS pct_canceladas,
       round(100.0 * count(*) FILTER (WHERE estado = 'refunded') / count(*), 1)  AS pct_devueltas
FROM rpt.fact_ventas
GROUP BY 1
ORDER BY 1;
