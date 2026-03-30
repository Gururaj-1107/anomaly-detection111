export const SEVERITY_COLORS = {
  critical: '#ff3b5c',
  warning: '#ffaa00',
  info: '#00d4ff',
  normal: '#00ff88',
}

export const SEVERITY_BG = {
  critical: 'rgba(255,59,92,0.12)',
  warning: 'rgba(255,170,0,0.12)',
  info: 'rgba(0,212,255,0.12)',
  normal: 'rgba(0,255,136,0.08)',
}

export const SEVERITY_BORDER = {
  critical: 'rgba(255,59,92,0.4)',
  warning: 'rgba(255,170,0,0.4)',
  info: 'rgba(0,212,255,0.4)',
  normal: 'rgba(0,255,136,0.3)',
}

export const getSeverityColor = (s) => SEVERITY_COLORS[s] || SEVERITY_COLORS.normal
export const getSeverityBg = (s) => SEVERITY_BG[s] || SEVERITY_BG.normal
export const getSeverityBorder = (s) => SEVERITY_BORDER[s] || SEVERITY_BORDER.normal

export const MODEL_COLORS = {
  dynamic_threshold: '#00d4ff',
  seasonal: '#a855f7',
  isolation_forest: '#00ff88',
  one_class_svm: '#ffaa00',
  lstm_autoencoder: '#ff6b6b',
  tranad: '#f59e0b',
}

export const MODEL_LABELS = {
  dynamic_threshold: 'Dynamic Threshold',
  seasonal: 'Seasonal Decomp.',
  isolation_forest: 'Isolation Forest',
  one_class_svm: 'One-Class SVM',
  lstm_autoencoder: 'LSTM Autoencoder',
  tranad: 'TranAD',
}

export const fmtScore = (v) => (typeof v === 'number' ? (v * 100).toFixed(1) + '%' : 'N/A')
export const fmtPct = (v) => (typeof v === 'number' ? (v * 100).toFixed(1) + '%' : 'N/A')
