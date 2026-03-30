"""
Statistical Anomaly Detection Models:
1. Dynamic Threshold (EWMA-based adaptive thresholding)
2. Seasonal Decomposition (STL-based residual anomaly detection)
"""

import numpy as np
import pandas as pd
from scipy import stats
from typing import Dict, List, Tuple, Optional
import logging

logger = logging.getLogger(__name__)


class DynamicThresholdDetector:
    """
    Exponentially Weighted Moving Average (EWMA) based dynamic thresholding.
    Adapts to concept drift by continuously updating mean and variance.
    """

    def __init__(self, alpha: float = 0.1, z_threshold: float = 3.0):
        self.alpha = alpha  # EWMA smoothing factor
        self.z_threshold = z_threshold
        self.ewma_mean: Dict[str, float] = {}
        self.ewma_var: Dict[str, float] = {}
        self.fitted = False
        self.feature_cols: List[str] = []

    def fit(self, df: pd.DataFrame, feature_cols: List[str]):
        self.feature_cols = feature_cols
        for col in feature_cols:
            vals = df[col].dropna().values
            if len(vals) > 0:
                self.ewma_mean[col] = float(np.mean(vals[:100]))
                self.ewma_var[col] = float(np.var(vals[:100]) + 1e-8)
        self.fitted = True
        logger.info(f"DynamicThreshold fitted on {len(feature_cols)} features")
        return self

    def _update_ewma(self, col: str, value: float):
        m = self.ewma_mean.get(col, value)
        v = self.ewma_var.get(col, 1.0)
        self.ewma_mean[col] = self.alpha * value + (1 - self.alpha) * m
        self.ewma_var[col] = self.alpha * (value - m) ** 2 + (1 - self.alpha) * v

    def score_sample(self, sample: Dict[str, float]) -> Tuple[float, Dict[str, float]]:
        """Score a single sample. Returns (anomaly_score, per_feature_scores)."""
        per_feature = {}
        for col in self.feature_cols:
            if col not in sample:
                continue
            val = sample[col]
            m = self.ewma_mean.get(col, val)
            v = max(self.ewma_var.get(col, 1.0), 1e-8)
            z = abs(val - m) / np.sqrt(v)
            per_feature[col] = float(z)
            self._update_ewma(col, val)

        if not per_feature:
            return 0.0, {}

        # Aggregate: use 95th percentile of z-scores (not max, more robust)
        scores = list(per_feature.values())
        agg_score = float(np.percentile(scores, 95))
        # Normalize to [0, 1]
        normalized = min(agg_score / (self.z_threshold * 2), 1.0)
        return normalized, per_feature

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        """Predict anomaly scores for a DataFrame."""
        scores = []
        for _, row in df.iterrows():
            sample = {col: row[col] for col in self.feature_cols if col in row.index}
            score, _ = self.score_sample(sample)
            scores.append(score)
        return np.array(scores)

    def get_contributing_signals(self, sample: Dict[str, float], top_k: int = 5) -> List[Dict]:
        """Return top-k contributing signals for explainability."""
        _, per_feature = self.score_sample(sample)
        sorted_signals = sorted(per_feature.items(), key=lambda x: x[1], reverse=True)
        return [
            {"signal": k, "z_score": round(v, 3), "importance": round(v / max(per_feature.values(), 1e-8), 3)}
            for k, v in sorted_signals[:top_k]
        ]


class SeasonalDecompositionDetector:
    """
    STL-based seasonal decomposition for detecting contextual anomalies.
    Fits a seasonal + trend model; anomalies are large residuals.
    """

    def __init__(self, period: int = 30, threshold_multiplier: float = 3.0):
        self.period = period
        self.threshold_multiplier = threshold_multiplier
        self.residual_stats: Dict[str, Tuple[float, float]] = {}  # (mean, std)
        self.fitted = False
        self.feature_cols: List[str] = []

    def fit(self, df: pd.DataFrame, feature_cols: List[str]):
        self.feature_cols = feature_cols

        for col in feature_cols:
            series = df[col].ffill().fillna(0).values
            if len(series) < self.period * 2:
                self.residual_stats[col] = (0.0, 1.0)
                continue

            residuals = self._compute_residuals(series)
            self.residual_stats[col] = (float(np.mean(residuals)), float(np.std(residuals) + 1e-8))

        self.fitted = True
        logger.info(f"SeasonalDecomposition fitted on {len(feature_cols)} features")
        return self

    def _compute_residuals(self, series: np.ndarray) -> np.ndarray:
        """Simple seasonal decomposition using moving average."""
        n = len(series)
        trend = pd.Series(series).rolling(window=self.period, center=True, min_periods=1).mean().values
        detrended = series - trend

        # Seasonal component via average by phase
        seasonal = np.zeros(n)
        for i in range(self.period):
            indices = range(i, n, self.period)
            phase_vals = detrended[list(indices)]
            seasonal[list(indices)] = np.nanmean(phase_vals)

        residuals = series - trend - seasonal
        return residuals

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        """Return anomaly scores for DataFrame."""
        feature_scores = np.zeros((len(df), len(self.feature_cols)))

        for j, col in enumerate(self.feature_cols):
            if col not in df.columns:
                continue
            series = df[col].ffill().fillna(0).values
            residuals = self._compute_residuals(series)
            mean, std = self.residual_stats.get(col, (0.0, 1.0))
            z_scores = np.abs(residuals - mean) / std
            feature_scores[:, j] = z_scores

        # Aggregate across features (95th percentile per sample)
        agg_scores = np.percentile(feature_scores, 95, axis=1)

        # Normalize to [0, 1]
        max_score = np.percentile(agg_scores, 99) if len(agg_scores) > 0 else 1.0
        normalized = np.clip(agg_scores / (max_score + 1e-8), 0, 1)
        return normalized

    def get_seasonal_context(self, col: str, value: float) -> Dict:
        """Return how anomalous a value is given seasonal context."""
        mean, std = self.residual_stats.get(col, (0.0, 1.0))
        z = abs(value - mean) / std
        return {
            "signal": col,
            "expected_range": (round(mean - 2 * std, 3), round(mean + 2 * std, 3)),
            "actual": round(value, 3),
            "z_score": round(z, 3),
            "is_contextual_anomaly": z > self.threshold_multiplier,
        }
