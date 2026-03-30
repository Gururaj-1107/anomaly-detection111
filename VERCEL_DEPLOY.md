# Vercel Deployment Guide — SentinelAI Anomaly Detection

## Architecture Overview

```
Vercel (Frontend - React/Vite)
    │
    │  HTTPS API calls (VITE_API_BASE_URL)
    │  WSS WebSocket  (VITE_WS_BASE_URL)
    ▼
Backend Host (Railway / Render / Fly.io)
    │  FastAPI + Uvicorn
    └─ Python 3.13, pandas, sklearn, etc.
```

> ⚠️ **Vercel cannot host your Python backend.** Vercel is for the React frontend only.
> You must deploy the FastAPI backend separately (Railway is the easiest free option).

---

## Step 1 — Deploy Backend (Railway — recommended)

1. Go to https://railway.app and sign in with GitHub
2. Click **New Project → Deploy from GitHub repo**
3. Select your repo, set the **root directory** to `backend/`
4. Railway auto-detects Python. Set these in **Variables** tab:
   ```
   GEMINI_API_KEY=your_key
   GROQ_API_KEY=your_key
   CORS_ORIGINS=https://your-frontend.vercel.app
   DATA_DIR=./data
   MODEL_DIR=./models/saved
   LOG_LEVEL=INFO
   ANOMALY_SCORE_THRESHOLD=0.5
   CRITICAL_SCORE_THRESHOLD=0.8
   WARNING_SCORE_THRESHOLD=0.6
   ```
5. In **Settings → Deploy**, set the **Start Command**:
   ```
   uvicorn main:app --host 0.0.0.0 --port $PORT
   ```
6. Railway gives you a public URL like: `https://your-app.railway.app`
   Copy this — you need it for Vercel.

### Alternative: Render.com
- Root directory: `backend`
- Build command: `pip install -r requirements.txt`
- Start command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
- Set the same environment variables as above.

---

## Step 2 — Deploy Frontend to Vercel

### Option A: Via Vercel Dashboard (easiest)

1. Push your project to GitHub
2. Go to https://vercel.com → **New Project**
3. Import your GitHub repo
4. Set **Root Directory** to `frontend/`
5. Framework: **Vite** (auto-detected)
6. Build settings (usually auto-detected):
   - Build Command: `npm run build`
   - Output Directory: `dist`
7. Add **Environment Variables**:
   | Key | Value |
   |-----|-------|
   | `VITE_API_BASE_URL` | `https://your-app.railway.app` |
   | `VITE_WS_BASE_URL` | `wss://your-app.railway.app` |
8. Click **Deploy**

### Option B: Via Vercel CLI

```bash
# Install Vercel CLI
npm i -g vercel

# From the frontend/ directory
cd frontend
vercel

# Follow prompts, then set env vars:
vercel env add VITE_API_BASE_URL
vercel env add VITE_WS_BASE_URL

# Redeploy to pick up env vars
vercel --prod
```

---

## Step 3 — Update Backend CORS

After your Vercel frontend is live, update the backend `CORS_ORIGINS` variable to include your Vercel URL:

```
CORS_ORIGINS=https://your-frontend.vercel.app,http://localhost:5173
```

Redeploy the backend after this change.

---

## Step 4 — Verify Deployment

1. Open your Vercel URL
2. Open DevTools → Network tab
3. Check that API calls go to `https://your-backend.railway.app/api/...`
4. Check that WebSocket connects to `wss://your-backend.railway.app/ws/stream`

---

## Common Errors & Fixes

| Error | Cause | Fix |
|-------|-------|-----|
| `CORS error` on API calls | Backend CORS_ORIGINS missing your Vercel URL | Add Vercel URL to CORS_ORIGINS in backend env vars |
| `WebSocket connection failed` | WSS URL wrong or backend not supporting it | Ensure VITE_WS_BASE_URL starts with `wss://` |
| `404 on page refresh` | SPA routing issue | Already fixed — vercel.json rewrites all routes to index.html |
| `API call to /api/...` returns 404 | VITE_API_BASE_URL not set | Set env var in Vercel dashboard and redeploy |
| Backend cold start timeout | Free tier spins down | Upgrade Railway/Render or add a cron ping |

---

## Local Development (unchanged)

```bash
# Terminal 1 — Backend
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --port 8000

# Terminal 2 — Frontend
cd frontend
npm install
npm run dev
# Opens at http://localhost:5173
# Vite proxy forwards /api → localhost:8000 automatically
```

No env vars needed locally — the Vite proxy in `vite.config.js` handles routing.

---

## Files Changed in This Update

| File | Change |
|------|--------|
| `backend/models/statistical.py` | Fixed `fillna(method="ffill")` → `.ffill()` (lines 106 & 141) |
| `frontend/src/utils/api.js` | Added `VITE_API_BASE_URL` / `VITE_WS_BASE_URL` support |
| `frontend/vercel.json` | Added SPA rewrite rule (fixes 404 on refresh) |
| `frontend/.env.example` | Documents required Vercel env vars |
