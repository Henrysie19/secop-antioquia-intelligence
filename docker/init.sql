-- 1. Creación de esquemas (Arquitectura Medallón)
CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS clean;
CREATE SCHEMA IF NOT EXISTS analytics;

-- 2. Tabla de auditoría para controlar cargas incrementales (ETL Logs)
CREATE TABLE IF NOT EXISTS raw.etl_control (
    id SERIAL PRIMARY KEY,
    dataset_name VARCHAR(100) NOT NULL,
    last_extracted_date TIMESTAMP,
    records_inserted INTEGER DEFAULT 0,
    status VARCHAR(20) NOT NULL,
    executed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 3. Tablas capa RAW (Almacenamiento flexible en JSONB para evitar fallos por cambios de esquema en la API)
CREATE TABLE IF NOT EXISTS raw.secop_procesos (
    id_del_proceso VARCHAR(100) PRIMARY KEY,
    fecha_publicacion TIMESTAMP,
    payload JSONB NOT NULL,
    ingested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS raw.secop_contratos (
    id_contrato VARCHAR(100) PRIMARY KEY,
    proceso_de_compra VARCHAR(100),
    fecha_firma TIMESTAMP,
    payload JSONB NOT NULL,
    ingested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Índices para acelerar las consultas de transformación hacia la capa CLEAN
CREATE INDEX IF NOT EXISTS idx_raw_procesos_fecha ON raw.secop_procesos(fecha_publicacion);
CREATE INDEX IF NOT EXISTS idx_raw_contratos_proceso ON raw.secop_contratos(proceso_de_compra);
