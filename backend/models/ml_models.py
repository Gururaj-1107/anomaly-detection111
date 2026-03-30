"""
ML-Based Anomaly Detection Models:
1. Isolation Forest (tree-based, handles high dimensions well)
2. One-Class SVM (kernel-based, good for compact clusters)
Both enhanced with correlation-aware features.
"""

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.svm import OneClassSVM
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
from typing import Dict, List, Optional, Tuple
import shap
import logging
import joblib
import os

logger = logging.getLogger(__name__)


class CorrelationAwareFeatureEngineer:
    """
    Adds inter-signal correlation features to raw sensor data.
    Captures collective anomalies where individual signals look normal
    but their joint behavior is anomalous.
    """

    def __init__(self, top_pairs: int = 20):
        self.top_pairs = top_pairs
        self.correlation_pairs: List[Tuple[str, str]] = []
        self.fitted = False

    def fit(self, df: pd.DataFrame, feature_cols: List[str]):
        corr_matrix = df[feature_cols].corr().abs()
        pairs = []
        for i in range(len(feature_cols)):
            for j in range(i + 1, len(feature_cols)):
                c = corr_matrix.iloc[i, j]
                if not np.isnan(c):
                    pairs.append((feature_cols[i], feature_cols[j], c))

        pairs.sort(key=lambda x: x[2], reverse=True)
        self.correlation_pairs = [(a, b) for a, b, _ in pairs[: self.top_pairs]]
        self.fitted = True
        logger.info(f"Found {len(self.correlation_pairs)} high-correlation pairs")
        return self

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        for col_a, col_b in self.correlation_pairs:
            if col_a in df.columns and col_b in df.columns:
                name = f"corr_{col_a[:15]}_{col_b[:15]}"
                df[name] = df[col_a] * df[col_b]  # Interaction term
                df[f"{name}_diff"] = df[col_a] - df[col_b]  # Deviation term
        return df

    def fit_transform(self, df: pd.DataFrame, feature_cols: List[str]) -> pd.DataFrame:
        self.fit(df, feature_cols)
        return self.transform(df)


class IsolationForestDetector:
    """
    Isolation Forest with correlation-aware feature engineering and SHAP explainability.
    """

    def __init__(
        self,
        n_estimators: int = 200,
        contamination: float = 0.1,
        max_features: float = 0.8,
        random_state: int = 42,
    ):
        self.n_estimators = n_estimators
        self.contamination = contamination
        self.max_features = max_features
        self.random_state = random_state

        self.feature_engineer = CorrelationAwareFeatureEngineer()
        self.scaler = StandardScaler()
        self.model = IsolationForest(
            n_estimators=n_estimators,
            contamination=contamination,
            max_features=max_features,
            random_state=random_state,
            n_jobs=-1,
        )
        self.feature_cols: List[str] = []
        self.all_feature_cols: List[str] = []
        self.explainer: Optional[shap.TreeExplainer] = None
        self.fitted = False

    def fit(self, df: pd.DataFrame, feature_cols: List[str]):
        self.feature_cols = feature_cols
        df_engineered = self.feature_engineer.fit_transform(df, feature_cols)
        self.all_feature_cols = [
            c for c in df_engineered.columns
            if c not in {"unit_id", "time_cycle", "is_anomaly", "rul", "severity"}
            and df_engineered[c].dtype in [np.float64, np.float32, np.int64, np.int32]
        ]
        X = df_engineered[self.all_feature_cols].fillna(0).values
        X_scaled = self.scaler.fit_transform(X)
        self.model.fit(X_scaled)

        # SHAP explainer (tree-based, fast)
        try:
            self.explainer = shap.TreeExplainer(self.model)
            logger.info("SHAP TreeExplainer initialized")
        except Exception as e:
            logger.warning(f"SHAP init failed: {e}")
            self.explainer = None

        self.fitted = True
        logger.info(f"IsolationForest fitted: {X_scaled.shape}")
        return self

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        """Returns anomaly scores in [0, 1] where higher = more anomalous."""
        df_engineered = self.feature_engineer.transform(df)
        X = df_engineered[self.all_feature_cols].fillna(0).values
        X_scaled = self.scaler.transform(X)
        # decision_function returns negative scores; more negative = more anomalous
        raw_scores = -self.model.decision_function(X_scaled)
        # Normalize to [0, 1]
        min_s, max_s = raw_scores.min(), raw_scores.max()
        if max_s == min_s:
            return np.zeros(len(raw_scores))
        return (raw_scores - min_s) / (max_s - min_s)

    def get_shap_explanation(self, sample_df: pd.DataFrame, top_k: int = 5) -> List[Dict]:
        """Return SHAP-based feature importance for a sample."""
        if self.explainer is None:
            return self._fallback_explanation(sample_df, top_k)

        try:
            df_engineered = self.feature_engineer.transform(sample_df)
            X = df_engineered[self.all_feature_cols].fillna(0).values
            X_scaled = self.scaler.transform(X)
            shap_values = self.explainer.shap_values(X_scaled)
            mean_abs_shap = np.abs(shap_values).mean(axis=0)
            top_indices = np.argsort(mean_abs_shap)[::-1][:top_k]
            return [
                {
                    "signal": self.all_feature_cols[i],
                    "shap_value": round(float(mean_abs_shap[i]), 4),
                    "importance": round(float(mean_abs_shap[i] / (mean_abs_shap.sum() + 1e-8)), 4),
                }
                for i in top_indices
            ]
        except Exception as e:
            logger.warning(f"SHAP explanation failed: {e}")
            return self._fallback_explanation(sample_df, top_k)

    def _fallback_explanation(self, sample_df: pd.DataFrame, top_k: int) -> List[Dict]:
        df_engineered = self.feature_engineer.transform(sample_df)
        X = df_engineered[self.all_feature_cols].fillna(0).values
        X_scaled = self.scaler.transform(X)
        feature_scores = np.abs(X_scaled[0]) if len(X_scaled) > 0 else np.zeros(len(self.all_feature_cols))
        top_indices = np.argsort(feature_scores)[::-1][:top_k]
        total = feature_scores.sum() + 1e-8
        return [
            {
                "signal": self.all_feature_cols[i],
                "shap_value": round(float(feature_scores[i]), 4),
                "importance": round(float(feature_scores[i] / total), 4),
            }
            for i in top_indices
        ]

    def save(self, path: str):
        joblib.dump(self, path)

    @classmethod
    def load(cls, path: str) -> "IsolationForestDetector":
        return joblib.load(path)


class OneClassSVMDetector:
    """
    One-Class SVM for anomaly detection.
    Uses RBF kernel; best for datasets with compact normal clusters.
    """

    def __init__(self, nu: float = 0.1, kernel: str = "rbf", gamma: str = "scale"):
        self.nu = nu
        self.kernel = kernel
        self.gamma = gamma

        self.feature_engineer = CorrelationAwareFeatureEngineer(top_pairs=10)
        self.scaler = StandardScaler()
        self.model = OneClassSVM(nu=nu, kernel=kernel, gamma=gamma)
        self.feature_cols: List[str] = []
        self.all_feature_cols: List[str] = []
        self.fitted = False

    def fit(self, df: pd.DataFrame, feature_cols: List[str]):
        self.feature_cols = feature_cols
        # OC-SVM is slow with large datasets; subsample for fitting
        n_train = min(len(df), 5000)
        df_sample = df.sample(n=n_train, random_state=42) if len(df) > n_train else df

        df_engineered = self.feature_engineer.fit_transform(df_sample, feature_cols)
        self.all_feature_cols = [
            c for c in df_engineered.columns
            if c not in {"unit_id", "time_cycle", "is_anomaly", "rul", "severity"}
            and df_engineered[c].dtype in [np.float64, np.float32, np.int64, np.int32]
        ]
        X = df_engineered[self.all_feature_cols].fillna(0).values
        X_scaled = self.scaler.fit_transform(X)
        self.model.fit(X_scaled)
        self.fitted = True
        logger.info(f"OneClassSVM fitted on {X_scaled.shape[0]} samples, {X_scaled.shape[1]} features")
        return self

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        df_engineered = self.feature_engineer.transform(df)
        X = df_engineered[self.all_feature_cols].fillna(0).values
        X_scaled = self.scaler.transform(X)
        raw_scores = -self.model.decision_function(X_scaled)
        min_s, max_s = raw_scores.min(), raw_scores.max()
        if max_s == min_s:
            return np.zeros(len(raw_scores))
        return (raw_scores - min_s) / (max_s - min_s)

    def get_contributing_signals(self, sample_df: pd.DataFrame, top_k: int = 5) -> List[Dict]:
        """Approximate feature importance via perturbation."""
        df_engineered = self.feature_engineer.transform(sample_df)
        X = df_engineered[self.all_feature_cols].fillna(0).values
        X_scaled = self.scaler.transform(X)
        base_score = -self.model.decision_function(X_scaled)[0]

        importances = []
        for i, col in enumerate(self.all_feature_cols):
            X_perturbed = X_scaled.copy()
            X_perturbed[:, i] = 0  # Zero out the feature
            perturbed_score = -self.model.decision_function(X_perturbed)[0]
            importance = abs(base_score - perturbed_score)
            importances.append((col, importance))

        importances.sort(key=lambda x: x[1], reverse=True)
        total = sum(v for _, v in importances) + 1e-8
        return [
            {"signal": k, "importance": round(v / total, 4)}
            for k, v in importances[:top_k]
        ]

    def save(self, path: str):
        joblib.dump(self, path)

    @classmethod
    def load(cls, path: str) -> "OneClassSVMDetector":
        return joblib.load(path)
