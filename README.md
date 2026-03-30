# SentinelAI — Multi-Signal Anomaly Detection

> Industrial IoT anomaly detection with 6-model ML ensemble + Gemini/Groq LLM explainability

**→ Read `SETUP_GUIDE.txt` for full setup instructions**

## Quick Start
```bash
# Terminal 1 - Backend
cd backend && python -m venv venv && source venv/bin/activate  # or venv\Scripts\activate on Windows
pip install -r requirements.txt && python main.py

# Terminal 2 - Frontend  
cd frontend && npm install && npm run dev
```

Open: **http://localhost:5173**

## Tech Stack
- **Backend**: FastAPI + PyTorch + scikit-learn + SHAP
- **Models**: Isolation Forest, One-Class SVM, LSTM Autoencoder, TranAD, Dynamic Threshold, Seasonal Decomposition
- **LLM**: Gemini 1.5 Flash (deep analysis) + Groq Llama3-70b (fast alerts)
- **Frontend**: React + Vite + TailwindCSS + Recharts + Framer Motion
- **Dataset**: NASA CMAPSS (or synthetic 50+ signal data auto-generated)
