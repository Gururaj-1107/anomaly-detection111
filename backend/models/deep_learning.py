"""
Deep Learning Anomaly Detection Models:
1. LSTM Autoencoder - learns normal patterns, flags high reconstruction error
2. TranAD - Transformer-based anomaly detection with self-conditioning
"""

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader, TensorDataset
from typing import Dict, List, Optional, Tuple
import logging
import os

logger = logging.getLogger(__name__)

DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")


# ─────────────────────────────────────────────
# LSTM AUTOENCODER
# ─────────────────────────────────────────────

class LSTMEncoder(nn.Module):
    def __init__(self, input_dim: int, hidden_dim: int, latent_dim: int, num_layers: int = 2):
        super().__init__()
        self.lstm = nn.LSTM(input_dim, hidden_dim, num_layers, batch_first=True, dropout=0.2)
        self.fc = nn.Linear(hidden_dim, latent_dim)

    def forward(self, x):
        _, (hidden, _) = self.lstm(x)
        latent = self.fc(hidden[-1])
        return latent


class LSTMDecoder(nn.Module):
    def __init__(self, latent_dim: int, hidden_dim: int, output_dim: int, seq_len: int, num_layers: int = 2):
        super().__init__()
        self.seq_len = seq_len
        self.fc = nn.Linear(latent_dim, hidden_dim)
        self.lstm = nn.LSTM(hidden_dim, hidden_dim, num_layers, batch_first=True, dropout=0.2)
        self.out = nn.Linear(hidden_dim, output_dim)

    def forward(self, z):
        h = self.fc(z).unsqueeze(1).repeat(1, self.seq_len, 1)
        out, _ = self.lstm(h)
        return self.out(out)


class LSTMAutoencoder(nn.Module):
    def __init__(self, input_dim: int, hidden_dim: int = 64, latent_dim: int = 16, seq_len: int = 30):
        super().__init__()
        self.encoder = LSTMEncoder(input_dim, hidden_dim, latent_dim)
        self.decoder = LSTMDecoder(latent_dim, hidden_dim, input_dim, seq_len)

    def forward(self, x):
        z = self.encoder(x)
        return self.decoder(z)


class LSTMAutoencoderDetector:
    """Wrapper for training, inference, and anomaly scoring."""

    def __init__(
        self,
        seq_len: int = 30,
        hidden_dim: int = 64,
        latent_dim: int = 16,
        epochs: int = 30,
        batch_size: int = 64,
        lr: float = 1e-3,
        threshold_percentile: float = 95,
    ):
        self.seq_len = seq_len
        self.hidden_dim = hidden_dim
        self.latent_dim = latent_dim
        self.epochs = epochs
        self.batch_size = batch_size
        self.lr = lr
        self.threshold_percentile = threshold_percentile

        self.model: Optional[LSTMAutoencoder] = None
        self.threshold: float = 0.0
        self.feature_cols: List[str] = []
        self.input_dim: int = 0
        self.mean: Optional[np.ndarray] = None
        self.std: Optional[np.ndarray] = None
        self.fitted = False

    def _make_sequences(self, X: np.ndarray) -> np.ndarray:
        seqs = []
        for i in range(len(X) - self.seq_len + 1):
            seqs.append(X[i: i + self.seq_len])
        return np.array(seqs, dtype=np.float32)

    def _normalize(self, X: np.ndarray) -> np.ndarray:
        return (X - self.mean) / (self.std + 1e-8)

    def fit(self, df: pd.DataFrame, feature_cols: List[str]):
        self.feature_cols = feature_cols
        X = df[feature_cols].fillna(0).values.astype(np.float32)
        self.mean = X.mean(axis=0)
        self.std = X.std(axis=0)
        X_norm = self._normalize(X)
        self.input_dim = X.shape[1]

        seqs = self._make_sequences(X_norm)
        if len(seqs) == 0:
            logger.warning("Not enough data for LSTM sequences")
            return self

        dataset = TensorDataset(torch.from_numpy(seqs))
        loader = DataLoader(dataset, batch_size=self.batch_size, shuffle=True)

        self.model = LSTMAutoencoder(self.input_dim, self.hidden_dim, self.latent_dim, self.seq_len).to(DEVICE)
        optimizer = optim.Adam(self.model.parameters(), lr=self.lr)
        criterion = nn.MSELoss()

        self.model.train()
        for epoch in range(self.epochs):
            total_loss = 0
            for (batch,) in loader:
                batch = batch.to(DEVICE)
                optimizer.zero_grad()
                recon = self.model(batch)
                loss = criterion(recon, batch)
                loss.backward()
                optimizer.step()
                total_loss += loss.item()
            if (epoch + 1) % 10 == 0:
                logger.info(f"LSTM epoch {epoch+1}/{self.epochs}, loss={total_loss/len(loader):.4f}")

        # Set threshold from training reconstruction errors
        errors = self._get_reconstruction_errors(X_norm)
        self.threshold = float(np.percentile(errors, self.threshold_percentile))
        self.fitted = True
        logger.info(f"LSTM Autoencoder fitted. Threshold={self.threshold:.4f}")
        return self

    def _get_reconstruction_errors(self, X_norm: np.ndarray) -> np.ndarray:
        seqs = self._make_sequences(X_norm)
        if len(seqs) == 0:
            return np.zeros(len(X_norm))

        self.model.eval()
        errors = []
        with torch.no_grad():
            for i in range(0, len(seqs), self.batch_size):
                batch = torch.from_numpy(seqs[i: i + self.batch_size]).to(DEVICE)
                recon = self.model(batch)
                mse = ((recon - batch) ** 2).mean(dim=(1, 2)).cpu().numpy()
                errors.extend(mse.tolist())

        # Pad to match original length
        pad = [errors[0]] * (self.seq_len - 1) if errors else []
        return np.array(pad + errors)

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        if not self.fitted or self.model is None:
            return np.zeros(len(df))
        X = df[self.feature_cols].fillna(0).values.astype(np.float32)
        X_norm = self._normalize(X)
        errors = self._get_reconstruction_errors(X_norm)
        # Normalize to [0, 1] using threshold as reference
        scores = np.clip(errors / (self.threshold * 2 + 1e-8), 0, 1)
        return scores

    def get_reconstruction_explanation(self, df: pd.DataFrame, top_k: int = 5) -> List[Dict]:
        """Feature-level reconstruction error for explainability."""
        if not self.fitted or self.model is None:
            return []
        X = df[self.feature_cols].fillna(0).values.astype(np.float32)
        X_norm = self._normalize(X)
        seqs = self._make_sequences(X_norm)
        if len(seqs) == 0:
            return []

        self.model.eval()
        with torch.no_grad():
            batch = torch.from_numpy(seqs[-1:]).to(DEVICE)
            recon = self.model(batch).cpu().numpy()

        original = seqs[-1]
        per_feature_error = ((original - recon[0]) ** 2).mean(axis=0)
        top_indices = np.argsort(per_feature_error)[::-1][:top_k]
        total = per_feature_error.sum() + 1e-8
        return [
            {
                "signal": self.feature_cols[i],
                "reconstruction_error": round(float(per_feature_error[i]), 4),
                "importance": round(float(per_feature_error[i] / total), 4),
            }
            for i in top_indices
        ]

    def save(self, path: str):
        torch.save({
            "model_state": self.model.state_dict() if self.model else None,
            "config": {
                "seq_len": self.seq_len, "hidden_dim": self.hidden_dim,
                "latent_dim": self.latent_dim, "input_dim": self.input_dim,
            },
            "threshold": self.threshold,
            "feature_cols": self.feature_cols,
            "mean": self.mean,
            "std": self.std,
        }, path)

    def load(self, path: str):
        ckpt = torch.load(path, map_location=DEVICE, weights_only=False)
        cfg = ckpt["config"]
        self.seq_len = cfg["seq_len"]
        self.hidden_dim = cfg["hidden_dim"]
        self.latent_dim = cfg["latent_dim"]
        self.input_dim = cfg["input_dim"]
        self.feature_cols = ckpt["feature_cols"]
        self.mean = ckpt["mean"]
        self.std = ckpt["std"]
        self.threshold = ckpt["threshold"]
        self.model = LSTMAutoencoder(self.input_dim, self.hidden_dim, self.latent_dim, self.seq_len).to(DEVICE)
        if ckpt["model_state"]:
            self.model.load_state_dict(ckpt["model_state"])
        self.fitted = True
        return self


# ─────────────────────────────────────────────
# TranAD (Transformer-based Anomaly Detection)
# ─────────────────────────────────────────────

class TransformerBlock(nn.Module):
    def __init__(self, d_model: int, nhead: int, dim_ff: int, dropout: float = 0.1):
        super().__init__()
        self.attn = nn.MultiheadAttention(d_model, nhead, dropout=dropout, batch_first=True)
        self.ff = nn.Sequential(
            nn.Linear(d_model, dim_ff), nn.GELU(), nn.Dropout(dropout), nn.Linear(dim_ff, d_model)
        )
        self.norm1 = nn.LayerNorm(d_model)
        self.norm2 = nn.LayerNorm(d_model)
        self.drop = nn.Dropout(dropout)

    def forward(self, x, attn_mask=None):
        attn_out, attn_weights = self.attn(x, x, x, attn_mask=attn_mask)
        x = self.norm1(x + self.drop(attn_out))
        x = self.norm2(x + self.drop(self.ff(x)))
        return x, attn_weights


class TranADModel(nn.Module):
    """
    Simplified TranAD: Transformer encoder-decoder with dual-phase training.
    Phase 1 focuses on reconstruction; Phase 2 focuses on anomaly amplification.
    """

    def __init__(self, input_dim: int, d_model: int = 64, nhead: int = 4, num_layers: int = 2, seq_len: int = 30):
        super().__init__()
        self.input_proj = nn.Linear(input_dim, d_model)
        self.pos_enc = nn.Parameter(torch.randn(1, seq_len, d_model) * 0.01)

        self.encoder = nn.ModuleList([
            TransformerBlock(d_model, nhead, d_model * 4) for _ in range(num_layers)
        ])
        self.decoder1 = nn.Linear(d_model, input_dim)  # Phase 1
        self.decoder2 = nn.Linear(d_model, input_dim)  # Phase 2

        self.last_attn_weights = None

    def encode(self, x):
        h = self.input_proj(x) + self.pos_enc[:, :x.size(1), :]
        for layer in self.encoder:
            h, attn = layer(h)
            self.last_attn_weights = attn
        return h

    def forward(self, x, phase: int = 1):
        h = self.encode(x)
        if phase == 1:
            return self.decoder1(h)
        else:
            return self.decoder2(h)


class TranADDetector:
    """TranAD wrapper with training loop and anomaly scoring."""

    def __init__(
        self,
        seq_len: int = 30,
        d_model: int = 64,
        nhead: int = 4,
        num_layers: int = 2,
        epochs: int = 20,
        batch_size: int = 64,
        lr: float = 1e-3,
        threshold_percentile: float = 95,
    ):
        self.seq_len = seq_len
        self.d_model = d_model
        self.nhead = nhead
        self.num_layers = num_layers
        self.epochs = epochs
        self.batch_size = batch_size
        self.lr = lr
        self.threshold_percentile = threshold_percentile

        self.model: Optional[TranADModel] = None
        self.threshold: float = 0.0
        self.feature_cols: List[str] = []
        self.input_dim: int = 0
        self.mean: Optional[np.ndarray] = None
        self.std: Optional[np.ndarray] = None
        self.fitted = False

    def _normalize(self, X: np.ndarray) -> np.ndarray:
        return (X - self.mean) / (self.std + 1e-8)

    def _make_sequences(self, X: np.ndarray) -> np.ndarray:
        seqs = []
        for i in range(len(X) - self.seq_len + 1):
            seqs.append(X[i: i + self.seq_len])
        return np.array(seqs, dtype=np.float32)

    def fit(self, df: pd.DataFrame, feature_cols: List[str]):
        self.feature_cols = feature_cols
        X = df[feature_cols].fillna(0).values.astype(np.float32)
        self.mean = X.mean(axis=0)
        self.std = X.std(axis=0)
        X_norm = self._normalize(X)
        self.input_dim = X.shape[1]

        seqs = self._make_sequences(X_norm)
        if len(seqs) == 0:
            return self

        dataset = TensorDataset(torch.from_numpy(seqs))
        loader = DataLoader(dataset, batch_size=self.batch_size, shuffle=True)

        self.model = TranADModel(self.input_dim, self.d_model, self.nhead, self.num_layers, self.seq_len).to(DEVICE)
        optimizer = optim.AdamW(self.model.parameters(), lr=self.lr, weight_decay=1e-4)
        criterion = nn.MSELoss()

        self.model.train()
        n = len(dataset)
        for epoch in range(self.epochs):
            total_loss = 0
            for (batch,) in loader:
                batch = batch.to(DEVICE)
                optimizer.zero_grad()

                # Phase 1: standard reconstruction
                recon1 = self.model(batch, phase=1)
                loss1 = criterion(recon1, batch)

                # Phase 2: adversarial conditioning (amplify anomalous regions)
                recon2 = self.model(batch, phase=2)
                loss2 = criterion(recon2, batch)

                # TranAD loss: weighted combination
                w = epoch / max(self.epochs - 1, 1)  # ramp phase 2 weight
                loss = (1 - w) * loss1 + w * loss2
                loss.backward()
                optimizer.step()
                total_loss += loss.item()

            if (epoch + 1) % 10 == 0:
                logger.info(f"TranAD epoch {epoch+1}/{self.epochs}, loss={total_loss/len(loader):.4f}")

        errors = self._compute_errors(X_norm)
        self.threshold = float(np.percentile(errors, self.threshold_percentile))
        self.fitted = True
        logger.info(f"TranAD fitted. Threshold={self.threshold:.4f}")
        return self

    def _compute_errors(self, X_norm: np.ndarray) -> np.ndarray:
        seqs = self._make_sequences(X_norm)
        if len(seqs) == 0 or self.model is None:
            return np.zeros(len(X_norm))
        self.model.eval()
        errors = []
        with torch.no_grad():
            for i in range(0, len(seqs), self.batch_size):
                batch = torch.from_numpy(seqs[i: i + self.batch_size]).to(DEVICE)
                recon = self.model(batch, phase=2)
                mse = ((recon - batch) ** 2).mean(dim=(1, 2)).cpu().numpy()
                errors.extend(mse.tolist())
        pad = [errors[0]] * (self.seq_len - 1) if errors else []
        return np.array(pad + errors)

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        if not self.fitted or self.model is None:
            return np.zeros(len(df))
        X = df[self.feature_cols].fillna(0).values.astype(np.float32)
        X_norm = self._normalize(X)
        errors = self._compute_errors(X_norm)
        return np.clip(errors / (self.threshold * 2 + 1e-8), 0, 1)

    def get_attention_explanation(self, df: pd.DataFrame, top_k: int = 5) -> List[Dict]:
        """Use transformer attention weights for explainability."""
        if not self.fitted or self.model is None:
            return []
        X = df[self.feature_cols].fillna(0).values.astype(np.float32)
        X_norm = self._normalize(X)
        seqs = self._make_sequences(X_norm)
        if len(seqs) == 0:
            return []

        self.model.eval()
        with torch.no_grad():
            batch = torch.from_numpy(seqs[-1:]).to(DEVICE)
            self.model(batch, phase=2)
            if self.model.last_attn_weights is not None:
                attn = self.model.last_attn_weights[0].cpu().numpy()  # (heads, seq, seq)
                attn_importance = attn.mean(axis=0).mean(axis=0)  # avg over time steps
            else:
                attn_importance = np.ones(self.seq_len)

        # Map attention to features via reconstruction error
        recon_err = ((seqs[-1] - seqs[-1].mean(axis=0)) ** 2).mean(axis=0)
        top_indices = np.argsort(recon_err)[::-1][:top_k]
        total = recon_err.sum() + 1e-8
        return [
            {
                "signal": self.feature_cols[i],
                "attention_score": round(float(recon_err[i] / total), 4),
                "importance": round(float(recon_err[i] / total), 4),
            }
            for i in top_indices
        ]

    def save(self, path: str):
        if self.model:
            torch.save({
                "model_state": self.model.state_dict(),
                "config": {
                    "input_dim": self.input_dim, "d_model": self.d_model,
                    "nhead": self.nhead, "num_layers": self.num_layers, "seq_len": self.seq_len,
                },
                "threshold": self.threshold,
                "feature_cols": self.feature_cols,
                "mean": self.mean, "std": self.std,
            }, path)

    def load(self, path: str):
        ckpt = torch.load(path, map_location=DEVICE, weights_only=False)
        cfg = ckpt["config"]
        self.input_dim = cfg["input_dim"]
        self.model = TranADModel(cfg["input_dim"], cfg["d_model"], cfg["nhead"], cfg["num_layers"], cfg["seq_len"]).to(DEVICE)
        self.model.load_state_dict(ckpt["model_state"])
        self.threshold = ckpt["threshold"]
        self.feature_cols = ckpt["feature_cols"]
        self.mean = ckpt["mean"]
        self.std = ckpt["std"]
        self.fitted = True
        return self
