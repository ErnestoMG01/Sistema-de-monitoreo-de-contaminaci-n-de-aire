import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Wind, ShieldCheck, Wrench, LineChart, Eye, Loader2 } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

const ACCESOS = [
  { rol: 'ADMIN', label: 'Administrador', desc: 'Todo el sistema', icon: ShieldCheck, color: 'text-sky-400' },
  { rol: 'TECNICO', label: 'Técnico', desc: 'Estaciones y datos', icon: Wrench, color: 'text-amber-400' },
  { rol: 'ANALISTA', label: 'Analista', desc: 'Mapas y análisis', icon: LineChart, color: 'text-emerald-400' },
  { rol: 'CONSULTA', label: 'Consulta', desc: 'Solo lectura', icon: Eye, color: 'text-violet-400' }
];

export default function Login() {
  const { login, loginRapido } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [cargando, setCargando] = useState(false);

  async function acceso(rol) {
    setError('');
    setCargando(true);
    try {
      await loginRapido(rol);
      navigate('/');
    } catch (err) {
      setError(err.message || 'No se pudo iniciar sesión');
    } finally {
      setCargando(false);
    }
  }

  async function enviar(e) {
    e.preventDefault();
    setError('');
    if (!email || !password) return setError('Escribe tu correo y contraseña.');
    setCargando(true);
    try {
      await login(email, password);
      navigate('/');
    } catch (err) {
      setError(err.message || 'No se pudo iniciar sesión');
    } finally {
      setCargando(false);
    }
  }

  return (
    <div className="grid min-h-full place-items-center bg-gradient-to-br from-slate-950 via-slate-900 to-slate-950 p-4">
      <div className="w-full max-w-md">
        <div className="mb-6 text-center">
          <div className="mx-auto mb-3 grid h-14 w-14 place-items-center rounded-2xl bg-sky-500/15 text-sky-400">
            <Wind className="h-7 w-7" />
          </div>
          <h1 className="text-2xl font-semibold text-white">Monitoreo de Contaminación del Aire</h1>
          <p className="mt-1 text-sm text-slate-400">Plataforma de análisis geoespacial 2D / 3D</p>
        </div>

        <form onSubmit={enviar} className="card space-y-4" noValidate>
          <div>
            <label className="label" htmlFor="email">Correo</label>
            <input id="email" type="email" className="input" placeholder="analista@aire.mx" value={email} onChange={e => setEmail(e.target.value)} autoComplete="username" />
          </div>
          <div>
            <label className="label" htmlFor="password">Contraseña</label>
            <input id="password" type="password" className="input" placeholder="••••••••" value={password} onChange={e => setPassword(e.target.value)} autoComplete="current-password" />
          </div>
          {error && <p className="err" role="alert">{error}</p>}
          <button className="btn-primary w-full" disabled={cargando}>
            {cargando && <Loader2 className="h-4 w-4 animate-spin" />} Iniciar sesión
          </button>
        </form>

        <div className="mt-5">
          <p className="mb-2 text-center text-xs uppercase tracking-wide text-slate-500">Acceso rápido de demostración</p>
          <div className="grid grid-cols-2 gap-3">
            {ACCESOS.map(({ rol, label, desc, icon: Icon, color }) => (
              <button
                key={rol}
                onClick={() => acceso(rol)}
                disabled={cargando}
                className="group rounded-xl border disabled:opacity-60 border-slate-800 bg-slate-900 p-3 text-left transition hover:border-sky-500/60 hover:bg-slate-800"
              >
                <Icon className={`mb-2 h-5 w-5 ${color}`} />
                <p className="text-sm font-medium text-white">{label}</p>
                <p className="text-xs text-slate-400">{desc}</p>
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
