-- ============================================================================
-- DATOS SEMILLA DE PRUEBA (Tuxtla Gutiérrez / Zona Metropolitana)
-- ============================================================================

INSERT INTO usuarios (nombre, email, password_hash, rol) VALUES
('Ernesto Montes', 'admin@aire.mx', '$2b$12$demo_hash_admin', 'ADMIN'),
('Erick Técnico', 'tecnico@aire.mx', '$2b$12$demo_hash_tecnico', 'TECNICO'),
('Barrientos Analista', 'analista@aire.mx', '$2b$12$demo_hash_analista', 'ANALISTA'),
('Invitado Consulta', 'consulta@aire.mx', '$2b$12$demo_hash_consulta', 'CONSULTA');

INSERT INTO umbrales_config (contaminante, unidad, limite_bueno, limite_moderado, limite_alto, limite_critico) VALUES
('pm25', 'ug/m3', 12.0, 35.4, 55.4, 150.4),
('pm10', 'ug/m3', 54.0, 154.0, 254.0, 354.0),
('no2', 'ppb', 53.0, 100.0, 360.0, 649.0),
('so2', 'ppb', 35.0, 75.0, 185.0, 304.0),
('co', 'ppm', 4.4, 9.4, 12.4, 15.4),
('o3', 'ppb', 54.0, 70.0, 85.0, 105.0);

INSERT INTO estaciones (codigo, nombre, descripcion, ubicacion_texto, latitud, longitud, elevacion_msnm, geom) VALUES
('EST-01', 'Centro Histórico', 'Zona comercial alta densidad vehicular', 'Parque Central, Tuxtla Gtz.', 16.7530, -93.1156, 530, ST_SetSRID(ST_MakePoint(-93.1156, 16.7530, 530), 4326)),
('EST-02', 'Terán Poniente', 'Zona residencial y acceso carretero', 'Boulevard Belisario Domínguez', 16.7585, -93.1520, 565, ST_SetSRID(ST_MakePoint(-93.1520, 16.7585, 565), 4326)),
('EST-03', 'Cañón del Sumidero Sur', 'Estación de referencia ecológica elevada', 'Mirador La Ceiba', 16.7910, -93.0950, 890, ST_SetSRID(ST_MakePoint(-93.0950, 16.7910, 890), 4326)),
('EST-04', 'Zona Industrial Oriente', 'Corredor industrial y transporte pesado', 'Libramiento Sur Oriente', 16.7320, -93.0710, 510, ST_SetSRID(ST_MakePoint(-93.0710, 16.7320, 510), 4326)),
('EST-05', 'Copoya Mirador', 'Meseta sur de alta elevación', 'Calzada a Copoya', 16.7120, -93.1210, 845, ST_SetSRID(ST_MakePoint(-93.1210, 16.7120, 845), 4326)),
('EST-06', 'Parque Joyyo Mayu', 'Área verde urbana norte', 'Prolongación 5a Norte', 16.7660, -93.1340, 545, ST_SetSRID(ST_MakePoint(-93.1340, 16.7660, 545), 4326));

-- Generar mediciones sintéticas realistas para los últimos 7 días
INSERT INTO mediciones (estacion_id, fecha_hora, pm25, pm10, no2, so2, co, o3, temperatura_c, viento_velocidad_ms, viento_direccion_deg, registrado_por)
SELECT
    e.id,
    ts,
    ROUND((15 + (e.id * 6.5) + (RANDOM() * 18))::numeric, 2),
    ROUND((30 + (e.id * 11.0) + (RANDOM() * 25))::numeric, 2),
    ROUND((18 + (e.id * 4.2) + (RANDOM() * 15))::numeric, 2),
    ROUND((5 + (e.id * 1.8) + (RANDOM() * 8))::numeric, 2),
    ROUND((0.8 + (e.id * 0.4) + (RANDOM() * 1.5))::numeric, 2),
    ROUND((25 + (e.id * 3.5) + (RANDOM() * 20))::numeric, 2),
    ROUND((24 + (RANDOM() * 9))::numeric, 1),
    ROUND((1.5 + (RANDOM() * 4.5))::numeric, 1),
    FLOOR(RANDOM() * 360)::smallint,
    2
FROM estaciones e
CROSS JOIN generate_series(
    NOW() - INTERVAL '7 days',
    NOW(),
    INTERVAL '6 hours'
) AS ts;
