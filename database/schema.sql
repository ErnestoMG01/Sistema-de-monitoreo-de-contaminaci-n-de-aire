-- ============================================================================
-- ESQUEMA BASE DE DATOS: SISTEMA DE MONITOREO DE CONTAMINACIÓN DEL AIRE
-- Motor: PostgreSQL 15/16+ con extensión PostGIS (SRID 4326 - WGS84)
-- Responsable: Ernesto (Base de Datos, Seguridad y Despliegue AWS RDS/S3)
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS postgis;

-- Limpieza controlada de objetos previos en orden de dependencia
DROP VIEW IF EXISTS vw_ultimas_mediciones_estacion CASCADE;
DROP VIEW IF EXISTS vw_estaciones_zonas CASCADE;
DROP TABLE IF EXISTS mediciones CASCADE;
DROP TABLE IF EXISTS estaciones CASCADE;
DROP TABLE IF EXISTS zonas_estudio CASCADE;
DROP TABLE IF EXISTS umbrales_config CASCADE;
DROP TABLE IF EXISTS usuarios CASCADE;
DROP FUNCTION IF EXISTS fn_sync_estacion_geom() CASCADE;
DROP FUNCTION IF EXISTS fn_clasificar_nivel_contaminante(VARCHAR, NUMERIC) CASCADE;

-- 1. Tabla de Usuarios y Control de Acceso Basado en Roles (RF-10)
CREATE TABLE usuarios (
    id SERIAL PRIMARY KEY,
    nombre VARCHAR(120) NOT NULL,
    email VARCHAR(150) UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    rol VARCHAR(20) NOT NULL CHECK (rol IN ('ADMIN', 'TECNICO', 'ANALISTA', 'CONSULTA')),
    activo BOOLEAN DEFAULT TRUE,
    creado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. Tabla de Zonas de Estudio y Polígonos Geográficos (RF-01, RF-07)
CREATE TABLE zonas_estudio (
    id SERIAL PRIMARY KEY,
    nombre VARCHAR(120) UNIQUE NOT NULL,
    descripcion TEXT,
    tipo_zona VARCHAR(40) DEFAULT 'URBANA' CHECK (tipo_zona IN ('URBANA', 'INDUSTRIAL', 'ECOLOGICA', 'RESIDENCIAL', 'METROPOLITANA')),
    poligono GEOMETRY(Polygon, 4326) NOT NULL,
    elevacion_promedio_msnm NUMERIC(8,2) CHECK (elevacion_promedio_msnm BETWEEN -500 AND 9000),
    creado_por INT REFERENCES usuarios(id) ON DELETE SET NULL,
    creado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 3. Tabla de Estaciones de Monitoreo con Geometría 3D PointZ (RF-01, RF-06)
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

-- Trigger automático para mantener sincronizada la geometría 3D (PointZ) al insertar/actualizar latitud, longitud o elevación
CREATE OR REPLACE FUNCTION fn_sync_estacion_geom()
RETURNS TRIGGER AS $$
BEGIN
    NEW.geom := ST_SetSRID(
        ST_MakePoint(NEW.longitud::double precision, NEW.latitud::double precision, NEW.elevacion_msnm::double precision),
        4326
    );
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_sync_estacion_geom
BEFORE INSERT OR UPDATE OF latitud, longitud, elevacion_msnm ON estaciones
FOR EACH ROW
EXECUTE FUNCTION fn_sync_estacion_geom();

-- 4. Tabla de Mediciones Ambientales y Meteorológicas (RF-02, RF-03, RF-08)
-- Incluye restricción UNIQUE(estacion_id, fecha_hora) para soportar cargas masivas CSV/Excel con UPSERT (ON CONFLICT)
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
    registrado_por INT REFERENCES usuarios(id) ON DELETE SET NULL,
    creado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (estacion_id, fecha_hora)
);

-- 5. Tabla de Umbrales Normativos por Contaminante (NOM / OMS / EPA) (RF-05, RF-07)
CREATE TABLE umbrales_config (
    id SERIAL PRIMARY KEY,
    contaminante VARCHAR(20) UNIQUE NOT NULL CHECK (contaminante IN ('pm25', 'pm10', 'no2', 'so2', 'co', 'o3')),
    nombre_mostrar VARCHAR(50) NOT NULL,
    unidad VARCHAR(15) NOT NULL,
    limite_bueno NUMERIC(8,2) NOT NULL,
    limite_moderado NUMERIC(8,2) NOT NULL,
    limite_alto NUMERIC(8,2) NOT NULL,
    limite_critico NUMERIC(8,2) NOT NULL,
    CHECK (limite_bueno < limite_moderado AND limite_moderado < limite_alto AND limite_alto < limite_critico)
);

-- ============================================================================
-- ÍNDICES ESPACIALES (GIST) Y TEMPORALES (B-TREE)
-- ============================================================================
CREATE INDEX idx_estaciones_geom ON estaciones USING GIST (geom);
CREATE INDEX idx_zonas_poligono ON zonas_estudio USING GIST (poligono);
CREATE INDEX idx_mediciones_estacion_fecha ON mediciones (estacion_id, fecha_hora DESC);
CREATE INDEX idx_mediciones_fecha_hora ON mediciones (fecha_hora DESC);

-- ============================================================================
-- FUNCIONES Y VISTAS ANALÍTICAS PARA CONSUMO DIRECTO DEL BACKEND / GIS
-- ============================================================================

-- Función SQL para clasificar cualquier valor según los umbrales configurados
CREATE OR REPLACE FUNCTION fn_clasificar_nivel_contaminante(p_contaminante VARCHAR, p_valor NUMERIC)
RETURNS VARCHAR AS $$
DECLARE
    u RECORD;
BEGIN
    IF p_valor IS NULL THEN
        RETURN 'SIN_DATOS';
    END IF;

    SELECT limite_bueno, limite_moderado, limite_alto
    INTO u
    FROM umbrales_config
    WHERE contaminante = LOWER(p_contaminante);

    IF NOT FOUND THEN
        RETURN 'DESCONOCIDO';
    END IF;

    IF p_valor <= u.limite_bueno THEN
        RETURN 'BUENO';
    ELSIF p_valor <= u.limite_moderado THEN
        RETURN 'MODERADO';
    ELSIF p_valor <= u.limite_alto THEN
        RETURN 'ALTO';
    ELSE
        RETURN 'CRITICO';
    END IF;
END;
$$ LANGUAGE plpgsql STABLE;

-- Vista de última medición por estación con GeoJSON listo para el mapa 2D/3D
CREATE OR REPLACE VIEW vw_ultimas_mediciones_estacion AS
SELECT DISTINCT ON (e.id)
    e.id AS estacion_id,
    e.codigo,
    e.nombre,
    e.descripcion,
    e.ubicacion_texto,
    e.latitud,
    e.longitud,
    e.elevacion_msnm,
    e.activa,
    ST_AsGeoJSON(e.geom)::jsonb AS geojson_pointz,
    m.id AS medicion_id,
    m.fecha_hora AS ultima_fecha_hora,
    m.pm25,
    m.pm10,
    m.no2,
    m.so2,
    m.co,
    m.o3,
    m.temperatura_c,
    m.viento_velocidad_ms,
    m.viento_direccion_deg,
    fn_clasificar_nivel_contaminante('pm25', m.pm25) AS nivel_pm25,
    fn_clasificar_nivel_contaminante('pm10', m.pm10) AS nivel_pm10
FROM estaciones e
LEFT JOIN mediciones m ON m.estacion_id = e.id
ORDER BY e.id, m.fecha_hora DESC;

-- Vista de intersección espacial PostGIS: qué estaciones pertenecen a cada polígono de zona de estudio
CREATE OR REPLACE VIEW vw_estaciones_zonas AS
SELECT
    z.id AS zona_id,
    z.nombre AS zona_nombre,
    z.tipo_zona,
    z.elevacion_promedio_msnm AS zona_elevacion_msnm,
    ST_AsGeoJSON(z.poligono)::jsonb AS zona_geojson,
    e.id AS estacion_id,
    e.codigo AS estacion_codigo,
    e.nombre AS estacion_nombre,
    e.latitud,
    e.longitud,
    e.elevacion_msnm
FROM zonas_estudio z
LEFT JOIN estaciones e ON ST_Contains(z.poligono, ST_Force2D(e.geom));
