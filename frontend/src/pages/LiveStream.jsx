import React, { useEffect, useState, useRef, useCallback } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts'
import { Zap, Play, Square, AlertTriangle, CheckCircle, Activity } from 'lucide-react'
import { createWebSocket } from '../utils/api.js'
import { getSeverityColor, getSeverityBg, MODEL_COLORS, MODEL_LABELS } from '../utils/severity.js'

const MAX_POINTS = 80

export default function LiveStream() {
  const [running, setRunning] = useState(false)
  const [data, setData] = useState([])
  const [latest, setLatest] = useState(null)
  const [alerts, setAlerts] = useState([])
  const wsRef = useRef(null)

  const connect = useCallback(() => {
    if (wsRef.current) wsRef.current.close()
    const ws = createWebSocket()
    wsRef.current = ws

    ws.onopen = () => setRunning(true)
    ws.onclose = () => setRunning(false)
    ws.onerror = () => setRunning(false)

    ws.onmessage = (e) => {
      try {
        const msg = JSON.parse(e.data)
        if (msg.error) return

        setLatest(msg)
        setData(prev => {
          const next = [...prev, {
            t: msg.time_cycle,
            score: msg.anomaly_score,
            ...Object.fromEntries(
              Object.entries(msg.model_scores || {}).map(([k, v]) => [k, v])
            )
          }]
          return next.slice(-MAX_POINTS)
        })

        // Push alert if anomaly
        if (msg.is_anomaly) {
          setAlerts(prev => [{
            id: Date.now(),
            cycle: msg.time_cycle,
            unit: msg.unit_id,
            score: msg.anomaly_score,
            severity: msg.severity,
            rul: msg.rul,
            signals: msg.contributing_signals || [],
            ts: new Date().toLocaleTimeString(),
          }, ...prev].slice(0, 20))
        }
      } catch { }
    }
  }, [])

  const disconnect = () => {
    wsRef.current?.close()
    setRunning(false)
  }

  useEffect(() => () => wsRef.current?.close(), [])

  const severity = latest?.severity || 'normal'
  const score = latest?.anomaly_score || 0

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="font-display text-2xl font-bold text-white">Live Sensor Stream</h2>
          <p className="text-white/40 text-sm mt-1 font-mono">Real-time anomaly detection · 2 readings/sec</p>
        </div>
        <div className="flex items-center gap-3">
          {running && (
            <div className="flex items-center gap-2 text-accent-green text-xs font-mono">
              <span className="w-2 h-2 rounded-full bg-accent-green blink" />
              STREAMING
            </div>
          )}
          <button
            onClick={running ? disconnect : connect}
            className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-all ${
              running
                ? 'bg-accent-red/10 border border-accent-red/30 text-accent-red hover:bg-accent-red/20'
                : 'bg-accent-cyan/10 border border-accent-cyan/30 text-accent-cyan hover:bg-accent-cyan/20'
            }`}
          >
            {running ? <><Square size={14} /> Stop</> : <><Play size={14} /> Start Stream</>}
          </button>
        </div>
      </div>

      {/* Anomaly Score Gauge */}
      {latest && (
        <motion.div
          key={severity}
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="card-glass rounded-xl p-6 relative overflow-hidden"
          style={{ borderColor: getSeverityColor(severity) + '40' }}
        >
          <div className="flex items-center justify-between">
            <div>
              <p className="text-white/30 text-xs font-mono uppercase tracking-wider mb-1">Anomaly Score</p>
              <motion.p
                className="font-display text-5xl font-bold"
                style={{ color: getSeverityColor(severity) }}
                animate={{ scale: latest?.is_anomaly ? [1, 1.05, 1] : 1 }}
                transition={{ duration: 0.3 }}
              >
                {(score * 100).toFixed(1)}%
              </motion.p>
              <div className="flex items-center gap-2 mt-2">
                <span
                  className="text-xs font-mono px-2 py-1 rounded uppercase tracking-wider"
                  style={{ color: getSeverityColor(severity), background: getSeverityBg(severity) }}
                >
                  {severity}
                </span>
                <span className="text-white/30 text-xs font-mono">
                  Unit {latest.unit_id} · Cycle {latest.time_cycle} · RUL: {latest.rul}
                </span>
              </div>
            </div>

            {/* Score bar */}
            <div className="w-40">
              <div className="h-3 bg-bg-primary rounded-full overflow-hidden">
                <motion.div
                  className="h-full rounded-full transition-all"
                  style={{ background: getSeverityColor(severity) }}
                  animate={{ width: `${score * 100}%` }}
                  transition={{ duration: 0.4 }}
                />
              </div>
              <div className="flex justify-between text-xs text-white/20 font-mono mt-1">
                <span>0%</span><span>50%</span><span>100%</span>
              </div>

              {/* Model scores */}
              <div className="mt-3 space-y-1">
                {Object.entries(latest.model_scores || {}).slice(0, 4).map(([model, s]) => (
                  <div key={model} className="flex items-center gap-2">
                    <div className="w-1.5 h-1.5 rounded-full flex-shrink-0" style={{ background: MODEL_COLORS[model] }} />
                    <span className="text-xs text-white/20 font-mono flex-1 truncate">{MODEL_LABELS[model] || model}</span>
                    <span className="text-xs font-mono" style={{ color: MODEL_COLORS[model] }}>
                      {(s * 100).toFixed(0)}%
                    </span>
                  </div>
                ))}
              </div>
            </div>

            {/* Status icon */}
            <div>
              {latest.is_anomaly ? (
                <AlertTriangle size={48} className="text-accent-red" style={{ filter: 'drop-shadow(0 0 15px #ff3b5c)' }} />
              ) : (
                <CheckCircle size={48} className="text-accent-green" style={{ filter: 'drop-shadow(0 0 15px #00ff88)' }} />
              )}
            </div>
          </div>
        </motion.div>
      )}

      {/* Live Chart */}
      <div className="card-glass rounded-xl p-5">
        <h3 className="font-display font-semibold text-white/90 mb-4 flex items-center gap-2">
          <Activity size={16} className="text-accent-cyan" />
          Live Score History
        </h3>
        <ResponsiveContainer width="100%" height={200}>
          <LineChart data={data}>
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.04)" />
            <XAxis dataKey="t" stroke="#374151" tick={{ fontSize: 10 }} />
            <YAxis stroke="#374151" tick={{ fontSize: 10 }} domain={[0, 1]} />
            <Tooltip
              contentStyle={{ background: '#111827', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 8, fontSize: 11, fontFamily: 'monospace' }}
              labelStyle={{ color: '#6b7280' }}
            />
            <Line type="monotone" dataKey="score" name="Ensemble Score" stroke="#00d4ff" strokeWidth={2} dot={false} isAnimationActive={false} />
            <Line type="monotone" dataKey="isolation_forest" name="Isolation Forest" stroke="#00ff88" strokeWidth={1} dot={false} isAnimationActive={false} strokeDasharray="4 2" />
            <Line type="monotone" dataKey="lstm_autoencoder" name="LSTM" stroke="#ff6b6b" strokeWidth={1} dot={false} isAnimationActive={false} strokeDasharray="4 2" />
          </LineChart>
        </ResponsiveContainer>
      </div>

      {/* Alert Feed */}
      <div className="card-glass rounded-xl p-5">
        <h3 className="font-display font-semibold text-white/90 mb-4 flex items-center gap-2">
          <AlertTriangle size={16} className="text-accent-amber" />
          Alert Feed
          <span className="ml-auto text-xs text-white/30 font-mono">{alerts.length} alerts</span>
        </h3>
        <div className="space-y-2 max-h-64 overflow-y-auto">
          <AnimatePresence>
            {alerts.length === 0 ? (
              <p className="text-white/20 text-sm font-mono text-center py-6">No alerts — system nominal</p>
            ) : (
              alerts.map(a => (
                <motion.div
                  key={a.id}
                  initial={{ opacity: 0, height: 0 }}
                  animate={{ opacity: 1, height: 'auto' }}
                  exit={{ opacity: 0, height: 0 }}
                  className="rounded-lg px-3 py-2.5 flex items-center justify-between text-xs"
                  style={{ background: getSeverityBg(a.severity), borderLeft: `2px solid ${getSeverityColor(a.severity)}` }}
                >
                  <div className="flex items-center gap-3">
                    <span className="font-mono uppercase text-[10px]" style={{ color: getSeverityColor(a.severity) }}>{a.severity}</span>
                    <span className="text-white/50 font-mono">Cycle {a.cycle} · Unit {a.unit} · RUL {a.rul}</span>
                    {a.signals?.[0] && (
                      <span className="text-white/30 font-mono">↑ {a.signals[0].signal?.split('_').slice(0, 3).join('_')}</span>
                    )}
                  </div>
                  <div className="flex items-center gap-3 flex-shrink-0">
                    <span className="font-mono font-bold" style={{ color: getSeverityColor(a.severity) }}>
                      {(a.score * 100).toFixed(1)}%
                    </span>
                    <span className="text-white/20 font-mono">{a.ts}</span>
                  </div>
                </motion.div>
              ))
            )}
          </AnimatePresence>
        </div>
      </div>
    </div>
  )
}
