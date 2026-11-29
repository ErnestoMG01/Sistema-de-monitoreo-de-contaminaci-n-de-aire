# Frontend · Módulo 3 (React + MapLibre + Deck.gl)

## Cómo correrlo
```bash
cd frontend
npm install
npm run dev        # http://localhost:5173
```
Sin backend funciona en **modo demo** (datos simulados, insignia ámbar arriba a la derecha).
Si `VITE_API_URL` responde, usa el backend real (insignia verde "Conectado al backend").

Accesos rápidos en el login: Administrador, Técnico, Analista, Consulta.
Con correo/contraseña en modo demo: `admin@aire.mx`, `tecnico@aire.mx`, `analista@aire.mx`, `consulta@aire.mx` · contraseña `demo123`.

## Qué ve cada rol
| Pantalla | Admin | Técnico | Analista | Consulta |
|---|:-:|:-:|:-:|:-:|
| Explorador GIS 2D/3D | ✔ | ✔ | ✔ | ✔ |
| Estaciones y polígonos | ✔ | ✔ | | |
| Carga de mediciones | ✔ | ✔ | | |
| Analítica y zonas críticas | ✔ | | ✔ | ✔ |

## Estructura
```
src/
  lib/constants.js      contaminantes, umbrales, escala de colores (verde→morado)
  lib/mockData.js       estaciones del seed + mediciones simuladas + IDW local (solo demo)
  lib/api.js            TODAS las llamadas al backend (con respaldo a demo)
  lib/importar.js       lectura y validación de CSV / Excel
  context/              AuthContext (rol) y DataContext (datos compartidos)
  components/           Layout (menú por rol), Mapa3DContaminacion, DibujaPoligono, ui
  pages/                Login, Explorador, Estaciones, Mediciones, Analitica
```

## Contrato de API que el frontend espera (para coordinar con Erick)
Todos los endpoints cuelgan de `VITE_API_URL`. Si alguno falla, esa pantalla cae a demo.

| Método y ruta | Respuesta / cuerpo |
|---|---|
| `POST /api/auth/login` `{email,password}` | `{ user:{id,nombre,email,rol}, token }` (rol: ADMIN, TECNICO, ANALISTA, CONSULTA) |
| `GET /api/estaciones` | `[{id,codigo,nombre,descripcion,ubicacion_texto,latitud,longitud,elevacion_msnm,activa}]` |
| `POST /api/estaciones` | cuerpo igual al de arriba sin `id` |
| `PATCH /api/estaciones/{id}` `{activa}` | estación actualizada |
| `GET /api/zonas` / `POST /api/zonas` | `{id,nombre,descripcion,elevacion_promedio_msnm,geojson}` (`geojson` = Feature Polygon) |
| `GET /api/mediciones` | `[{id,estacion_id,estacion_codigo,fecha_hora,pm25,pm10,no2,so2,co,o3,temperatura_c,viento_velocidad_ms,viento_direccion_deg}]` |
| `POST /api/mediciones` | una medición (`estacion_id`, `fecha_hora` ISO y valores) |
| `POST /api/mediciones/importar` | `multipart` con campo `archivo` (CSV/XLSX) → `{importadas:n}` |
| `GET /api/umbrales` | `[{contaminante,unidad,limite_bueno,limite_moderado,limite_alto,limite_critico}]` |
| `GET /api/interpolacion?contaminante=pm25&metodo=idw\|kriging&fecha_hora=ISO` | `{ malla:[{lng,lat,valor,elevacion}], cell_size_m }` |

Notas para el backend: la malla debe ser de celdas **cuadradas** y `cell_size_m` es el lado de la celda en metros. CORS ya está abierto en `main.py`.

## Despliegue (video AWS · parte 3)
1. En el EC2 de Erick, abrir el puerto del API (8000) en el Security Group.
2. En `frontend/` crear `.env.production`:
   ```
   VITE_API_URL=http://IP_PUBLICA_DEL_EC2:8000
   ```
3. `npm run build` → genera la carpeta `dist/`.
4. **Opción A, Amplify:** consola de AWS → Amplify → *Deploy without Git* → arrastrar `dist/`.
   **Opción B, S3:** crear bucket → *Static website hosting* (index = `index.html`, error = `index.html`) → desactivar bloqueo de acceso público → política de lectura pública → subir el contenido de `dist/`.
5. Abrir la URL y mostrar el terreno 3D cargando en vivo.

⚠️ Si el sitio se sirve por **HTTPS** (Amplify) pero el API está en **HTTP** (IP del EC2), el navegador bloquea las llamadas (contenido mixto). Para el video usa S3 Static Website (HTTP) o pon el API detrás de HTTPS.

## Limitaciones conocidas
- El relieve 3D descarga tiles de AWS Open Data/CARTO y un worker de `unpkg.com`; necesita internet.
- En 3D la capa de estimación se coloca a la elevación interpolada de las estaciones, no sobre el DEM exacto, así que puede verse escalonada.
- En modo demo, "Kriging" es una aproximación local (kernel gaussiano); el Kriging real lo calcula el backend (PyKrige).
- El dibujo de polígonos es propio (clic en el mapa) en lugar de `@mapbox/mapbox-gl-draw`, que da problemas con MapLibre.
