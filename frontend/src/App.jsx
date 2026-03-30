import React, { useState, useEffect } from 'react'
import { Routes, Route, NavLink, useLocation } from 'react-router-dom'
import { motion, AnimatePresence } from 'framer-motion'
import {
  Activity, Zap, AlertTriangle, BarChart3, Brain,
  Settings, ChevronRight, Wifi, WifiOff, RefreshCw
} from 'lucide-react'
import Dashboard from './pages/Dashboard.jsx'
import LiveStream from './pages/LiveStream.jsx'
import AnomaliesPage from './pages/AnomaliesPage.jsx'
import ExplainPage from './pages/ExplainPage.jsx'
import MetricsPage from './pages/MetricsPage.jsx'
import { fetchStatus } from './utils/api.js'

const NAV = [
  { to: '/', icon: Activity, label: 'Dashboard', exact: true },
  { to: '/live', icon: Zap, label: 'Live Stream' },
  { to: '/anomalies', icon: AlertTriangle, label: 'Anomalies' },
  { to: '/explain', icon: Brain, label: 'AI Explain' },
  { to: '/metrics', icon: BarChart3, label: 'Metrics' },
]

export default function App() {
  const location = useLocation()
  const [status, setStatus] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const poll = async () => {
      try {
        const s = await fetchStatus()
        setStatus(s)
      } catch {
        setStatus(null)
      } finally {
        setLoading(false)
      }
    }
    poll()
    const id = setInterval(poll, 5000)
    return () => clearInterval(id)
  }, [])

  const ready = status?.detector_ready
  const training = status?.is_training
  const progress = status?.training_progress?.progress || 0

  return (
    <div className="flex h-screen overflow-hidden bg-bg-primary bg-grid-pattern bg-grid">
      {/* Sidebar */}
      <aside className="w-64 flex-shrink-0 flex flex-col border-r border-white/5 bg-bg-secondary relative overflow-hidden">
        {/* Scanline effect */}
        <div className="absolute inset-0 pointer-events-none scanline" />

        {/* Logo */}
        <div className="p-6 border-b border-white/5">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-gradient-to-br from-accent-cyan/20 to-accent-purple/20 border border-accent-cyan/30 flex items-center justify-center">
              <Activity size={18} className="text-accent-cyan" />
            </div>
            <div>
              <h1 className="font-display font-bold text-white text-sm tracking-wide">SentinelAI</h1>
              <p className="text-xs text-white/30 font-mono">anomaly detection</p>
            </div>
          </div>
        </div>

        {/* System status */}
        <div className="px-4 py-3 border-b border-white/5">
          <div className="rounded-lg p-3 bg-bg-elevated border border-white/5">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs text-white/40 font-mono uppercase tracking-wider">System</span>
              {loading ? (
                <RefreshCw size={12} className="text-white/30 animate-spin" />
              ) : ready ? (
                <Wifi size={12} className="text-accent-green" />
              ) : (
                <WifiOff size={12} className="text-accent-red" />
              )}
            </div>
            {training ? (
              <div>
                <div className="flex justify-between mb-1">
                  <span className="text-xs text-accent-cyan font-mono">Training...</span>
                  <span className="text-xs text-white/40 font-mono">{progress}%</span>
                </div>
                <div className="h-1 bg-bg-primary rounded-full overflow-hidden">
                  <motion.div
                    className="h-full bg-gradient-to-r from-accent-cyan to-accent-purple rounded-full"
                    animate={{ width: `${progress}%` }}
                    transition={{ duration: 0.5 }}
                  />
                </div>
                <p className="text-xs text-white/30 mt-1 font-mono truncate">
                  {status?.training_progress?.message || ''}
                </p>
              </div>
            ) : (
              <div className="space-y-1">
                <StatusRow label="Engine" value={ready ? 'Online' : 'Offline'} ok={ready} />
                <StatusRow label="Gemini" value={status?.llm_gemini ? 'Connected' : 'No key'} ok={status?.llm_gemini} />
                <StatusRow label="Groq" value={status?.llm_groq ? 'Connected' : 'No key'} ok={status?.llm_groq} />
                <StatusRow label="Dataset" value={status?.dataset_rows ? `${status.dataset_rows.toLocaleString()} rows` : '—'} ok={!!status?.dataset_rows} />
              </div>
            )}
          </div>
        </div>

        {/* Nav */}
        <nav className="flex-1 p-3 space-y-1 overflow-y-auto">
          {NAV.map(({ to, icon: Icon, label, exact }) => (
            <NavLink
              key={to}
              to={to}
              end={exact}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition-all duration-200 group
                ${isActive
                  ? 'bg-accent-cyan/10 text-accent-cyan border border-accent-cyan/20'
                  : 'text-white/40 hover:text-white/70 hover:bg-white/5'
                }`
              }
            >
              {({ isActive }) => (
                <>
                  <Icon size={16} className={isActive ? 'text-accent-cyan' : ''} />
                  <span className="font-sans font-medium">{label}</span>
                  {isActive && <ChevronRight size={12} className="ml-auto text-accent-cyan/50" />}
                </>
              )}
            </NavLink>
          ))}
        </nav>

        {/* Model list */}
        <div className="p-4 border-t border-white/5">
          <p className="text-xs text-white/20 font-mono uppercase tracking-wider mb-2">Active Models</p>
          <div className="space-y-1">
            {(status?.models || ['isolation_forest', 'lstm_autoencoder', 'tranad', 'statistical']).slice(0, 4).map(m => (
              <div key={m} className="flex items-center gap-2">
                <div className="w-1.5 h-1.5 rounded-full bg-accent-green blink" />
                <span className="text-xs text-white/30 font-mono truncate">{m.replace(/_/g, ' ')}</span>
              </div>
            ))}
          </div>
        </div>
      </aside>

      {/* Main content */}
      <main className="flex-1 overflow-y-auto">
        <AnimatePresence mode="wait">
          <motion.div
            key={location.pathname}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            transition={{ duration: 0.2 }}
            className="min-h-full"
          >
            <Routes>
              <Route path="/" element={<Dashboard status={status} />} />
              <Route path="/live" element={<LiveStream />} />
              <Route path="/anomalies" element={<AnomaliesPage />} />
              <Route path="/explain" element={<ExplainPage />} />
              <Route path="/metrics" element={<MetricsPage />} />
            </Routes>
          </motion.div>
        </AnimatePresence>
      </main>
    </div>
  )
}

function StatusRow({ label, value, ok }) {
  return (
    <div className="flex items-center justify-between">
      <span className="text-xs text-white/30 font-mono">{label}</span>
      <span className={`text-xs font-mono ${ok ? 'text-accent-green' : 'text-white/20'}`}>{value}</span>
    </div>
  )
}
