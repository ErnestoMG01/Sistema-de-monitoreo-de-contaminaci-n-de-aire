import React, { createContext, useContext, useState, useCallback, useEffect } from 'react';
import * as api from '../lib/api';

const AuthContext = createContext(null);
const KEY = 'aire.session';

function leer() {
  try { return JSON.parse(localStorage.getItem(KEY)) || null; } catch { return null; }
}

export function AuthProvider({ children }) {
  const [session, setSession] = useState(() => {
    const s = leer();
    if (s?.token) api.setToken(s.token);
    return s;
  });

  const guardar = useCallback(s => {
    setSession(s);
    api.setToken(s?.token || null);
    try { s ? localStorage.setItem(KEY, JSON.stringify(s)) : localStorage.removeItem(KEY); } catch { /* noop */ }
  }, []);

  const login = useCallback(async (email, password) => {
    const res = await api.login(email, password);
    guardar({ user: res.user, token: res.token || null });
    return res.user;
  }, [guardar]);

  /** Acceso rápido de demostración: inicia sesión con el usuario demo del rol (real si hay backend). */
  const loginRapido = useCallback(async rol => {
    const res = await api.loginDemo(rol);
    guardar({ user: res.user, token: res.token || null });
    return res.user;
  }, [guardar]);

  const logout = useCallback(() => guardar(null), [guardar]);

  // Si el backend responde 401 (token vencido o inválido) se cierra la sesión
  useEffect(() => {
    const h = () => guardar(null);
    window.addEventListener('api-unauthorized', h);
    return () => window.removeEventListener('api-unauthorized', h);
  }, [guardar]);

  const user = session?.user || null;
  const can = useCallback((roles) => !!user && (!roles || roles.includes(user.rol)), [user]);

  return (
    <AuthContext.Provider value={{ user, login, loginRapido, logout, can }}>
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);
