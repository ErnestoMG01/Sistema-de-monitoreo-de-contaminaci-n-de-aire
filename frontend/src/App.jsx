import React from 'react';
import { Routes, Route, Navigate, useLocation } from 'react-router-dom';
import { useAuth } from './context/AuthContext';
import Layout, { MENU } from './components/Layout';
import Login from './pages/Login';
import Explorador from './pages/Explorador';
import Estaciones from './pages/Estaciones';
import Mediciones from './pages/Mediciones';
import Analitica from './pages/Analitica';

/** Protege una ruta: exige sesión y, si se indica, uno de los roles permitidos. */
function Protegida({ roles, children }) {
  const { user } = useAuth();
  const loc = useLocation();
  if (!user) return <Navigate to="/login" state={{ from: loc }} replace />;
  if (roles && !roles.includes(user.rol)) return <Navigate to="/" replace />;
  return children;
}

export default function App() {
  const { user } = useAuth();
  const rolesDe = to => MENU.find(m => m.to === to).roles;

  return (
    <Routes>
      <Route path="/login" element={user ? <Navigate to="/" replace /> : <Login />} />
      <Route element={<Protegida><Layout /></Protegida>}>
        <Route path="/" element={<Explorador />} />
        <Route path="/estaciones" element={<Protegida roles={rolesDe('/estaciones')}><Estaciones /></Protegida>} />
        <Route path="/mediciones" element={<Protegida roles={rolesDe('/mediciones')}><Mediciones /></Protegida>} />
        <Route path="/analitica" element={<Protegida roles={rolesDe('/analitica')}><Analitica /></Protegida>} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
