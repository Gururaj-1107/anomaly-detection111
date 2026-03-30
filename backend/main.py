"""
FastAPI Backend for Multi-Signal Anomaly Detection System
Endpoints: data ingestion, model training, anomaly detection, LLM explainability, WebSocket streaming
"""

import asyncio
import json
import logging
import os
import random
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

load_dotenv()

from data.dataset import load_or_generate, get_feature_columns
from services.ensemble import EnsembleAnomalyDetector, get_severity
from services.llm_service import get_llm_service

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────
# Global State
# ─────────────────────────────────────────────
detector: Optional[EnsembleAnomalyDetector] = None
dataset: Optional[pd.DataFrame] = None
scored_dataset: Optional[pd.DataFrame] = None
is_training = False
training_progress = {"status": "idle", "progress": 0, "message": ""}
active_connections: List[WebSocket] = []


# ─────────────────────────────────────────────
# Startup
# ─────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    global detector, dataset, scored_dataset, is_training, training_progress
    logger.info("🚀 Starting Anomaly Detection System...")

    data_dir = os.getenv("DATA_DIR", "./data")
    model_dir = os.getenv("MODEL_DIR", "./models/saved")

    dataset = load_or_generate(data_dir)
    logger.info(f"Dataset loaded: {dataset.shape}")

    detector = EnsembleAnomalyDetector(model_dir=model_dir)

    # Auto-train on startup (async so it doesn't block)
    asyncio.create_task(auto_train())
    yield
    logger.info("Shutting down...")


async def auto_train():
    global detector, dataset, scored_dataset, is_training, training_progress
    is_training = True
    training_progress = {"status": "training", "progress": 10, "message": "Loading dataset..."}

    try:
        await asyncio.sleep(0.1)
        training_progress = {"status": "training", "progress": 30, "message": "Fitting statistical models..."}
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, detector.fit, dataset)
        training_progress = {"status": "training", "progress": 90, "message": "Scoring dataset..."}
        scored_dataset = await loop.run_in_executor(None, detector.predict_batch, dataset)
        training_progress = {"status": "complete", "progress": 100, "message": "Training complete!"}
        logger.info("✅ Auto-training complete")
    except Exception as e:
        training_progress = {"status": "error", "progress": 0, "message": str(e)}
        logger.error(f"Training failed: {e}", exc_info=True)
    finally:
        is_training = False


# ─────────────────────────────────────────────
# App
# ─────────────────────────────────────────────
app = FastAPI(
    title="Multi-Signal Anomaly Detection API",
    description="Industrial IoT anomaly detection with ML ensemble + LLM explainability",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173").split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─────────────────────────────────────────────
# Pydantic Models
# ─────────────────────────────────────────────
class FeedbackRequest(BaseModel):
    timestamp: str
    predicted_anomaly: bool
    confirmed_anomaly: bool
    score: float


class ExplainRequest(BaseModel):
    sample_index: int = 0
    include_llm: bool = True


# ─────────────────────────────────────────────
# Health & Status
# ─────────────────────────────────────────────
@app.get("/health")
async def health():
    return {
        "status": "ok",
        "timestamp": datetime.utcnow().isoformat(),
        "detector_ready": detector is not None and detector.fitted,
        "dataset_loaded": dataset is not None,
        "training_progress": training_progress,
    }


@app.get("/api/status")
async def get_status():
    return {
        "detector_ready": detector is not None and detector.fitted,
        "dataset_rows": len(dataset) if dataset is not None else 0,
        "dataset_cols": len(dataset.columns) if dataset is not None else 0,
        "is_training": is_training,
        "training_progress": training_progress,
        "llm_gemini": get_llm_service().gemini.available,
        "llm_groq": get_llm_service().groq.available,
        "models": list(detector.model_weights.keys()) if detector else [],
    }


# ─────────────────────────────────────────────
# Dataset Info
# ─────────────────────────────────────────────
@app.get("/api/dataset/info")
async def dataset_info():
    if dataset is None:
        raise HTTPException(503, "Dataset not loaded")
    feature_cols = get_feature_columns(dataset)
    return {
        "total_rows": len(dataset),
        "total_features": len(feature_cols),
        "feature_names": feature_cols[:20],  # First 20 for display
        "units": int(dataset["unit_id"].nunique()) if "unit_id" in dataset.columns else 0,
        "anomaly_rate": float(dataset["is_anomaly"].mean()) if "is_anomaly" in dataset.columns else 0,
        "severity_distribution": (
            dataset["severity"].value_counts().to_dict() if "severity" in dataset.columns else {}
        ),
    }


@app.get("/api/dataset/signals")
async def get_signals(unit_id: int = 1, limit: int = 200):
    """Return time-series signal data for a specific engine unit."""
    if dataset is None:
        raise HTTPException(503, "Dataset not loaded")

    unit_data = dataset[dataset["unit_id"] == unit_id].head(limit) if "unit_id" in dataset.columns else dataset.head(limit)
    feature_cols = get_feature_columns(dataset)[:10]  # Top 10 signals for visualization

    result = []
    for _, row in unit_data.iterrows():
        record = {
            "time_cycle": int(row.get("time_cycle", 0)),
            "is_anomaly": int(row.get("is_anomaly", 0)),
            "severity": str(row.get("severity", "normal")),
            "rul": int(row.get("rul", 0)),
        }
        for col in feature_cols:
            if col in row:
                record[col] = round(float(row[col]), 4)
        result.append(record)

    return {"unit_id": unit_id, "signals": result, "feature_cols": feature_cols}


# ─────────────────────────────────────────────
# Anomaly Detection Results
# ─────────────────────────────────────────────
@app.get("/api/anomalies")
async def get_anomalies(
    severity: Optional[str] = None,
    unit_id: Optional[int] = None,
    limit: int = 100,
):
    """Return detected anomalies from scored dataset."""
    if scored_dataset is None:
        if is_training:
            raise HTTPException(503, "Model training in progress")
        raise HTTPException(503, "Model not trained yet")

    df = scored_dataset.copy()

    if unit_id is not None and "unit_id" in df.columns:
        df = df[df["unit_id"] == unit_id]

    df = df[df["is_anomaly_predicted"] == 1]

    if severity:
        df = df[df["severity"] == severity]

    df = df.sort_values("anomaly_score", ascending=False).head(limit)

    result = []
    for _, row in df.iterrows():
        record = {
            "time_cycle": int(row.get("time_cycle", 0)),
            "unit_id": int(row.get("unit_id", 0)),
            "anomaly_score": round(float(row.get("anomaly_score", 0)), 4),
            "severity": str(row.get("severity", "normal")),
            "rul": int(row.get("rul", -1)),
            "model_scores": {
                m: round(float(row.get(f"score_{m}", 0)), 4)
                for m in (detector.model_weights if detector else {})
            },
        }
        result.append(record)

    return {
        "anomalies": result,
        "total": len(result),
        "filters": {"severity": severity, "unit_id": unit_id},
    }


@app.get("/api/metrics")
async def get_metrics():
    """Model performance metrics."""
    if detector is None or not detector.fitted or dataset is None:
        raise HTTPException(503, "Model not ready")
    loop = asyncio.get_event_loop()
    metrics = await loop.run_in_executor(None, detector.get_performance_metrics, dataset)
    return metrics


@app.get("/api/anomaly-timeline")
async def anomaly_timeline(unit_id: int = 1):
    """Return anomaly score timeline for a unit."""
    if scored_dataset is None:
        raise HTTPException(503, "Model not trained")

    df = scored_dataset[scored_dataset["unit_id"] == unit_id] if "unit_id" in scored_dataset.columns else scored_dataset
    df = df.sort_values("time_cycle") if "time_cycle" in df.columns else df

    return {
        "unit_id": unit_id,
        "timeline": [
            {
                "time_cycle": int(row.get("time_cycle", i)),
                "anomaly_score": round(float(row.get("anomaly_score", 0)), 4),
                "severity": str(row.get("severity", "normal")),
                "rul": int(row.get("rul", 0)),
                "is_anomaly": int(row.get("is_anomaly", 0)),
                "is_anomaly_predicted": int(row.get("is_anomaly_predicted", 0)),
            }
            for i, (_, row) in enumerate(df.iterrows())
        ],
    }


# ─────────────────────────────────────────────
# LLM Explainability
# ─────────────────────────────────────────────
@app.post("/api/explain")
async def explain_anomaly(request: ExplainRequest):
    """Get LLM-powered explanation for a specific anomaly."""
    if detector is None or not detector.fitted or scored_dataset is None:
        raise HTTPException(503, "Model not ready")

    anomaly_rows = scored_dataset[scored_dataset["is_anomaly_predicted"] == 1]
    if len(anomaly_rows) == 0:
        raise HTTPException(404, "No anomalies detected")

    idx = min(request.sample_index, len(anomaly_rows) - 1)
    row = anomaly_rows.iloc[idx]

    feature_cols = get_feature_columns(scored_dataset)[:10]
    sensor_readings = {col: round(float(row.get(col, 0)), 4) for col in feature_cols}

    # Get contributing signals
    sample_df = pd.DataFrame([row[feature_cols].to_dict()])
    contributing_signals = detector._get_contributing_signals(sample_df)

    anomaly_result = {
        "anomaly_score": float(row.get("anomaly_score", 0)),
        "severity": str(row.get("severity", "warning")),
        "timestamp": datetime.utcnow().isoformat(),
        "model_scores": {
            m: float(row.get(f"score_{m}", 0)) for m in detector.model_weights
        },
    }

    # Historical similar anomalies
    historical = detector.get_anomaly_history(dataset, limit=10)[:3]

    if not request.include_llm:
        return {
            "anomaly": anomaly_result,
            "contributing_signals": contributing_signals,
            "sensor_readings": sensor_readings,
            "historical_similar": historical,
        }

    # Run LLM analysis
    llm_service = get_llm_service()
    explanation = await llm_service.get_full_explanation(
        anomaly_result, sensor_readings, contributing_signals, historical
    )

    return {
        "anomaly": anomaly_result,
        "contributing_signals": contributing_signals,
        "sensor_readings": sensor_readings,
        "historical_similar": historical,
        "llm_explanation": explanation,
    }


# ─────────────────────────────────────────────
# Feedback & Adaptive Learning
# ─────────────────────────────────────────────
@app.post("/api/feedback")
async def submit_feedback(feedback: FeedbackRequest, background_tasks: BackgroundTasks):
    """Submit operator feedback for adaptive learning."""
    if detector is None:
        raise HTTPException(503, "Detector not initialized")

    detector.record_feedback(
        feedback.timestamp,
        feedback.predicted_anomaly,
        feedback.confirmed_anomaly,
        feedback.score,
    )

    # Count feedback
    total_feedback = len(detector.feedback_log)
    correct = sum(1 for f in detector.feedback_log if f["correct"])
    accuracy = correct / total_feedback if total_feedback > 0 else 0

    return {
        "message": "Feedback recorded",
        "total_feedback": total_feedback,
        "accuracy": round(accuracy, 4),
        "retraining_triggered": False,  # Would trigger after N samples
    }


@app.post("/api/retrain")
async def trigger_retrain(background_tasks: BackgroundTasks):
    """Manually trigger model retraining."""
    if is_training:
        raise HTTPException(409, "Training already in progress")
    background_tasks.add_task(auto_train)
    return {"message": "Retraining triggered", "status": "started"}


# ─────────────────────────────────────────────
# WebSocket: Real-time Streaming Simulation
# ─────────────────────────────────────────────
@app.websocket("/ws/stream")
async def websocket_stream(websocket: WebSocket):
    """Streams simulated real-time sensor readings with anomaly scores."""
    await websocket.accept()
    active_connections.append(websocket)
    logger.info(f"WebSocket connected. Total: {len(active_connections)}")

    if dataset is None or detector is None or not detector.fitted:
        await websocket.send_json({"error": "System not ready"})
        await websocket.close()
        return

    feature_cols = get_feature_columns(dataset)

    # Pick a random engine unit for streaming
    unit_ids = dataset["unit_id"].unique() if "unit_id" in dataset.columns else [1]
    unit_id = int(random.choice(unit_ids))
    unit_data = dataset[dataset["unit_id"] == unit_id].sort_values("time_cycle") if "unit_id" in dataset.columns else dataset

    try:
        for _, row in unit_data.iterrows():
            if websocket.client_state.value != 1:  # Not connected
                break

            # Add realistic noise to simulate live sensor readings
            sample = {}
            for col in feature_cols:
                val = float(row.get(col, 0))
                noise = np.random.normal(0, abs(val) * 0.005 + 0.001)
                sample[col] = round(val + noise, 4)

            # Score the sample
            result = detector.predict_single(sample)
            result["unit_id"] = unit_id
            result["time_cycle"] = int(row.get("time_cycle", 0))
            result["rul"] = int(row.get("rul", 0))
            result["ground_truth_anomaly"] = int(row.get("is_anomaly", 0))

            # Add a few current sensor values for display
            display_sensors = {}
            for col in feature_cols[:6]:
                display_sensors[col] = round(sample.get(col, 0), 4)
            result["sensor_readings"] = display_sensors

            await websocket.send_json(result)
            await asyncio.sleep(0.5)  # ~2 readings per second

    except WebSocketDisconnect:
        logger.info("WebSocket client disconnected")
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
    finally:
        if websocket in active_connections:
            active_connections.remove(websocket)


@app.get("/api/units")
async def list_units():
    """List all engine unit IDs."""
    if dataset is None:
        return {"units": [1]}
    if "unit_id" in dataset.columns:
        return {"units": sorted(dataset["unit_id"].unique().tolist())}
    return {"units": [1]}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=os.getenv("BACKEND_HOST", "0.0.0.0"),
        port=int(os.getenv("BACKEND_PORT", 8000)),
        reload=True,
    )
