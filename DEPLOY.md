# 🚀 Deploy in 3 Steps

## Prerequisites
Install Git: https://git-scm.com/downloads

---

## STEP 1 — Push to GitHub

```bash
git init
git add .
git commit -m "Initial commit"
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO_NAME.git
git branch -M main
git push -u origin main
```

Replace YOUR_USERNAME and YOUR_REPO_NAME with your actual GitHub username and repo name.
When asked for password, use a GitHub Personal Access Token (not your password):
https://github.com/settings/tokens → Generate new token → check "repo" scope

---

## STEP 2 — Deploy Backend on Railway

1. Go to https://railway.app → New Project → Deploy from GitHub repo
2. Select your repo → Set Root Directory to: backend
3. Add these Environment Variables in Railway dashboard:

   GEMINI_API_KEY        = (your key)
   GROQ_API_KEY          = (your key)
   CORS_ORIGINS          = https://YOUR-APP.vercel.app
   DATA_DIR              = ./data
   MODEL_DIR             = ./models/saved
   LOG_LEVEL             = INFO
   ANOMALY_SCORE_THRESHOLD   = 0.5
   CRITICAL_SCORE_THRESHOLD  = 0.8
   WARNING_SCORE_THRESHOLD   = 0.6

4. Deploy. Copy your Railway URL e.g. https://your-app.railway.app

---

## STEP 3 — Deploy Frontend on Vercel

1. Go to https://vercel.com → New Project → Import your GitHub repo
2. Set Root Directory to: frontend
3. Add these Environment Variables:

   VITE_API_BASE_URL = https://your-app.railway.app
   VITE_WS_BASE_URL  = wss://your-app.railway.app

4. Deploy. Copy your Vercel URL e.g. https://your-app.vercel.app

5. Go back to Railway → update CORS_ORIGINS to your Vercel URL → Redeploy

---

## Done! ✅
Your app is live at your Vercel URL.
