import React, { useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import {
  AreaChart, Area, LineChart, Line, BarChart, Bar,
  XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell
} from 'recharts'
import { AlertTriangle, TrendingUp, Activity, Cpu, Layers, Zap } from 'lucide-react'
import { fetchDatasetInfo, fetchTimeline, fetchAnomalies, fetchUnits } from '../utils/api.js'
import { getSeverityColor, getSeverityBg, MODEL_COLORS, MODEL_LABELS, fmtPct } from '../utils/severity.js'

const CustomTooltip = ({ active, payload, label }) => {
  if (!active || !payload?.length) return null
  return (
    <div className="bg-bg-card border border-white/10 rounded-lg p-3 text-xs font-mono shadow-xl">
      <p className="text-white/40 mb-1">Cycle {label}</p>
      {payload.map(p => (
        <p key={p.name} style={{ color: p.color }}>
          {p.name}: {typeof p.value === 'number' ? p.value.toFixed(3) : p.value}
        </p>
      ))}
    </div>
  )
}

export default function Dashboard({ status }) {
  const [info, setInfo] = useState(null)
  const [timeline, setTimeline] = useState([])
  const [anomalies, setAnomalies] = useState([])
  const [units, setUnits] = useState([1])
  const [selectedUnit, setSelectedUnit] = useState(1)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    fetchDatasetInfo().then(setInfo).catch(() => {})
    fetchUnits().then(d => { setUnits(d.units || [1]); setSelectedUnit(d.units?.[0] || 1) }).catch(() => {})
  }, [])

  useEffect(() => {
    setLoading(true)
    Promise.all([
      fetchTimeline(selectedUnit).catch(() => ({ timeline: [] })),
      fetchAnomalies({ unit_id: selectedUnit, limit: 20 }).catch(() => ({ anomalies: [] })),
    ]).then(([tl, an]) => {
      setTimeline(tl.timeline || [])
      setAnomalies(an.anomalies || [])
    }).finally(() => setLoading(false))
  }, [selectedUnit])

  const criticalCount = anomalies.filter(a => a.severity === 'critical').length
  const warningCount = anomalies.filter(a => a.severity === 'warning').length
  const avgScore = anomalies.length
    ? (anomalies.reduce((s, a) => s + a.anomaly_score, 0) / anomalies.length).toFixed(3)
    : 0

  const severityDist = info?.severity_distribution || {}

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="font-display text-2xl font-bold text-white">System Overview</h2>
          <p className="text-white/40 text-sm mt-1 font-mono">NASA CMAPSS Turbofan Engine Monitoring</p>
        </div>
        <div className="flex items-center gap-3">
          <select
            value={selectedUnit}
            onChange={e => setSelectedUnit(Number(e.target.value))}
            className="bg-bg-elevated border border-white/10 text-white/70 text-sm rounded-lg px-3 py-2 font-mono outline-none focus:border-accent-cyan/40"
          >
            {units.slice(0, 20).map(u => (
              <option key={u} value={u}>Engine Unit {u}</option>
            ))}
          </select>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-2 xl:grid-cols-4 gap-4">
        <KPICard
          icon={<AlertTriangle size={18} />}
          label="Critical Alerts"
          value={criticalCount}
          color="#ff3b5c"
          sub="active detections"
          pulse={criticalCount > 0}
        />
        <KPICard
          icon={<Activity size={18} />}
          label="Warning Alerts"
          value={warningCount}
          color="#ffaa00"
          sub="moderate severity"
        />
        <KPICard
          icon={<TrendingUp size={18} />}
          label="Avg. Anomaly Score"
          value={avgScore}
          color="#00d4ff"
          sub="ensemble weighted"
        />
        <KPICard
          icon={<Cpu size={18} />}
          label="Dataset Size"
          value={info?.total_rows?.toLocaleString() || '—'}
          color="#a855f7"
          sub={`${info?.total_features || 0} features`}
        />
      </div>

      {/* Timeline Chart */}
      <div className="card-glass rounded-xl p-5">
        <div className="flex items-center justify-between mb-4">
          <h3 className="font-display font-semibold text-white/90">Anomaly Score Timeline</h3>
          <div className="flex items-center gap-4 text-xs font-mono text-white/30">
            <span className="flex items-center gap-1"><span className="w-3 h-0.5 bg-accent-cyan inline-block" /> Score</span>
            <span className="flex items-center gap-1"><span className="w-3 h-0.5 bg-accent-red inline-block" /> Ground Truth</span>
          </div>
        </div>
        {loading ? (
          <div className="h-52 flex items-center justify-center">
            <div className="w-6 h-6 border-2 border-accent-cyan/30 border-t-accent-cyan rounded-full animate-spin" />
          </div>
        ) : (
          <ResponsiveContainer width="100%" height={200}>
            <AreaChart data={timeline.slice(-150)}>
              <defs>
                <linearGradient id="scoreGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#00d4ff" stopOpacity={0.3} />
                  <stop offset="95%" stopColor="#00d4ff" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.04)" />
              <XAxis dataKey="time_cycle" stroke="#374151" tick={{ fontSize: 10 }} />
              <YAxis stroke="#374151" tick={{ fontSize: 10 }} domain={[0, 1]} />
              <Tooltip content={<CustomTooltip />} />
              <Area type="monotone" dataKey="anomaly_score" name="Score" stroke="#00d4ff" strokeWidth={1.5} fill="url(#scoreGrad)" dot={false} />
              <Line type="monotone" dataKey="is_anomaly" name="True Label" stroke="#ff3b5c" strokeWidth={1} dot={false} strokeDasharray="3 3" />
            </AreaChart>
          </ResponsiveContainer>
        )}
      </div>

      {/* Bottom row */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        {/* Severity Distribution */}
        <div className="card-glass rounded-xl p-5">
          <h3 className="font-display font-semibold text-white/90 mb-4">Severity Distribution</h3>
          <div className="space-y-3">
            {Object.entries(severityDist).map(([sev, count]) => {
              const total = Object.values(severityDist).reduce((a, b) => a + b, 0)
              const pct = total ? (count / total) * 100 : 0
              return (
                <div key={sev}>
                  <div className="flex justify-between text-xs font-mono mb-1">
                    <span style={{ color: getSeverityColor(sev) }} className="uppercase tracking-wider">{sev}</span>
                    <span className="text-white/40">{count.toLocaleString()} ({pct.toFixed(1)}%)</span>
                  </div>
                  <div className="h-1.5 bg-bg-primary rounded-full overflow-hidden">
                    <motion.div
                      className="h-full rounded-full"
                      style={{ background: getSeverityColor(sev) }}
                      initial={{ width: 0 }}
                      animate={{ width: `${pct}%` }}
                      transition={{ duration: 0.8, ease: 'easeOut' }}
                    />
                  </div>
                </div>
              )
            })}
          </div>
        </div>

        {/* Recent Anomalies */}
        <div className="card-glass rounded-xl p-5">
          <h3 className="font-display font-semibold text-white/90 mb-4">Recent Detections</h3>
          <div className="space-y-2 max-h-48 overflow-y-auto">
            {anomalies.length === 0 ? (
              <p className="text-white/20 text-sm font-mono text-center py-4">No anomalies detected</p>
            ) : (
              anomalies.slice(0, 8).map((a, i) => (
                <motion.div
                  key={i}
                  initial={{ opacity: 0, x: -10 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: i * 0.05 }}
                  className="flex items-center justify-between rounded-lg px-3 py-2 text-xs"
                  style={{ background: getSeverityBg(a.severity) }}
                >
                  <div className="flex items-center gap-2">
                    <div className="w-1.5 h-1.5 rounded-full" style={{ background: getSeverityColor(a.severity) }} />
                    <span className="text-white/60 font-mono">Cycle {a.time_cycle} · Unit {a.unit_id}</span>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className="text-white/30 font-mono">RUL {a.rul}</span>
                    <span className="font-mono font-semibold" style={{ color: getSeverityColor(a.severity) }}>
                      {(a.anomaly_score * 100).toFixed(1)}%
                    </span>
                    <span className="uppercase font-mono text-[10px] px-1.5 py-0.5 rounded"
                      style={{ color: getSeverityColor(a.severity), background: getSeverityBg(a.severity) }}>
                      {a.severity}
                    </span>
                  </div>
                </motion.div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  )
}

function KPICard({ icon, label, value, color, sub, pulse }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      className="card-glass rounded-xl p-4 relative overflow-hidden"
    >
      {pulse && (
        <div className="absolute top-3 right-3">
          <span className="w-2 h-2 rounded-full bg-accent-red blink block" />
        </div>
      )}
      <div className="flex items-center gap-2 mb-3">
        <div className="p-1.5 rounded-lg" style={{ background: `${color}18` }}>
          <span style={{ color }}>{icon}</span>
        </div>
        <span className="text-xs text-white/40 font-mono">{label}</span>
      </div>
      <p className="text-2xl font-display font-bold" style={{ color }}>{value}</p>
      <p className="text-xs text-white/20 font-mono mt-1">{sub}</p>
    </motion.div>
  )
}
