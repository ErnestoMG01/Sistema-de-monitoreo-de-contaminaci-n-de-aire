import numpy as np
from pykrige.ok import OrdinaryKriging
from scipy.spatial import cKDTree


def interpolar_idw(lons, lats, vals, grid_lon, grid_lat, power=2):
    """Interpolación espacial Inverse Distance Weighting (IDW)."""
    lons_arr = np.asarray(lons, dtype=float)
    lats_arr = np.asarray(lats, dtype=float)
    vals_arr = np.asarray(vals, dtype=float)
    grid_lon_arr = np.asarray(grid_lon, dtype=float)
    grid_lat_arr = np.asarray(grid_lat, dtype=float)

    tree = cKDTree(np.c_[lons_arr, lats_arr])
    xi, yi = np.meshgrid(grid_lon_arr, grid_lat_arr)
    k = min(len(vals_arr), 6)
    dist, idx = tree.query(np.c_[xi.ravel(), yi.ravel()], k=k)

    if k == 1:
        dist = dist[:, np.newaxis]
        idx = idx[:, np.newaxis]

    dist = np.where(dist == 0, 1e-10, dist)
    w = 1.0 / (dist ** power)
    z = np.sum(w * vals_arr[idx], axis=1) / np.sum(w, axis=1)
    return z.reshape(xi.shape)


def interpolar_kriging(lons, lats, vals, grid_lon, grid_lat):
    """Interpolación geoestadística Ordinary Kriging con variograma esférico."""
    lons_arr = np.asarray(lons, dtype=float)
    lats_arr = np.asarray(lats, dtype=float)
    vals_arr = np.asarray(vals, dtype=float)
    grid_lon_arr = np.asarray(grid_lon, dtype=float)
    grid_lat_arr = np.asarray(grid_lat, dtype=float)

    ok = OrdinaryKriging(
        lons_arr,
        lats_arr,
        vals_arr,
        variogram_model="spherical",
        verbose=False,
        enable_plotting=False,
    )
    z, _ = ok.execute("grid", grid_lon_arr, grid_lat_arr)
    return np.maximum(z.data, 0)
