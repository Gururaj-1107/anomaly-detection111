import axios from 'axios'

// For Vercel: set VITE_API_BASE_URL in Vercel environment variables
// to your backend URL (e.g. https://your-backend.railway.app)
// In local dev, the Vite proxy handles /api -> localhost:8000
const BASE = import.meta.env.VITE_API_BASE_URL
  ? `${import.meta.env.VITE_API_BASE_URL}/api`
  : '/api'

export const api = axios.create({ baseURL: BASE, timeout: 30000 })

export const fetchStatus = () => api.get('/status').then(r => r.data)
export const fetchDatasetInfo = () => api.get('/dataset/info').then(r => r.data)
export const fetchSignals = (unitId = 1, limit = 200) =>
  api.get(`/dataset/signals?unit_id=${unitId}&limit=${limit}`).then(r => r.data)
export const fetchAnomalies = (params = {}) =>
  api.get('/anomalies', { params }).then(r => r.data)
export const fetchMetrics = () => api.get('/metrics').then(r => r.data)
export const fetchTimeline = (unitId = 1) =>
  api.get(`/anomaly-timeline?unit_id=${unitId}`).then(r => r.data)
export const fetchExplanation = (sampleIndex = 0, includeLlm = true) =>
  api.post('/explain', { sample_index: sampleIndex, include_llm: includeLlm }).then(r => r.data)
export const submitFeedback = (data) => api.post('/feedback', data).then(r => r.data)
export const fetchUnits = () => api.get('/units').then(r => r.data)
export const triggerRetrain = () => api.post('/retrain').then(r => r.data)

export const createWebSocket = () => {
  // For Vercel: use VITE_WS_BASE_URL (e.g. wss://your-backend.railway.app)
  if (import.meta.env.VITE_WS_BASE_URL) {
    return new WebSocket(`${import.meta.env.VITE_WS_BASE_URL}/ws/stream`)
  }
  const protocol = window.location.protocol === 'https:' ? 'wss' : 'ws'
  const host = window.location.host
  return new WebSocket(`${protocol}://${host}/ws/stream`)
}
