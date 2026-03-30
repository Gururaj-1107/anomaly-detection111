import React, { useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell } from 'recharts'
import { AlertTriangle, Filter, ChevronDown, ChevronUp } from 'lucide-react'
import { fetchAnomalies, fetchUnits, submitFeedback } from '../utils/api.js'
import { getSeverityColor, getSeverityBg, getSeverityBorder, MODEL_COLORS, MODEL_LABELS } from '../utils/severity.js'
import toast from 'react-hot-toast'

const SEVERITY_OPTIONS = ['all', 'critical', 'warning', 'info']

export default function AnomaliesPage() {
  const [anomalies, setAnomalies] = useState([])
  const [units, setUnits] = useState([])
  const [filterSeverity, setFilterSeverity] = useState('all')
  const [filterUnit, setFilterUnit] = useState('all')
  const [expanded, setExpanded] = useState(null)
  const [loading, setLoading] = useState(true)

  const load = () => {
    setLoading(true)
    fetchAnomalies({
      severity: filterSeverity === 'all' ? undefined : filterSeverity,
      unit_id: filterUnit === 'all' ? undefined : Number(filterUnit),
      limit: 100,
    }).then(d => setAnomalies(d.anomalies || [])).finally(() => setLoading(false))
  }

  useEffect(() => {
    fetchUnits().then(d => setUnits(d.units || []))
    load()
  }, [])

  useEffect(() => { load() }, [filterSeverity, filterUnit])

  const handleFeedback = async (anomaly, confirmed) => {
    try {
      await submitFeedback({
        timestamp: new Date().toISOString(),
        predicted_anomaly: true,
        confirmed_anomaly: confirmed,
        score: anomaly.anomaly_score,
      })
      toast.success(confirmed ? '✅ Confirmed as anomaly' : '❌ Marked as false positive')
    } catch {
      toast.error('Failed to submit feedback')
    }
  }

  // Model score distribution for chart
  const modelChartData = anomalies.length > 0
    ? Object.keys(anomalies[0].model_scores || {}).map(model => ({
        name: MODEL_LABELS[model] || model,
        avg: parseFloat(
          (anomalies.reduce((s, a) => s + (a.model_scores?.[model] || 0), 0) / anomalies.length * 100).toFixed(1)
        ),
        model,
      }))
    : []

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="font-display text-2xl font-bold text-white">Anomaly Browser</h2>
          <p className="text-white/40 text-sm mt-1 font-mono">{anomalies.length} detections · Click row to expand</p>
        </div>
        <div className="flex items-center gap-3">
          <Filter size={14} className="text-white/30" />
          <select
            value={filterSeverity}
            onChange={e => setFilterSeverity(e.target.value)}
            className="bg-bg-elevated border border-white/10 text-white/70 text-sm rounded-lg px-3 py-2 font-mono outline-none"
          >
            {SEVERITY_OPTIONS.map(s => <option key={s} value={s}>{s === 'all' ? 'All Severities' : s.charAt(0).toUpperCase() + s.slice(1)}</option>)}
          </select>
          <select
            value={filterUnit}
            onChange={e => setFilterUnit(e.target.value)}
            className="bg-bg-elevated border border-white/10 text-white/70 text-sm rounded-lg px-3 py-2 font-mono outline-none"
          >
            <option value="all">All Units</option>
            {units.slice(0, 20).map(u => <option key={u} value={u}>Unit {u}</option>)}
          </select>
        </div>
      </div>

      {/* Model Score Chart */}
      {modelChartData.length > 0 && (
        <div className="card-glass rounded-xl p-5">
          <h3 className="font-display font-semibold text-white/90 mb-4">Average Score by Model</h3>
          <ResponsiveContainer width="100%" height={140}>
            <BarChart data={modelChartData} layout="vertical">
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.04)" horizontal={false} />
              <XAxis type="number" domain={[0, 100]} stroke="#374151" tick={{ fontSize: 10 }} unit="%" />
              <YAxis type="category" dataKey="name" stroke="#374151" tick={{ fontSize: 10 }} width={120} />
              <Tooltip
                contentStyle={{ background: '#111827', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 8, fontSize: 11, fontFamily: 'monospace' }}
                formatter={v => [`${v}%`, 'Avg Score']}
              />
              <Bar dataKey="avg" radius={[0, 4, 4, 0]}>
                {modelChartData.map((entry) => (
                  <Cell key={entry.model} fill={MODEL_COLORS[entry.model] || '#00d4ff'} fillOpacity={0.8} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Anomaly List */}
      <div className="card-glass rounded-xl overflow-hidden">
        {/* Table header */}
        <div className="grid grid-cols-6 gap-4 px-4 py-3 border-b border-white/5 text-xs font-mono text-white/30 uppercase tracking-wider">
          <span>Severity</span>
          <span>Unit / Cycle</span>
          <span>RUL</span>
          <span>Score</span>
          <span className="col-span-2">Model Breakdown</span>
        </div>

        {loading ? (
          <div className="flex items-center justify-center py-16">
            <div className="w-6 h-6 border-2 border-accent-cyan/30 border-t-accent-cyan rounded-full animate-spin" />
          </div>
        ) : anomalies.length === 0 ? (
          <div className="text-center py-12 text-white/20 font-mono">No anomalies found for current filters</div>
        ) : (
          <div className="divide-y divide-white/5">
            {anomalies.map((a, i) => (
              <div key={i}>
                <motion.div
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  transition={{ delay: i * 0.02 }}
                  className="grid grid-cols-6 gap-4 px-4 py-3 hover:bg-white/[0.02] cursor-pointer transition-colors"
                  onClick={() => setExpanded(expanded === i ? null : i)}
                >
                  {/* Severity */}
                  <div className="flex items-center gap-2">
                    <div className="w-2 h-2 rounded-full flex-shrink-0" style={{ background: getSeverityColor(a.severity) }} />
                    <span className="text-xs font-mono uppercase" style={{ color: getSeverityColor(a.severity) }}>
                      {a.severity}
                    </span>
                  </div>

                  {/* Unit/Cycle */}
                  <span className="text-xs font-mono text-white/60">
                    Unit {a.unit_id} · C{a.time_cycle}
                  </span>

                  {/* RUL */}
                  <span className={`text-xs font-mono ${a.rul < 20 ? 'text-accent-red' : a.rul < 50 ? 'text-accent-amber' : 'text-white/40'}`}>
                    {a.rul >= 0 ? `${a.rul} cycles` : '—'}
                  </span>

                  {/* Score */}
                  <span className="text-xs font-mono font-bold" style={{ color: getSeverityColor(a.severity) }}>
                    {(a.anomaly_score * 100).toFixed(1)}%
                  </span>

                  {/* Mini model bars */}
                  <div className="col-span-2 flex items-center gap-1">
                    {Object.entries(a.model_scores || {}).map(([model, score]) => (
                      <div key={model} className="flex-1 h-1.5 rounded-full bg-bg-primary overflow-hidden">
                        <div
                          className="h-full rounded-full"
                          style={{ width: `${score * 100}%`, background: MODEL_COLORS[model] }}
                        />
                      </div>
                    ))}
                    {expanded === i ? (
                      <ChevronUp size={12} className="text-white/30 flex-shrink-0 ml-1" />
                    ) : (
                      <ChevronDown size={12} className="text-white/30 flex-shrink-0 ml-1" />
                    )}
                  </div>
                </motion.div>

                {/* Expanded details */}
                {expanded === i && (
                  <motion.div
                    initial={{ opacity: 0, height: 0 }}
                    animate={{ opacity: 1, height: 'auto' }}
                    exit={{ opacity: 0, height: 0 }}
                    className="px-4 py-4 bg-bg-elevated border-t border-white/5"
                  >
                    <div className="grid grid-cols-2 gap-6">
                      {/* Model scores detail */}
                      <div>
                        <p className="text-xs text-white/30 font-mono uppercase mb-3">Model Scores</p>
                        <div className="space-y-2">
                          {Object.entries(a.model_scores || {}).map(([model, score]) => (
                            <div key={model} className="flex items-center gap-3">
                              <div className="w-2 h-2 rounded-full flex-shrink-0" style={{ background: MODEL_COLORS[model] }} />
                              <span className="text-xs font-mono text-white/40 w-36 truncate">{MODEL_LABELS[model]}</span>
                              <div className="flex-1 h-1 bg-bg-primary rounded-full overflow-hidden">
                                <div className="h-full rounded-full" style={{ width: `${score * 100}%`, background: MODEL_COLORS[model] }} />
                              </div>
                              <span className="text-xs font-mono w-10 text-right" style={{ color: MODEL_COLORS[model] }}>
                                {(score * 100).toFixed(1)}%
                              </span>
                            </div>
                          ))}
                        </div>
                      </div>

                      {/* Feedback */}
                      <div>
                        <p className="text-xs text-white/30 font-mono uppercase mb-3">Operator Feedback</p>
                        <p className="text-xs text-white/40 font-mono mb-3">Is this a real anomaly?</p>
                        <div className="flex gap-3">
                          <button
                            onClick={() => handleFeedback(a, true)}
                            className="flex-1 py-2 rounded-lg text-xs font-mono font-medium bg-accent-green/10 border border-accent-green/30 text-accent-green hover:bg-accent-green/20 transition-all"
                          >
                            ✅ Confirmed
                          </button>
                          <button
                            onClick={() => handleFeedback(a, false)}
                            className="flex-1 py-2 rounded-lg text-xs font-mono font-medium bg-accent-red/10 border border-accent-red/30 text-accent-red hover:bg-accent-red/20 transition-all"
                          >
                            ❌ False Positive
                          </button>
                        </div>
                        <p className="text-xs text-white/20 font-mono mt-2">
                          Feedback improves model accuracy over time.
                        </p>
                      </div>
                    </div>
                  </motion.div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
