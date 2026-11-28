# Sistema Web de Monitoreo de Contaminación Atmosférica

Plataforma web con visualización geográfica 2D/3D (DEM), interpolación espacial (**IDW** y **Kriging**), gestión de estaciones y analítica temporal.

## Estructura del Monorepo
- `/database`: Esquema SQL con **PostgreSQL + PostGIS** (`schema.sql`) y datos semilla (`seed_data.sql`). *(Responsable: Ernesto)*
- `/backend`: API REST en **FastAPI (Python)** con motores de interpolación espacial y carga CSV/Excel. *(Responsable: Erick)*
- `/frontend`: Interfaz web en **React + Vite + Tailwind + Deck.gl + MapLibre GL**. *(Responsable: Barrientos)*

## Flujo de Trabajo Git (Sprint 5 Días)
- `main`: Versión estable lista para producción / AWS.
- `dev`: Rama de integración diaria (merge obligatorio cada noche).
- Ramas por módulo: `feat/database`, `feat/backend`, `feat/frontend`.
