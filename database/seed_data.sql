-- ============================================================================
-- DATOS SEMILLA DE PRUEBA (Zona Metropolitana de Tuxtla Gutiérrez / Chiapa de Corzo)
-- Incluye:
--   - 4 Usuarios con los 4 roles del sistema (RF-10)
--   - 6 Umbrales normativos de contaminantes (PM2.5, PM10, NO2, SO2, CO, O3)
--   - 4 Polígonos geográficos en zonas_estudio con geometría PostGIS (SRID 4326)
--   - 12 Estaciones georreferenciadas con altitud real (510 m a 920 msnm)
--   - 30 días de mediciones cada 3 horas (2,880 registros sintéticos realistas)
-- ============================================================================

-- 1. Usuarios por rol con hashes bcrypt reales (compatibles con backend/app/core/security.py)
-- Contraseñas de demostración (una por rol):
--   admin@aire.mx    -> Admin123!
--   tecnico@aire.mx  -> Tecnico123!
--   analista@aire.mx -> Analista123!
--   consulta@aire.mx -> Consulta123!
-- database/init_db.py vuelve a generar estos hashes al ejecutarse, por lo que el seed
-- también funciona de forma independiente con psql.
INSERT INTO usuarios (nombre, email, password_hash, rol, activo) VALUES
('Ernesto Montes (Admin DBA)', 'admin@aire.mx', '$2b$12$op.3T6LMHRyNaTpRxJU1Uu60G462gtlAz3E9XOXSzM5sr5jb85eL2', 'ADMIN', TRUE),
('Erick Técnico Operativo', 'tecnico@aire.mx', '$2b$12$F2L1Ywso7rTHVjPP29/GRuSZZSVDM/PmClkBWnoK3rZFVGA/3OSOa', 'TECNICO', TRUE),
('Barrientos Analista GIS', 'analista@aire.mx', '$2b$12$rufiDmRkBCgwN4iIZHE6euHx9xUue6oK.QZ29x8ewKQwCZ3CR5OPW', 'ANALISTA', TRUE),
('Invitado Consulta Pública', 'consulta@aire.mx', '$2b$12$fnwtqXE05IIU/xDtJvooNeOjOGnt5IQ5Oxa9lkG2a2CHWB6JYUMaa', 'CONSULTA', TRUE);

-- 2. Umbrales normativos de calidad del aire
INSERT INTO umbrales_config (contaminante, nombre_mostrar, unidad, limite_bueno, limite_moderado, limite_alto, limite_critico) VALUES
('pm25', 'Material Particulado PM2.5', 'ug/m3', 12.0, 35.4, 55.4, 150.4),
('pm10', 'Material Particulado PM10', 'ug/m3', 54.0, 154.0, 254.0, 354.0),
('no2',  'Dióxido de Nitrógeno (NO2)', 'ppb',   53.0, 100.0, 360.0, 649.0),
('so2',  'Dióxido de Azufre (SO2)',    'ppb',   35.0,  75.0, 185.0, 304.0),
('co',   'Monóxido de Carbono (CO)',   'ppm',    4.4,   9.4,  12.4,  15.4),
('o3',   'Ozono Troposférico (O3)',    'ppb',   54.0,  70.0,  85.0, 105.0);

-- 3. Zonas de estudio (Polígonos PostGIS cerrados en SRID 4326)
INSERT INTO zonas_estudio (nombre, descripcion, tipo_zona, poligono, elevacion_promedio_msnm, creado_por) VALUES
(
    'Cuenca Central Urbana Tuxtla',
    'Valle central con alta densidad vehicular y retención térmica por efecto cuenca',
    'URBANA',
    ST_GeomFromText('POLYGON((-93.1450 16.7420, -93.0950 16.7420, -93.0950 16.7680, -93.1450 16.7680, -93.1450 16.7420))', 4326),
    535.00,
    1
),
(
    'Corredor Industrial y Carretero Oriente',
    'Zona de tránsito de carga pesada, plantas de transformación y salida hacia Chiapa de Corzo',
    'INDUSTRIAL',
    ST_GeomFromText('POLYGON((-93.0950 16.7200, -93.0350 16.7200, -93.0350 16.7580, -93.0950 16.7580, -93.0950 16.7200))', 4326),
    495.00,
    1
),
(
    'Reserva Ecológica Cañón del Sumidero Norte',
    'Macizo montañoso norte de referencia limpia y monitoreo de dispersión orográfica',
    'ECOLOGICA',
    ST_GeomFromText('POLYGON((-93.1400 16.7680, -93.0700 16.7680, -93.0700 16.8150, -93.1400 16.8150, -93.1400 16.7680))', 4326),
    860.00,
    1
),
(
    'Meseta Sur Copoya - Cerro Mactumatzá',
    'Talud sur de alta elevación (800-920 msnm) para validación de gradiente altitudinal 3D',
    'RESIDENCIAL',
    ST_GeomFromText('POLYGON((-93.1550 16.6980, -93.0950 16.6980, -93.0950 16.7420, -93.1550 16.7420, -93.1550 16.6980))', 4326),
    835.00,
    1
);

-- 4. 12 Estaciones de Monitoreo con variedad espacial y altitudinal para Interpolación IDW/Kriging y Terreno 3D
INSERT INTO estaciones (codigo, nombre, descripcion, ubicacion_texto, latitud, longitud, elevacion_msnm, geom, activa) VALUES
('EST-01', 'Centro Histórico',           'Zona comercial de alta congestión vehicular',          'Parque Central, Tuxtla Gtz.',            16.7530, -93.1156, 530.0, ST_SetSRID(ST_MakePoint(-93.1156, 16.7530, 530.0), 4326), TRUE),
('EST-02', 'Terán Poniente',             'Acceso carretero poniente y zona habitacional',        'Boulevard Belisario Domínguez Km 1081',  16.7585, -93.1580, 568.0, ST_SetSRID(ST_MakePoint(-93.1580, 16.7585, 568.0), 4326), TRUE),
('EST-03', 'Cañón del Sumidero Sur',     'Estación ecológica elevada en borde de cañón',         'Mirador La Ceiba, Parque Nacional',      16.7910, -93.0950, 890.0, ST_SetSRID(ST_MakePoint(-93.0950, 16.7910, 890.0), 4326), TRUE),
('EST-04', 'Zona Industrial Oriente',    'Corredor industrial y transporte de carga',            'Libramiento Sur Oriente Km 4.5',         16.7320, -93.0710, 510.0, ST_SetSRID(ST_MakePoint(-93.0710, 16.7320, 510.0), 4326), TRUE),
('EST-05', 'Copoya Mirador',             'Meseta sur de alta elevación',                         'Calzada a Copoya S/N',                   16.7120, -93.1210, 845.0, ST_SetSRID(ST_MakePoint(-93.1210, 16.7120, 845.0), 4326), TRUE),
('EST-06', 'Parque Joyyo Mayu',          'Pulmón verde urbano sector norte-poniente',            'Prolongación 5a Norte Poniente',         16.7660, -93.1340, 545.0, ST_SetSRID(ST_MakePoint(-93.1340, 16.7660, 545.0), 4326), TRUE),
('EST-07', 'Ciudad Universitaria UNICACH','Zona escolar y corredor norte',                       'Libramiento Norte Poniente 1150',        16.7745, -93.1180, 610.0, ST_SetSRID(ST_MakePoint(-93.1180, 16.7745, 610.0), 4326), TRUE),
('EST-08', 'Cerro Mactumatzá Antenas',   'Punto más alto de control meteorológico y ozono',      'Cumbre Cerro Mactumatzá',                16.7215, -93.1465, 920.0, ST_SetSRID(ST_MakePoint(-93.1465, 16.7215, 920.0), 4326), TRUE),
('EST-09', 'Patria Nueva Oriente',       'Zona densamente poblada al nororiente del valle',      'Av. Central Oriente y Calle Robles',     16.7640, -93.0815, 552.0, ST_SetSRID(ST_MakePoint(-93.0815, 16.7640, 552.0), 4326), TRUE),
('EST-10', 'Real del Bosque Sur-Poniente','Desarrollo residencial de expansión sur-poniente',    'Boulevard Real del Bosque',              16.7310, -93.1690, 625.0, ST_SetSRID(ST_MakePoint(-93.1690, 16.7310, 625.0), 4326), TRUE),
('EST-11', 'Ribera Cahuaré / Grijalva',  'Punto más bajo en margen del Río Grijalva y ladrilleras','Carretera Tuxtla - Chiapa de Corzo',  16.7185, -93.0420, 415.0, ST_SetSRID(ST_MakePoint(-93.0420, 16.7185, 415.0), 4326), TRUE),
('EST-12', 'San Fernando Mirador Norte', 'Vertiente norte de salida de vientos dominantes',      'Km 8 Carretera a San Fernando',          16.8020, -93.1390, 875.0, ST_SetSRID(ST_MakePoint(-93.1390, 16.8020, 875.0), 4326), TRUE);

-- 5. Generación determinista/realista de 30 días de mediciones (cada 3 horas = 240 mediciones por estación = 2,880 filas totales)
-- Modela inversión térmica y efecto topográfico:
--   * Las estaciones bajas/industriales (EST-01, EST-04, EST-11) presentan picos altos/críticos de PM2.5, PM10, NO2 y SO2.
--   * Las estaciones de alta montaña (EST-03, EST-05, EST-08, EST-12) presentan menor material particulado pero mayor Ozono (O3) diurno y mayor velocidad de viento.
INSERT INTO mediciones (
    estacion_id,
    fecha_hora,
    pm25,
    pm10,
    no2,
    so2,
    co,
    o3,
    temperatura_c,
    viento_velocidad_ms,
    viento_direccion_deg,
    registrado_por
)
SELECT
    e.id,
    ts,
    -- PM2.5: más alto en zonas bajas/industriales y en horas pico (7-9h y 18-21h)
    ROUND(GREATEST(4.0, (
        CASE
            WHEN e.codigo IN ('EST-04', 'EST-11') THEN 46.0
            WHEN e.codigo IN ('EST-01', 'EST-09', 'EST-02') THEN 31.0
            WHEN e.elevacion_msnm >= 800 THEN 11.5
            ELSE 21.0
        END
        + (CASE WHEN EXTRACT(HOUR FROM ts) IN (6, 9, 18, 21) THEN 14.5 ELSE -3.0 END)
        + (SIN(EXTRACT(EPOCH FROM ts) / 43200.0 + e.id) * 9.5)
    ))::numeric, 2) AS pm25,

    -- PM10: correlacionado con PM2.5 y polvo urbano
    ROUND(GREATEST(12.0, (
        CASE
            WHEN e.codigo IN ('EST-04', 'EST-11') THEN 138.0
            WHEN e.codigo IN ('EST-01', 'EST-09', 'EST-02') THEN 88.0
            WHEN e.elevacion_msnm >= 800 THEN 34.0
            ELSE 58.0
        END
        + (CASE WHEN EXTRACT(HOUR FROM ts) IN (6, 9, 18, 21) THEN 32.0 ELSE -8.0 END)
        + (COS(EXTRACT(EPOCH FROM ts) / 43200.0 + e.id) * 22.0)
    ))::numeric, 2) AS pm10,

    -- NO2 (ppb): emisiones vehiculares
    ROUND(GREATEST(5.0, (
        CASE
            WHEN e.codigo IN ('EST-01', 'EST-04', 'EST-02') THEN 78.0
            WHEN e.elevacion_msnm >= 800 THEN 19.0
            ELSE 44.0
        END
        + (CASE WHEN EXTRACT(HOUR FROM ts) IN (6, 9, 18, 21) THEN 24.0 ELSE -6.0 END)
        + (SIN(EXTRACT(EPOCH FROM ts) / 21600.0 + e.id) * 14.0)
    ))::numeric, 2) AS no2,

    -- SO2 (ppb): actividad industrial y ladrilleras (EST-04 y EST-11)
    ROUND(GREATEST(2.0, (
        CASE
            WHEN e.codigo IN ('EST-04', 'EST-11') THEN 64.0
            WHEN e.codigo IN ('EST-01', 'EST-09') THEN 28.0
            ELSE 11.0
        END
        + (COS(EXTRACT(EPOCH FROM ts) / 36000.0 + e.id) * 12.0)
    ))::numeric, 2) AS so2,

    -- CO (ppm): combustión vehicular
    ROUND(GREATEST(0.3, (
        CASE
            WHEN e.codigo IN ('EST-01', 'EST-04', 'EST-02') THEN 5.8
            WHEN e.elevacion_msnm >= 800 THEN 1.1
            ELSE 2.9
        END
        + (CASE WHEN EXTRACT(HOUR FROM ts) IN (6, 9, 18, 21) THEN 2.4 ELSE -0.4 END)
        + (SIN(EXTRACT(EPOCH FROM ts) / 28800.0 + e.id) * 1.1)
    ))::numeric, 2) AS co,

    -- O3 (ppb): fotoquímico, más alto al mediodía/tarde (12-15h) y en cotas altas
    ROUND(GREATEST(8.0, (
        CASE
            WHEN e.elevacion_msnm >= 800 THEN 58.0
            WHEN e.codigo IN ('EST-01', 'EST-04') THEN 49.0
            ELSE 42.0
        END
        + (CASE WHEN EXTRACT(HOUR FROM ts) IN (12, 15) THEN 26.0 ELSE -10.0 END)
        + (SIN(EXTRACT(EPOCH FROM ts) / 43200.0 - e.id) * 11.0)
    ))::numeric, 2) AS o3,

    -- Temperatura (°C): disminuye ~0.65 °C por cada 100m de altitud y varía día/noche
    ROUND((
        29.5
        - ((e.elevacion_msnm - 500.0) * 0.0065)
        + (CASE WHEN EXTRACT(HOUR FROM ts) IN (12, 15) THEN 4.5 WHEN EXTRACT(HOUR FROM ts) IN (0, 3, 6) THEN -3.8 ELSE 0.5 END)
    )::numeric, 1) AS temperatura_c,

    -- Velocidad del viento (m/s): mayor en crestas expuestas
    ROUND(GREATEST(0.5, (
        2.2
        + ((e.elevacion_msnm - 400.0) / 180.0)
        + (ABS(SIN(EXTRACT(EPOCH FROM ts) / 21600.0 + e.id)) * 2.8)
    ))::numeric, 1) AS viento_velocidad_ms,

    -- Dirección del viento (0-360°): flujo predominante WNW/NNE encauzado por el cañón
    MOD((285 + (e.id * 11) + FLOOR(SIN(EXTRACT(EPOCH FROM ts) / 43200.0) * 35)::int), 360)::smallint AS viento_direccion_deg,

    2 AS registrado_por
FROM estaciones e
CROSS JOIN generate_series(
    DATE_TRUNC('hour', NOW()) - INTERVAL '30 days',
    DATE_TRUNC('hour', NOW()),
    INTERVAL '3 hours'
) AS ts
ON CONFLICT (estacion_id, fecha_hora) DO NOTHING;
