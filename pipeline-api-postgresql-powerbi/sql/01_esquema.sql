-- Capa RAW: todo lo que llega de las fuentes, sin modificar y sin borrar nunca (append-only).
CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS stg;
CREATE SCHEMA IF NOT EXISTS rpt;

-- Cada vez que la API devuelve una orden se guarda una foto nueva; el hash evita guardar dos veces la misma foto.
CREATE TABLE IF NOT EXISTS raw.ordenes_historial (
    id              BIGSERIAL PRIMARY KEY,
    order_id        TEXT        NOT NULL,
    updated_at      TIMESTAMP   NOT NULL,
    payload         JSONB       NOT NULL,
    hash_payload    TEXT        NOT NULL,
    id_carga        INTEGER     NOT NULL,
    cargado_en      TIMESTAMP   NOT NULL DEFAULT now(),
    UNIQUE (order_id, hash_payload)
);

CREATE TABLE IF NOT EXISTS raw.cotizaciones_bcra (
    fecha           DATE        PRIMARY KEY,
    moneda          TEXT        NOT NULL,
    tipo_cotizacion NUMERIC(14, 4) NOT NULL,
    id_carga        INTEGER     NOT NULL,
    cargado_en      TIMESTAMP   NOT NULL DEFAULT now()
);

-- Bitácora de cada ejecución: desde dónde se leyó, cuántos registros entraron y cómo terminó.
CREATE TABLE IF NOT EXISTS raw.control_cargas (
    id_carga            SERIAL PRIMARY KEY,
    inicio              TIMESTAMP NOT NULL DEFAULT now(),
    fin                 TIMESTAMP,
    marca_agua_desde    TIMESTAMP,
    marca_agua_hasta    TIMESTAMP,
    ordenes_recibidas   INTEGER DEFAULT 0,
    ordenes_nuevas      INTEGER DEFAULT 0,
    cotizaciones_nuevas INTEGER DEFAULT 0,
    reintentos          INTEGER DEFAULT 0,
    estado              TEXT NOT NULL DEFAULT 'en curso',
    detalle             TEXT
);

-- Resultado de los controles de calidad de cada carga.
CREATE TABLE IF NOT EXISTS raw.control_calidad (
    id_carga    INTEGER NOT NULL,
    control     TEXT    NOT NULL,
    resultado   TEXT    NOT NULL,
    casos       INTEGER NOT NULL,
    PRIMARY KEY (id_carga, control)
);
