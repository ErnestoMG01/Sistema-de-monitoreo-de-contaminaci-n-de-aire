import React, { useEffect, useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import { Map as MapIcon, MapPinned, Upload, BarChart3, LogOut, Wind, FlaskConical } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { getModo, resetDemo } from '../lib/api';
import { ROLES } from '../lib/constants';
import { Badge } from './ui';

// Qué roles ven cada opción del menú (RF-10.3)
export const MENU = [
  { to: '/', label: 'Explorador GIS', icon: MapIcon, roles: ['ADMIN', 'TECNICO', 'ANALISTA', 'CONSULTA'], end: true },
  { to: '/estaciones', label: 'Estaciones y polígonos', icon: MapPinned, roles: ['ADMIN', 'TECNICO'] },
  { to: '/mediciones', label: 'Carga de mediciones', icon: Upload, roles: ['ADMIN', 'TECNICO'] },
  { to: '/analitica', label: 'Analítica y zonas críticas', icon: BarChart3, roles: ['ADMIN', 'ANALISTA', 'CONSULTA'] }
];

export default function Layout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [modo, setModo] = useState(getModo());

  useEffect(() => {
    const h = e => setModo(e.detail);
    window.addEventListener('api-mode', h);
    return () => window.removeEventListener('api-mode', h);
  }, []);

  const items = MENU.filter(m => m.roles.includes(user.rol));

  return (
    <div className="flex h-full bg-slate-950">
      <aside className="flex w-16 flex-shrink-0 flex-col border-r border-slate-800 bg-slate-900 md:w-64">
        <div className="flex items-center gap-3 border-b border-slate-800 px-4 py-5">
          <div className="grid h-9 w-9 flex-shrink-0 place-items-center rounded-lg bg-sky-500/15 text-sky-400">
            <Wind className="h-5 w-5" />
          </div>
          <div className="hidden md:block">
            <p className="text-sm font-semibold leading-tight text-white">Monitoreo del Aire</p>
            <p className="text-xs text-slate-400">Tuxtla Gutiérrez</p>
          </div>
        </div>

        <nav className="flex-1 space-y-1 p-2 md:p-3" aria-label="Navegación principal">
          {items.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              title={label}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm transition ${
                  isActive ? 'bg-sky-500/15 text-sky-300' : 'text-slate-300 hover:bg-slate-800 hover:text-white'
                }`}
            >
              <Icon className="h-5 w-5 flex-shrink-0" />
              <span className="hidden md:inline">{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="border-t border-slate-800 p-2 md:p-3">
          <div className="mb-2 hidden rounded-lg bg-slate-950 p-3 md:block">
            <p className="truncate text-sm font-medium text-white">{user.nombre}</p>
            <p className="text-xs text-slate-400">{ROLES[user.rol]}</p>
          </div>
          <button
            onClick={() => { logout(); navigate('/login'); }}
            className="flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-sm text-slate-300 hover:bg-slate-800 hover:text-white"
            title="Cerrar sesión"
          >
            <LogOut className="h-5 w-5 flex-shrink-0" />
            <span className="hidden md:inline">Cerrar sesión</span>
          </button>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between gap-3 border-b border-slate-800 bg-slate-900/60 px-4 py-3 md:px-6">
          <p className="text-sm text-slate-400">
            Sesión: <span className="font-medium text-slate-200">{ROLES[user.rol]}</span>
          </p>
          {modo === 'demo' ? (
            <div className="flex items-center gap-2">
              <Badge color="#f59e0b"><FlaskConical className="h-3 w-3" /> Modo demo · datos simulados</Badge>
              <button
                className="text-xs text-slate-400 underline hover:text-white"
                onClick={() => { resetDemo(); window.location.reload(); }}
                title="Borra lo que agregaste en modo demo"
              >
                Reiniciar demo
              </button>
            </div>
          ) : (
            <Badge color="#22c55e">Conectado al backend</Badge>
          )}
        </header>
        <main className="min-h-0 flex-1 overflow-y-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
