from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
import numpy as np
from scipy.spatial import cKDTree
from pykrige.ok import OrdinaryKriging

from .auth import router as auth_router
from .database import verificar_conexion_postgis

app = FastAPI(title="API Monitoreo Contaminación del Aire", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Registro del router de Autenticación JWT y Roles (Responsabilidad de Ernesto - RF-10)
app.include_router(auth_router)

@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "servicio": "Backend GIS Contaminación",
        "database": verificar_conexion_postgis(),
    }

def interpolar_idw(lons, lats, vals, grid_lon, grid_lat, power=2):
    tree = cKDTree(np.c_[lons, lats])
    xi, yi = np.meshgrid(grid_lon, grid_lat)
    dist, idx = tree.query(np.c_[xi.ravel(), yi.ravel()], k=min(len(vals), 6))
    dist = np.where(dist == 0, 1e-10, dist)
    w = 1.0 / (dist ** power)
    z = np.sum(w * vals[idx], axis=1) / np.sum(w, axis=1)
    return z.reshape(xi.shape)

def interpolar_kriging(lons, lats, vals, grid_lon, grid_lat):
    OK = OrdinaryKriging(lons, lats, vals, variogram_model="spherical", verbose=False, enable_plotting=False)
    z, _ = OK.execute("grid", grid_lon, grid_lat)
    return np.maximum(z.data, 0)
