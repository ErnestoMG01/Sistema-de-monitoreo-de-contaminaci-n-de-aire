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

## Conexión con el backend (rama feat/backend de Erick)
El frontend ya usa estos endpoints reales (todos con `Authorization: Bearer <token>` cuando hay sesión):

| Uso | Endpoint |
|---|---|
| Login | `POST /api/auth/login` → `{access_token, user}` |
| Estaciones | `GET/POST /api/estaciones`, `PATCH /api/estaciones/{id}/estado` |
| Zonas | `GET/POST /api/zonas` (POST recibe `coordenadas:[[lng,lat],...]`) |
| Mediciones | `GET /api/mediciones?limit=1000&offset=N`, `POST /api/mediciones`, `POST /api/mediciones/importar` (campo `file`) |
| Umbrales | `GET /api/umbrales` |
| Mapa | `GET /api/interpolacion?contaminante=&metodo=&fecha=` |

Si el backend no responde, el frontend cae a modo demo. Si responde con error (401, 403, 422...), muestra el mensaje del servidor.

**Pendientes con Erick:**
1. Roles: hoy `POST/PUT/PATCH estaciones` es solo ADMIN y `POST zonas` es ADMIN y ANALISTA. El PDF dice que la pantalla de estaciones y polígonos es para Admin y Técnico.
2. CORS: agregar en `CORS_ORIGINS` el origen del frontend (`http://localhost:5173`, `http://localhost:4173` y la URL de S3/Amplify).
3. Correr `python scripts/init_demo_passwords.py` para que los accesos rápidos funcionen con login real (Admin123!, Tecnico123!, Analista123!, Consulta123!).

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
