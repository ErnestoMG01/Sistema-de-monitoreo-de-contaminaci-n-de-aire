import numpy as np
from pykrige.ok import OrdinaryKriging
from scipy.spatial import cKDTree


def calcular_idw(
    lons: list[float] | np.ndarray,
    lats: list[float] | np.ndarray,
    vals: list[float] | np.ndarray,
    grid_lon: list[float] | np.ndarray,
    grid_lat: list[float] | np.ndarray,
    power: float = 2.0,
) -> np.ndarray:
    """Interpolación espacial Inverse Distance Weighting (IDW) que siempre retorna matriz 2D."""
    lons_arr = np.asarray(lons, dtype=float).ravel()
    lats_arr = np.asarray(lats, dtype=float).ravel()
    vals_arr = np.asarray(vals, dtype=float).ravel()
    grid_lon_arr = np.asarray(grid_lon, dtype=float).ravel()
    grid_lat_arr = np.asarray(grid_lat, dtype=float).ravel()

    if len(vals_arr) == 0:
        raise ValueError("Se requiere al menos un punto para interpolar con IDW.")

    tree = cKDTree(np.c_[lons_arr, lats_arr])
    xi, yi = np.meshgrid(grid_lon_arr, grid_lat_arr)
    k = min(len(vals_arr), 6)
    dist, idx = tree.query(np.c_[xi.ravel(), yi.ravel()], k=k)

    # Asegurar forma 2D (n_puntos, k) incluso cuando k == 1
    dist = np.asarray(dist, dtype=float)
    idx = np.asarray(idx, dtype=int)
    if dist.ndim == 1:
        dist = dist[:, np.newaxis]
        idx = idx[:, np.newaxis]

    dist = np.where(dist == 0, 1e-10, dist)
    w = 1.0 / (dist ** power)
    z = np.sum(w * vals_arr[idx], axis=1) / np.sum(w, axis=1)
    return np.maximum(z.reshape(xi.shape), 0.0)


def interpolar_idw(lons, lats, vals, grid_lon, grid_lat, power=2):
    """Alias de compatibilidad para calcular_idw."""
    return calcular_idw(lons, lats, vals, grid_lon, grid_lat, power=power)


def calcular_kriging(
    lons: list[float] | np.ndarray,
    lats: list[float] | np.ndarray,
    vals: list[float] | np.ndarray,
    grid_lon: list[float] | np.ndarray,
    grid_lat: list[float] | np.ndarray,
) -> tuple[np.ndarray, str, str | None]:
    """
    Interpolación geoestadística Ordinary Kriging con variograma esférico.
    Aplica fallback automático a IDW si hay < 4 estaciones, varianza cero o colinealidad.
    Retorna: (matriz_2d, metodo_aplicado, advertencia)
    """
    lons_arr = np.asarray(lons, dtype=float).ravel()
    lats_arr = np.asarray(lats, dtype=float).ravel()
    vals_arr = np.asarray(vals, dtype=float).ravel()
    grid_lon_arr = np.asarray(grid_lon, dtype=float).ravel()
    grid_lat_arr = np.asarray(grid_lat, dtype=float).ravel()

    if len(vals_arr) < 4:
        z_idw = calcular_idw(lons_arr, lats_arr, vals_arr, grid_lon_arr, grid_lat_arr)
        return (
            z_idw,
            "idw_fallback",
            "Se aplicó IDW como respaldo porque Kriging requiere al menos 4 estaciones con datos.",
        )

    if float(np.var(vals_arr)) == 0.0:
        z_idw = calcular_idw(lons_arr, lats_arr, vals_arr, grid_lon_arr, grid_lat_arr)
        return (
            z_idw,
            "idw_fallback",
            "Se aplicó IDW como respaldo porque las mediciones presentan varianza cero.",
        )

    try:
        ok = OrdinaryKriging(
            lons_arr,
            lats_arr,
            vals_arr,
            variogram_model="spherical",
            verbose=False,
            enable_plotting=False,
        )
        z, _ = ok.execute("grid", grid_lon_arr, grid_lat_arr)
        z_arr = np.asarray(z.data if hasattr(z, "data") else z, dtype=float)
        if np.isnan(z_arr).any():
            raise ValueError("OrdinaryKriging produjo valores NaN.")
        return np.maximum(z_arr, 0.0), "kriging", None
    except Exception as exc:
        z_idw = calcular_idw(lons_arr, lats_arr, vals_arr, grid_lon_arr, grid_lat_arr)
        return (
            z_idw,
            "idw_fallback",
            f"Se aplicó IDW como respaldo ante error en Kriging ({exc}).",
        )


def interpolar_kriging(lons, lats, vals, grid_lon, grid_lat):
    """Alias de compatibilidad que devuelve únicamente la matriz interpolada."""
    z, _, _ = calcular_kriging(lons, lats, vals, grid_lon, grid_lat)
    return z
