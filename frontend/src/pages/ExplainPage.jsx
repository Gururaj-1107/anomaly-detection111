import React, { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Brain, Zap, Search, AlertTriangle, ChevronRight, Loader } from 'lucide-react'
import { fetchExplanation } from '../utils/api.js'
import { getSeverityColor, getSeverityBg, MODEL_COLORS, MODEL_LABELS } from '../utils/severity.js'
import ReactMarkdown from 'react-markdown'

// Simple markdown renderer fallback
function MarkdownText({ text }) {
  if (!text) return null
  // Convert **bold** and basic formatting
  const lines = text.split('\n')
  return (
    <div className="space-y-2">
      {lines.map((line, i) => {
        if (!line.trim()) return <div key={i} className="h-2" />
        if (line.startsWith('**') && line.endsWith('**')) {
          return <p key={i} className="text-white/80 font-semibold text-sm">{line.slice(2, -2)}</p>
        }
        if (line.match(/^\*\*.*\*\*/)) {
          const parts = line.split(/\*\*(.*?)\*\*/)
          return (
            <p key={i} className="text-white/60 text-sm leading-relaxed">
              {parts.map((p, j) => j % 2 === 1 ? <strong key={j} className="text-white/90">{p}</strong> : p)}
            </p>
          )
        }
        if (line.startsWith('- ') || line.match(/^\d+\./)) {
          return <p key={i} className="text-white/60 text-sm pl-3 border-l border-accent-cyan/20 leading-relaxed">{line}</p>
        }
        return <p key={i} className="text-white/60 text-sm leading-relaxed">{line}</p>
      })}
    </div>
  )
}

export default function ExplainPage() {
  const [sampleIdx, setSampleIdx] = useState(0)
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const analyze = async (includeLlm = true) => {
    setLoading(true)
    setError(null)
    setResult(null)
    try {
      const data = await fetchExplanation(sampleIdx, includeLlm)
      setResult(data)
    } catch (e) {
      setError(e.response?.data?.detail || 'Analysis failed. Ensure backend is running and trained.')
    } finally {
      setLoading(false)
    }
  }

  const severity = result?.anomaly?.severity || 'warning'
  const llm = result?.llm_explanation

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="font-display text-2xl font-bold text-white">AI Explainability</h2>
          <p className="text-white/40 text-sm mt-1 font-mono">Gemini + Groq powered root cause analysis</p>
        </div>
        <div className="flex items-center gap-3">
          <div className="flex items-center gap-2">
            <label className="text-xs text-white/30 font-mono">Sample #</label>
            <input
              type="number"
              min={0}
              value={sampleIdx}
              onChange={e => setSampleIdx(Number(e.target.value))}
              className="w-16 bg-bg-elevated border border-white/10 text-white/70 text-sm rounded-lg px-2 py-1.5 font-mono outline-none text-center"
            />
          </div>
          <button
            onClick={() => analyze(false)}
            disabled={loading}
            className="px-4 py-2 rounded-lg text-sm font-medium bg-white/5 border border-white/10 text-white/60 hover:bg-white/10 transition-all disabled:opacity-40"
          >
            ML Only
          </button>
          <button
            onClick={() => analyze(true)}
            disabled={loading}
            className="flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium bg-accent-cyan/10 border border-accent-cyan/30 text-accent-cyan hover:bg-accent-cyan/20 transition-all disabled:opacity-40"
          >
            {loading ? <Loader size={14} className="animate-spin" /> : <Brain size={14} />}
            Analyze with AI
          </button>
        </div>
      </div>

      {/* Error */}
      {error && (
        <div className="card-glass rounded-xl p-4 border border-accent-red/30 bg-accent-red/5">
          <p className="text-accent-red text-sm font-mono">{error}</p>
        </div>
      )}

      {/* Loading state */}
      {loading && (
        <div className="card-glass rounded-xl p-12 flex flex-col items-center gap-4">
          <div className="relative">
            <div className="w-16 h-16 rounded-full border-2 border-accent-cyan/20 border-t-accent-cyan animate-spin" />
            <Brain size={24} className="absolute inset-0 m-auto text-accent-cyan/60" />
          </div>
          <div className="text-center">
            <p className="text-white/60 font-mono text-sm">Running AI analysis...</p>
            <p className="text-white/30 font-mono text-xs mt-1">Gemini deep analysis · Groq quick alert · SHAP values</p>
          </div>
        </div>
      )}

      {result && (
        <div className="space-y-4">
          {/* Anomaly Summary */}
          <div className="card-glass rounded-xl p-5" style={{ borderColor: getSeverityColor(severity) + '30' }}>
            <div className="flex items-center justify-between mb-4">
              <h3 className="font-display font-semibold text-white/90 flex items-center gap-2">
                <AlertTriangle size={16} style={{ color: getSeverityColor(severity) }} />
                Anomaly Summary
              </h3>
              <span className="text-xs font-mono px-2 py-1 rounded uppercase"
                style={{ color: getSeverityColor(severity), background: getSeverityBg(severity) }}>
                {severity}
              </span>
            </div>
            <div className="grid grid-cols-3 gap-4">
              <div>
                <p className="text-xs text-white/30 font-mono mb-1">Ensemble Score</p>
                <p className="font-display text-2xl font-bold" style={{ color: getSeverityColor(severity) }}>
                  {((result.anomaly?.anomaly_score || 0) * 100).toFixed(1)}%
                </p>
              </div>
              <div>
                <p className="text-xs text-white/30 font-mono mb-2">Model Scores</p>
                <div className="space-y-1">
                  {Object.entries(result.anomaly?.model_scores || {}).map(([m, s]) => (
                    <div key={m} className="flex items-center gap-2">
                      <div className="w-1 h-1 rounded-full" style={{ background: MODEL_COLORS[m] }} />
                      <span className="text-xs font-mono text-white/30 truncate">{MODEL_LABELS[m] || m}</span>
                      <span className="text-xs font-mono ml-auto" style={{ color: MODEL_COLORS[m] }}>{(s * 100).toFixed(0)}%</span>
                    </div>
                  ))}
                </div>
              </div>
              <div>
                <p className="text-xs text-white/30 font-mono mb-2">Top Signals</p>
                <div className="space-y-1">
                  {(result.contributing_signals || []).slice(0, 5).map((sig, i) => (
                    <div key={i} className="flex items-center gap-2">
                      <span className="text-xs text-white/20 font-mono w-4">{i + 1}.</span>
                      <span className="text-xs font-mono text-white/50 truncate flex-1">{sig.signal?.split('_').slice(1, 4).join('_')}</span>
                      <span className="text-xs font-mono text-accent-cyan">{(sig.importance * 100).toFixed(0)}%</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>

          {/* LLM Analysis */}
          {llm && (
            <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
              {/* Quick Alert (Groq) */}
              <div className="card-glass rounded-xl p-5 border border-accent-amber/20">
                <div className="flex items-center gap-2 mb-3">
                  <Zap size={14} className="text-accent-amber" />
                  <h4 className="font-display font-semibold text-white/90 text-sm">Quick Alert</h4>
                  <span className="ml-auto text-xs font-mono text-white/20">{llm.models_used?.quick_alert || 'Groq'}</span>
                </div>
                <div className="bg-accent-amber/5 rounded-lg p-3 border border-accent-amber/10">
                  <MarkdownText text={llm.quick_alert} />
                </div>
              </div>

              {/* Investigation Path */}
              <div className="card-glass rounded-xl p-5 border border-accent-purple/20">
                <div className="flex items-center gap-2 mb-3">
                  <Search size={14} className="text-accent-purple" />
                  <h4 className="font-display font-semibold text-white/90 text-sm">Investigation Path</h4>
                </div>
                <div className="space-y-2">
                  {(llm.investigation_path || []).map((step, i) => (
                    <div key={i} className="flex items-start gap-3 text-xs">
                      <span className="w-5 h-5 rounded flex-shrink-0 bg-accent-purple/20 text-accent-purple font-mono flex items-center justify-center text-[10px] mt-0.5">{i + 1}</span>
                      <span className="text-white/50 font-mono leading-relaxed">{step}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* Root Cause Analysis (Gemini) */}
          {llm?.root_cause_analysis && (
            <div className="card-glass rounded-xl p-5 border border-accent-cyan/20">
              <div className="flex items-center gap-2 mb-4">
                <Brain size={14} className="text-accent-cyan" />
                <h4 className="font-display font-semibold text-white/90">Deep Root Cause Analysis</h4>
                <span className="ml-auto text-xs font-mono text-white/20">{llm.models_used?.root_cause || 'Gemini'}</span>
              </div>
              <div className="bg-accent-cyan/5 rounded-lg p-4 border border-accent-cyan/10">
                <MarkdownText text={llm.root_cause_analysis} />
              </div>
            </div>
          )}

          {/* Historical Similar */}
          {result.historical_similar?.length > 0 && (
            <div className="card-glass rounded-xl p-5">
              <h4 className="font-display font-semibold text-white/90 mb-3 text-sm">Similar Historical Events</h4>
              <div className="space-y-2">
                {result.historical_similar.map((h, i) => (
                  <div key={i} className="flex items-center gap-4 text-xs font-mono rounded-lg px-3 py-2 bg-bg-elevated">
                    <span className="text-white/30">#{i + 1}</span>
                    <span className="text-white/50">Unit {h.unit_id} · Cycle {h.time_cycle}</span>
                    <span className="text-white/30">RUL: {h.rul}</span>
                    <span className="ml-auto" style={{ color: getSeverityColor(h.severity) }}>
                      {(h.anomaly_score * 100).toFixed(1)}% · {h.severity}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* LLM availability notice */}
          {!llm?.llm_available && (
            <div className="card-glass rounded-xl p-4 border border-white/5">
              <p className="text-white/30 text-xs font-mono">
                💡 LLM analysis unavailable. Check your GEMINI_API_KEY and GROQ_API_KEY in backend/.env
              </p>
            </div>
          )}
        </div>
      )}

      {/* Empty state */}
      {!result && !loading && !error && (
        <div className="card-glass rounded-xl p-16 flex flex-col items-center gap-4 text-center">
          <Brain size={40} className="text-white/10" />
          <p className="text-white/30 font-mono text-sm">Click "Analyze with AI" to run full root cause analysis</p>
          <p className="text-white/20 font-mono text-xs">Uses Gemini 1.5 Flash + Groq Llama3-70b · SHAP values · Attention weights</p>
        </div>
      )}
    </div>
  )
}
