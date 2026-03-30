import React, { useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import {
  RadarChart, Radar, PolarGrid, PolarAngleAxis, ResponsiveContainer,
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Cell, Legend
} from 'recharts'
import { BarChart3, RefreshCw, CheckCircle, XCircle } from 'lucide-react'
import { fetchMetrics, triggerRetrain } from '../utils/api.js'
import { MODEL_COLORS, MODEL_LABELS } from '../utils/severity.js'
import toast from 'react-hot-toast'

export default function MetricsPage() {
  const [metrics, setMetrics] = useState(null)
  const [loading, setLoading] = useState(true)
  const [retraining, setRetraining] = useState(false)

  const load = () => {
    setLoading(true)
    fetchMetrics().then(setMetrics).catch(() => setMetrics(null)).finally(() => setLoading(false))
  }

  useEffect(() => { load() }, [])

  const handleRetrain = async () => {
    setRetraining(true)
    try {
      await triggerRetrain()
      toast.success('Retraining triggered! This may take a few minutes.')
    } catch (e) {
      toast.error(e.response?.data?.detail || 'Retrain failed')
    } finally {
      setRetraining(false)
    }
  }

  const ensemble = metrics?.ensemble || {}
  const perModel = metrics?.per_model || {}

  // Radar data for model comparison
  const radarData = ['precision', 'recall', 'f1'].map(metric => ({
    metric: metric.toUpperCase(),
    ...Object.fromEntries(
      Object.entries(perModel).map(([model, scores]) => [MODEL_LABELS[model] || model, (scores[metric] || 0) * 100])
    )
  }))

  // Bar chart data
  const barData = Object.entries(perModel).map(([model, scores]) => ({
    name: MODEL_LABELS[model] || model,
    model,
    precision: parseFloat(((scores.precision || 0) * 100).toFixed(1)),
    recall: parseFloat(((scores.recall || 0) * 100).toFixed(1)),
    f1: parseFloat(((scores.f1 || 0) * 100).toFixed(1)),
  }))

  const modelColors = Object.keys(perModel).map(m => MODEL_COLORS[m] || '#00d4ff')

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="font-display text-2xl font-bold text-white">Model Performance</h2>
          <p className="text-white/40 text-sm mt-1 font-mono">F1, Precision, Recall · Evaluated on labeled dataset</p>
        </div>
        <div className="flex items-center gap-3">
          <button onClick={load} className="p-2 rounded-lg bg-white/5 border border-white/10 text-white/40 hover:text-white/60 transition-all">
            <RefreshCw size={14} />
          </button>
          <button
            onClick={handleRetrain}
            disabled={retraining}
            className="flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium bg-accent-purple/10 border border-accent-purple/30 text-accent-purple hover:bg-accent-purple/20 transition-all disabled:opacity-40"
          >
            {retraining ? <RefreshCw size={14} className="animate-spin" /> : <RefreshCw size={14} />}
            Retrain Models
          </button>
        </div>
      </div>

      {loading ? (
        <div className="flex items-center justify-center py-24">
          <div className="w-8 h-8 border-2 border-accent-cyan/30 border-t-accent-cyan rounded-full animate-spin" />
        </div>
      ) : !metrics ? (
        <div className="card-glass rounded-xl p-12 text-center">
          <p className="text-white/30 font-mono text-sm">Metrics not available. Model may still be training.</p>
        </div>
      ) : (
        <>
          {/* Ensemble KPIs */}
          <div className="grid grid-cols-2 xl:grid-cols-4 gap-4">
            {[
              { label: 'Ensemble F1', value: ensemble.f1, color: '#00d4ff', fmt: v => (v * 100).toFixed(1) + '%' },
              { label: 'Precision', value: ensemble.precision, color: '#00ff88', fmt: v => (v * 100).toFixed(1) + '%' },
              { label: 'Recall', value: ensemble.recall, color: '#a855f7', fmt: v => (v * 100).toFixed(1) + '%' },
              { label: 'False Positive Rate', value: ensemble.fpr, color: '#ff3b5c', fmt: v => (v * 100).toFixed(1) + '%' },
            ].map(({ label, value, color, fmt }) => (
              <motion.div
                key={label}
                initial={{ opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                className="card-glass rounded-xl p-4"
              >
                <p className="text-xs text-white/30 font-mono mb-2">{label}</p>
                <p className="font-display text-3xl font-bold" style={{ color }}>
                  {value != null ? fmt(value) : '—'}
                </p>
              </motion.div>
            ))}
          </div>

          {/* Confusion Matrix */}
          <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
            <div className="card-glass rounded-xl p-5">
              <h3 className="font-display font-semibold text-white/90 mb-4">Confusion Matrix (Ensemble)</h3>
              <div className="grid grid-cols-2 gap-3">
                {[
                  { label: 'True Positives', value: ensemble.tp, icon: <CheckCircle size={16} />, color: '#00ff88' },
                  { label: 'False Positives', value: ensemble.fp, icon: <XCircle size={16} />, color: '#ffaa00' },
                  { label: 'False Negatives', value: ensemble.fn, icon: <XCircle size={16} />, color: '#ff3b5c' },
                  { label: 'True Negatives', value: ensemble.tn, icon: <CheckCircle size={16} />, color: '#00d4ff' },
                ].map(({ label, value, icon, color }) => (
                  <div key={label} className="rounded-lg p-4 bg-bg-elevated border border-white/5 text-center">
                    <div className="flex items-center justify-center gap-1 mb-2" style={{ color }}>
                      {icon}
                    </div>
                    <p className="font-display text-2xl font-bold" style={{ color }}>{value?.toLocaleString() || 0}</p>
                    <p className="text-xs text-white/30 font-mono mt-1">{label}</p>
                  </div>
                ))}
              </div>
            </div>

            {/* Per-model F1 */}
            <div className="card-glass rounded-xl p-5">
              <h3 className="font-display font-semibold text-white/90 mb-4">F1 Score by Model</h3>
              <ResponsiveContainer width="100%" height={200}>
                <BarChart data={barData} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.04)" horizontal={false} />
                  <XAxis type="number" domain={[0, 100]} stroke="#374151" tick={{ fontSize: 10 }} unit="%" />
                  <YAxis type="category" dataKey="name" stroke="#374151" tick={{ fontSize: 10 }} width={130} />
                  <Tooltip
                    contentStyle={{ background: '#111827', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 8, fontSize: 11, fontFamily: 'monospace' }}
                    formatter={v => [`${v}%`]}
                  />
                  <Bar dataKey="f1" name="F1" radius={[0, 4, 4, 0]}>
                    {barData.map((entry) => (
                      <Cell key={entry.model} fill={MODEL_COLORS[entry.model] || '#00d4ff'} fillOpacity={0.85} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Per-model metrics table */}
          <div className="card-glass rounded-xl overflow-hidden">
            <div className="px-5 py-4 border-b border-white/5">
              <h3 className="font-display font-semibold text-white/90">Detailed Model Comparison</h3>
            </div>
            <div className="divide-y divide-white/5">
              <div className="grid grid-cols-5 gap-4 px-5 py-3 text-xs font-mono text-white/30 uppercase tracking-wider">
                <span className="col-span-2">Model</span>
                <span>Precision</span>
                <span>Recall</span>
                <span>F1 Score</span>
              </div>
              {barData.map((row, i) => (
                <motion.div
                  key={row.model}
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  transition={{ delay: i * 0.05 }}
                  className="grid grid-cols-5 gap-4 px-5 py-3 hover:bg-white/[0.02] transition-colors"
                >
                  <div className="col-span-2 flex items-center gap-2">
                    <div className="w-2 h-2 rounded-full" style={{ background: MODEL_COLORS[row.model] }} />
                    <span className="text-sm text-white/70 font-sans">{row.name}</span>
                  </div>
                  {['precision', 'recall', 'f1'].map(metric => (
                    <div key={metric}>
                      <span className="text-sm font-mono" style={{ color: MODEL_COLORS[row.model] }}>
                        {row[metric]}%
                      </span>
                      <div className="h-1 bg-bg-primary rounded-full mt-1 overflow-hidden">
                        <div className="h-full rounded-full" style={{ width: `${row[metric]}%`, background: MODEL_COLORS[row.model] + '88' }} />
                      </div>
                    </div>
                  ))}
                </motion.div>
              ))}

              {/* Ensemble row */}
              <div className="grid grid-cols-5 gap-4 px-5 py-3 bg-accent-cyan/5 border-t border-accent-cyan/10">
                <div className="col-span-2 flex items-center gap-2">
                  <div className="w-2 h-2 rounded-full bg-accent-cyan" />
                  <span className="text-sm text-accent-cyan font-sans font-semibold">Ensemble (Weighted)</span>
                </div>
                {['precision', 'recall', 'f1'].map(metric => (
                  <span key={metric} className="text-sm font-mono font-bold text-accent-cyan">
                    {ensemble[metric] != null ? (ensemble[metric] * 100).toFixed(1) + '%' : '—'}
                  </span>
                ))}
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  )
}
