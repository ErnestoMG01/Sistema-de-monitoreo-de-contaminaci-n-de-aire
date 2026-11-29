import React, { createContext, useContext, useEffect, useState, useCallback } from 'react';
import * as api from '../lib/api';
import { UMBRALES_DEFAULT } from '../lib/constants';
import { useAuth } from './AuthContext';

const DataContext = createContext(null);

/** Datos compartidos entre pantallas: estaciones, zonas, mediciones y umbrales. */
export function DataProvider({ children }) {
  const { user } = useAuth();
  const [estaciones, setEstaciones] = useState([]);
  const [zonas, setZonas] = useState([]);
  const [mediciones, setMediciones] = useState([]);
  const [umbrales, setUmbrales] = useState(UMBRALES_DEFAULT);
  const [cargando, setCargando] = useState(false);
  const [error, setError] = useState(null);

  const recargar = useCallback(async () => {
    setCargando(true);
    setError(null);
    try {
      const [e, z, m, u] = await Promise.all([
        api.getEstaciones(), api.getZonas(), api.getMediciones(), api.getUmbrales()
      ]);
      setEstaciones(e); setZonas(z); setMediciones(m); setUmbrales(u);
    } catch (err) {
      setError(err.message || 'No se pudieron cargar los datos');
    } finally {
      setCargando(false);
    }
  }, []);

  useEffect(() => { if (user) recargar(); }, [user, recargar]);

  return (
    <DataContext.Provider value={{ estaciones, zonas, mediciones, umbrales, cargando, error, recargar }}>
      {children}
    </DataContext.Provider>
  );
}

export const useData = () => useContext(DataContext);
