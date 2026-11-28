-- ============================================================================
-- ESQUEMA BASE DE DATOS: SISTEMA DE MONITOREO DE CONTAMINACIÓN DEL AIRE
-- Motor: PostgreSQL 15+ con extensión PostGIS
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS postgis;

DROP TABLE IF EXISTS mediciones CASCADE;
DROP TABLE IF EXISTS estaciones CASCADE;
DROP TABLE IF EXISTS zonas_estudio CASCADE;
DROP TABLE IF EXISTS umbrales_config CASCADE;
DROP TABLE IF EXISTS usuarios CASCADE;

CREATE TABLE usuarios (
    id SERIAL PRIMARY KEY,
    nombre VARCHAR(120) NOT NULL,
    email VARCHAR(150) UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    rol VARCHAR(20) NOT NULL CHECK (rol IN ('ADMIN', 'TECNICO', 'ANALISTA', 'CONSULTA')),
    activo BOOLEAN DEFAULT TRUE,
    creado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE zonas_estudio (
    id SERIAL PRIMARY KEY,
    nombre VARCHAR(120) NOT NULL,
    descripcion TEXT,
    poligono GEOMETRY(Polygon, 4326) NOT NULL,
    elevacion_promedio_msnm NUMERIC(8,2),
    creado_por INT REFERENCES usuarios(id)
);

CREATE TABLE estaciones (
    id SERIAL PRIMARY KEY,
    codigo VARCHAR(30) UNIQUE NOT NULL,
    nombre VARCHAR(120) NOT NULL,
    descripcion TEXT,
    ubicacion_texto VARCHAR(200),
    latitud NUMERIC(10,7) NOT NULL CHECK (latitud BETWEEN -90 AND 90),
    longitud NUMERIC(10,7) NOT NULL CHECK (longitud BETWEEN -180 AND 180),
    elevacion_msnm NUMERIC(8,2) NOT NULL CHECK (elevacion_msnm BETWEEN -500 AND 9000),
    geom GEOMETRY(PointZ, 4326) NOT NULL,
    activa BOOLEAN DEFAULT TRUE,
    creado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE mediciones (
    id BIGSERIAL PRIMARY KEY,
    estacion_id INT NOT NULL REFERENCES estaciones(id) ON DELETE CASCADE,
    fecha_hora TIMESTAMP NOT NULL,
    pm25 NUMERIC(8,3) CHECK (pm25 >= 0 AND pm25 <= 2000),
    pm10 NUMERIC(8,3) CHECK (pm10 >= 0 AND pm10 <= 3000),
    no2 NUMERIC(8,3) CHECK (no2 >= 0 AND no2 <= 5000),
    so2 NUMERIC(8,3) CHECK (so2 >= 0 AND so2 <= 5000),
    co NUMERIC(8,3) CHECK (co >= 0 AND co <= 1000),
    o3 NUMERIC(8,3) CHECK (o3 >= 0 AND o3 <= 2000),
    temperatura_c NUMERIC(5,2) CHECK (temperatura_c BETWEEN -60 AND 65),
    viento_velocidad_ms NUMERIC(6,2) CHECK (viento_velocidad_ms >= 0 AND viento_velocidad_ms <= 150),
    viento_direccion_deg SMALLINT CHECK (viento_direccion_deg BETWEEN 0 AND 360),
    registrado_por INT REFERENCES usuarios(id),
    UNIQUE (estacion_id, fecha_hora)
);

CREATE TABLE umbrales_config (
    id SERIAL PRIMARY KEY,
    contaminante VARCHAR(20) UNIQUE NOT NULL,
    unidad VARCHAR(15) NOT NULL,
    limite_bueno NUMERIC(8,2) NOT NULL,
    limite_moderado NUMERIC(8,2) NOT NULL,
    limite_alto NUMERIC(8,2) NOT NULL,
    limite_critico NUMERIC(8,2) NOT NULL
);

CREATE INDEX idx_estaciones_geom ON estaciones USING GIST (geom);
CREATE INDEX idx_zonas_poligono ON zonas_estudio USING GIST (poligono);
CREATE INDEX idx_mediciones_estacion_fecha ON mediciones (estacion_id, fecha_hora DESC);
