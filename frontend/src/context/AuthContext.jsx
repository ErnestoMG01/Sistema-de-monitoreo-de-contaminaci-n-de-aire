import React, { createContext, useContext, useState, useCallback } from 'react';
import * as api from '../lib/api';
import { USUARIOS_DEMO } from '../lib/mockData';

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

  /** Acceso rápido de demostración: entra directo con un rol (útil para el video). */
  const loginRapido = useCallback(rol => {
    const user = USUARIOS_DEMO.find(u => u.rol === rol);
    guardar({ user, token: null });
    return user;
  }, [guardar]);

  const logout = useCallback(() => guardar(null), [guardar]);

  const user = session?.user || null;
  const can = useCallback((roles) => !!user && (!roles || roles.includes(user.rol)), [user]);

  return (
    <AuthContext.Provider value={{ user, login, loginRapido, logout, can }}>
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);
