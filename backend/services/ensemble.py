"""
Ensemble Anomaly Detector + LLM Explainability Service
Combines all 4 model types into a unified scoring system with
Gemini + Groq powered root-cause analysis and adaptive learning.
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime
import logging
import os
import json

from models.statistical import DynamicThresholdDetector, SeasonalDecompositionDetector
from models.ml_models import IsolationForestDetector, OneClassSVMDetector
from models.deep_learning import LSTMAutoencoderDetector, TranADDetector
from data.dataset import get_feature_columns

logger = logging.getLogger(__name__)


SEVERITY_THRESHOLDS = {
    "critical": 0.75,
    "warning": 0.50,
    "info": 0.30,
}

MODEL_WEIGHTS = {
    "dynamic_threshold": 0.15,
    "seasonal": 0.10,
    "isolation_forest": 0.30,
    "one_class_svm": 0.15,
    "lstm_autoencoder": 0.20,
    "tranad": 0.10,
}


def get_severity(score: float) -> str:
    if score >= SEVERITY_THRESHOLDS["critical"]:
        return "critical"
    elif score >= SEVERITY_THRESHOLDS["warning"]:
        return "warning"
    elif score >= SEVERITY_THRESHOLDS["info"]:
        return "info"
    return "normal"


class EnsembleAnomalyDetector:
    """
    Weighted ensemble of all detection models.
    Provides unified scoring, explainability, and adaptive retraining.
    """

    def __init__(self, model_dir: str = "./models/saved"):
        self.model_dir = model_dir
        os.makedirs(model_dir, exist_ok=True)

        # Model instances
        self.dynamic_threshold = DynamicThresholdDetector(alpha=0.1, z_threshold=3.0)
        self.seasonal = SeasonalDecompositionDetector(period=30)
        self.isolation_forest = IsolationForestDetector(n_estimators=100, contamination=0.1)
        self.one_class_svm = OneClassSVMDetector(nu=0.1)
        self.lstm_autoencoder = LSTMAutoencoderDetector(seq_len=20, hidden_dim=32, latent_dim=8, epochs=10)
        self.tranad = TranADDetector(seq_len=20, d_model=32, nhead=4, num_layers=2, epochs=10)

        self.feature_cols: List[str] = []
        self.fitted = False
        self.feedback_log: List[Dict] = []  # For adaptive learning
        self.model_weights = MODEL_WEIGHTS.copy()

    def fit(self, df: pd.DataFrame):
        """Fit all models on the training dataset."""
        self.feature_cols = get_feature_columns(df)
        logger.info(f"Fitting ensemble on {len(df)} samples, {len(self.feature_cols)} features")

        # Split: use 80% for training
        n_train = int(len(df) * 0.8)
        train_df = df.iloc[:n_train]

        # Train all models
        logger.info("Fitting Statistical models...")
        self.dynamic_threshold.fit(train_df, self.feature_cols)
        self.seasonal.fit(train_df, self.feature_cols)

        logger.info("Fitting ML models...")
        self.isolation_forest.fit(train_df, self.feature_cols)
        self.one_class_svm.fit(train_df, self.feature_cols)

        logger.info("Fitting Deep Learning models...")
        self.lstm_autoencoder.fit(train_df, self.feature_cols)
        self.tranad.fit(train_df, self.feature_cols)

        self.fitted = True
        logger.info("Ensemble fitting complete!")
        return self

    def predict_batch(self, df: pd.DataFrame) -> pd.DataFrame:
        """Score all rows in a DataFrame."""
        results = df.copy()

        # Get scores from each model
        scores = {}
        try:
            scores["dynamic_threshold"] = self.dynamic_threshold.predict(df)
        except Exception as e:
            logger.warning(f"DynamicThreshold failed: {e}")
            scores["dynamic_threshold"] = np.zeros(len(df))

        try:
            scores["seasonal"] = self.seasonal.predict(df)
        except Exception as e:
            logger.warning(f"Seasonal failed: {e}")
            scores["seasonal"] = np.zeros(len(df))

        try:
            scores["isolation_forest"] = self.isolation_forest.predict(df)
        except Exception as e:
            logger.warning(f"IsolationForest failed: {e}")
            scores["isolation_forest"] = np.zeros(len(df))

        try:
            scores["one_class_svm"] = self.one_class_svm.predict(df)
        except Exception as e:
            logger.warning(f"OneClassSVM failed: {e}")
            scores["one_class_svm"] = np.zeros(len(df))

        try:
            scores["lstm_autoencoder"] = self.lstm_autoencoder.predict(df)
        except Exception as e:
            logger.warning(f"LSTM failed: {e}")
            scores["lstm_autoencoder"] = np.zeros(len(df))

        try:
            scores["tranad"] = self.tranad.predict(df)
        except Exception as e:
            logger.warning(f"TranAD failed: {e}")
            scores["tranad"] = np.zeros(len(df))

        # Weighted ensemble score
        ensemble_score = np.zeros(len(df))
        for model_name, model_scores in scores.items():
            w = self.model_weights.get(model_name, 0.1)
            ensemble_score += w * model_scores

        results["anomaly_score"] = ensemble_score
        results["severity"] = [get_severity(s) for s in ensemble_score]
        results["is_anomaly_predicted"] = (ensemble_score >= SEVERITY_THRESHOLDS["info"]).astype(int)

        for model_name, model_scores in scores.items():
            results[f"score_{model_name}"] = model_scores

        return results

    def predict_single(self, sample: Dict[str, float]) -> Dict[str, Any]:
        """Score a single sample (for real-time streaming)."""
        df = pd.DataFrame([sample])
        # Ensure all feature columns exist
        for col in self.feature_cols:
            if col not in df.columns:
                df[col] = 0.0

        scored = self.predict_batch(df)
        row = scored.iloc[0]
        score = float(row["anomaly_score"])

        # Get contributing signals
        contributing = self._get_contributing_signals(df)

        return {
            "anomaly_score": round(score, 4),
            "severity": get_severity(score),
            "is_anomaly": score >= SEVERITY_THRESHOLDS["info"],
            "model_scores": {
                model: round(float(row.get(f"score_{model}", 0)), 4)
                for model in self.model_weights
            },
            "contributing_signals": contributing,
            "timestamp": datetime.utcnow().isoformat(),
        }

    def _get_contributing_signals(self, df: pd.DataFrame, top_k: int = 5) -> List[Dict]:
        """Get top contributing signals from available explainers."""
        contributions = {}

        # Isolation Forest (SHAP)
        try:
            shap_signals = self.isolation_forest.get_shap_explanation(df, top_k=top_k)
            for sig in shap_signals:
                name = sig["signal"]
                contributions[name] = contributions.get(name, 0) + sig["importance"] * self.model_weights["isolation_forest"]
        except Exception:
            pass

        # LSTM Autoencoder reconstruction error
        try:
            lstm_signals = self.lstm_autoencoder.get_reconstruction_explanation(df, top_k=top_k)
            for sig in lstm_signals:
                name = sig["signal"]
                contributions[name] = contributions.get(name, 0) + sig["importance"] * self.model_weights["lstm_autoencoder"]
        except Exception:
            pass

        # TranAD attention
        try:
            tranad_signals = self.tranad.get_attention_explanation(df, top_k=top_k)
            for sig in tranad_signals:
                name = sig["signal"]
                contributions[name] = contributions.get(name, 0) + sig["importance"] * self.model_weights["tranad"]
        except Exception:
            pass

        total = sum(contributions.values()) + 1e-8
        sorted_contrib = sorted(contributions.items(), key=lambda x: x[1], reverse=True)[:top_k]
        return [
            {"signal": k, "importance": round(v / total, 4), "weight": round(v, 4)}
            for k, v in sorted_contrib
        ]

    def record_feedback(self, timestamp: str, prediction: bool, actual: bool, score: float):
        """Record operator feedback for adaptive learning."""
        self.feedback_log.append({
            "timestamp": timestamp,
            "predicted_anomaly": prediction,
            "confirmed_anomaly": actual,
            "score": score,
            "correct": prediction == actual,
        })
        logger.info(f"Feedback recorded: pred={prediction}, actual={actual}, score={score:.3f}")

    def get_performance_metrics(self, df: pd.DataFrame) -> Dict:
        """Compute F1, precision, recall on labeled data."""
        if "is_anomaly" not in df.columns:
            return {}

        scored = self.predict_batch(df)
        y_true = df["is_anomaly"].values
        y_pred = scored["is_anomaly_predicted"].values

        tp = int(((y_pred == 1) & (y_true == 1)).sum())
        fp = int(((y_pred == 1) & (y_true == 0)).sum())
        fn = int(((y_pred == 0) & (y_true == 1)).sum())
        tn = int(((y_pred == 0) & (y_true == 0)).sum())

        precision = tp / (tp + fp + 1e-8)
        recall = tp / (tp + fn + 1e-8)
        f1 = 2 * precision * recall / (precision + recall + 1e-8)
        fpr = fp / (fp + tn + 1e-8)

        # Per-model metrics
        model_metrics = {}
        for model_name in self.model_weights:
            score_col = f"score_{model_name}"
            if score_col in scored.columns:
                y_pred_model = (scored[score_col] >= SEVERITY_THRESHOLDS["info"]).astype(int).values
                tp_m = int(((y_pred_model == 1) & (y_true == 1)).sum())
                fp_m = int(((y_pred_model == 1) & (y_true == 0)).sum())
                fn_m = int(((y_pred_model == 0) & (y_true == 1)).sum())
                p_m = tp_m / (tp_m + fp_m + 1e-8)
                r_m = tp_m / (tp_m + fn_m + 1e-8)
                f1_m = 2 * p_m * r_m / (p_m + r_m + 1e-8)
                model_metrics[model_name] = {
                    "precision": round(p_m, 4), "recall": round(r_m, 4), "f1": round(f1_m, 4)
                }

        return {
            "ensemble": {
                "precision": round(precision, 4),
                "recall": round(recall, 4),
                "f1": round(f1, 4),
                "fpr": round(fpr, 4),
                "tp": tp, "fp": fp, "fn": fn, "tn": tn,
            },
            "per_model": model_metrics,
        }

    def get_anomaly_history(self, df: pd.DataFrame, limit: int = 50) -> List[Dict]:
        """Return recent anomaly events for historical comparison."""
        scored = self.predict_batch(df)
        anomalies = scored[scored["is_anomaly_predicted"] == 1].tail(limit)
        records = []
        for _, row in anomalies.iterrows():
            records.append({
                "time_cycle": int(row.get("time_cycle", 0)),
                "unit_id": int(row.get("unit_id", 0)),
                "anomaly_score": round(float(row["anomaly_score"]), 4),
                "severity": row["severity"],
                "rul": int(row.get("rul", -1)),
            })
        return records
