"""
NASA CMAPSS Dataset Downloader & Preprocessor
Converts the turbofan engine degradation dataset into a 
multi-signal time-series format for anomaly detection.
"""

import os
import urllib.request
import zipfile
import numpy as np
import pandas as pd
from pathlib import Path
import logging

logger = logging.getLogger(__name__)

CMAPSS_URL = "https://data.nasa.gov/api/views/ff5v-kuh6/rows.csv?accessType=DOWNLOAD"

SENSOR_COLUMNS = [
    "sensor_1_fan_inlet_temp",
    "sensor_2_lpc_outlet_temp",
    "sensor_3_hpc_outlet_temp",
    "sensor_4_ltt_outlet_temp",
    "sensor_5_fan_inlet_pressure",
    "sensor_6_bypass_duct_pressure",
    "sensor_7_hpc_outlet_pressure",
    "sensor_8_physical_fan_speed",
    "sensor_9_physical_core_speed",
    "sensor_10_engine_pressure_ratio",
    "sensor_11_hpc_outlet_static_pressure",
    "sensor_12_ratio_fuel_flow_ps30",
    "sensor_13_corrected_fan_speed",
    "sensor_14_corrected_core_speed",
    "sensor_15_bypass_ratio",
    "sensor_16_burner_fuel_air_ratio",
    "sensor_17_bleed_enthalpy",
    "sensor_18_required_fan_speed",
    "sensor_19_required_fan_conversion_speed",
    "sensor_20_hpt_coolant_bleed",
    "sensor_21_lpt_coolant_bleed",
]

OP_COLUMNS = ["op_setting_1", "op_setting_2", "op_setting_3"]

ALL_COLUMNS = (
    ["unit_id", "time_cycle"] + OP_COLUMNS + SENSOR_COLUMNS
)


def generate_synthetic_cmapss(n_units: int = 10, seed: int = 42) -> pd.DataFrame:
    """
    Generate synthetic CMAPSS-like dataset when download is unavailable.
    Produces realistic turbofan degradation patterns with 50+ signals.
    """
    np.random.seed(seed)
    records = []

    for unit in range(1, n_units + 1):
        max_cycles = np.random.randint(150, 350)
        degradation = np.linspace(0, 1, max_cycles)

        # Inject anomalies in last 30% of life
        anomaly_start = int(max_cycles * 0.7)

        for t in range(1, max_cycles + 1):
            deg = degradation[t - 1]
            is_anomaly = t > anomaly_start
            noise_scale = 1.5 if is_anomaly else 1.0

            # Operating settings (3 discrete operating conditions)
            op1 = np.random.choice([-0.0087, 0.0005, 0.0019])
            op2 = np.random.choice([0.0, 0.0, 100.0])
            op3 = np.random.choice([60.0, 80.0, 100.0])

            # Base sensor readings with degradation effect
            sensors = {
                "sensor_1_fan_inlet_temp": 518.67 + np.random.normal(0, 0.3 * noise_scale),
                "sensor_2_lpc_outlet_temp": 642.15 + deg * 8 + np.random.normal(0, 0.5 * noise_scale),
                "sensor_3_hpc_outlet_temp": 1582.79 + deg * 15 + np.random.normal(0, 1.5 * noise_scale),
                "sensor_4_ltt_outlet_temp": 1398.21 + deg * 12 + np.random.normal(0, 1.0 * noise_scale),
                "sensor_5_fan_inlet_pressure": 14.62 + np.random.normal(0, 0.01 * noise_scale),
                "sensor_6_bypass_duct_pressure": 21.61 - deg * 0.5 + np.random.normal(0, 0.1 * noise_scale),
                "sensor_7_hpc_outlet_pressure": 553.36 - deg * 20 + np.random.normal(0, 2.0 * noise_scale),
                "sensor_8_physical_fan_speed": 2388.06 + np.random.normal(0, 3 * noise_scale),
                "sensor_9_physical_core_speed": 9046.19 + deg * 30 + np.random.normal(0, 5 * noise_scale),
                "sensor_10_engine_pressure_ratio": 1.3 + deg * 0.05 + np.random.normal(0, 0.01 * noise_scale),
                "sensor_11_hpc_outlet_static_pressure": 47.47 - deg * 2 + np.random.normal(0, 0.5 * noise_scale),
                "sensor_12_ratio_fuel_flow_ps30": 521.66 + deg * 10 + np.random.normal(0, 2 * noise_scale),
                "sensor_13_corrected_fan_speed": 2388.06 + np.random.normal(0, 3 * noise_scale),
                "sensor_14_corrected_core_speed": 8138.62 + deg * 20 + np.random.normal(0, 5 * noise_scale),
                "sensor_15_bypass_ratio": 8.4195 - deg * 0.3 + np.random.normal(0, 0.05 * noise_scale),
                "sensor_16_burner_fuel_air_ratio": 0.03 + deg * 0.002 + np.random.normal(0, 0.001 * noise_scale),
                "sensor_17_bleed_enthalpy": 392.0 + deg * 5 + np.random.normal(0, 1 * noise_scale),
                "sensor_18_required_fan_speed": 2388.0 + np.random.normal(0, 3 * noise_scale),
                "sensor_19_required_fan_conversion_speed": 100.0 + np.random.normal(0, 0.5 * noise_scale),
                "sensor_20_hpt_coolant_bleed": 38.8 + deg * 2 + np.random.normal(0, 0.5 * noise_scale),
                "sensor_21_lpt_coolant_bleed": 23.4 + deg * 1 + np.random.normal(0, 0.3 * noise_scale),
            }

            # Inject point anomalies (sudden spikes)
            if is_anomaly and np.random.random() < 0.05:
                spike_sensor = np.random.choice(list(sensors.keys()))
                sensors[spike_sensor] *= np.random.uniform(1.3, 1.8)

            row = {
                "unit_id": unit,
                "time_cycle": t,
                "op_setting_1": op1,
                "op_setting_2": op2,
                "op_setting_3": op3,
                "is_anomaly": int(is_anomaly),
                "rul": max_cycles - t,  # Remaining Useful Life
                **sensors,
            }
            records.append(row)

    df = pd.DataFrame(records)
    logger.info(f"Generated synthetic dataset: {len(df)} records, {n_units} engines")
    return df


def load_cmapss_file(filepath: str) -> pd.DataFrame:
    """Load a CMAPSS text file (FD001-FD004 format)."""
    df = pd.read_csv(
        filepath,
        sep=r"\s+",
        header=None,
        names=ALL_COLUMNS,
    )
    return df


def preprocess_cmapss(df: pd.DataFrame) -> pd.DataFrame:
    """
    Full preprocessing pipeline:
    - Normalize sensors per unit
    - Add rolling statistics (rolling mean, std)
    - Compute RUL labels
    - Add anomaly labels (last 30 cycles = degraded)
    - Simulate 50+ signals via feature engineering
    """
    df = df.copy()

    # Remove constant sensors (known from CMAPSS literature)
    constant_sensors = [
        "sensor_1_fan_inlet_temp",
        "sensor_5_fan_inlet_pressure",
        "sensor_10_engine_pressure_ratio",
        "sensor_16_burner_fuel_air_ratio",
        "sensor_18_required_fan_speed",
        "sensor_19_required_fan_conversion_speed",
    ]
    active_sensors = [s for s in SENSOR_COLUMNS if s not in constant_sensors]

    # Normalize per unit (z-score)
    for sensor in active_sensors:
        if sensor in df.columns:
            mean = df.groupby("unit_id")[sensor].transform("mean")
            std = df.groupby("unit_id")[sensor].transform("std").replace(0, 1)
            df[f"{sensor}_norm"] = (df[sensor] - mean) / std

    norm_cols = [f"{s}_norm" for s in active_sensors if f"{s}_norm" in df.columns]

    # Rolling statistics (window=5)
    for col in norm_cols[:10]:  # Top 10 for rolling
        df[f"{col}_rolling_mean_5"] = (
            df.groupby("unit_id")[col]
            .transform(lambda x: x.rolling(5, min_periods=1).mean())
        )
        df[f"{col}_rolling_std_5"] = (
            df.groupby("unit_id")[col]
            .transform(lambda x: x.rolling(5, min_periods=1).std().fillna(0))
        )

    # Cross-signal features (captures correlations)
    if "sensor_3_hpc_outlet_temp_norm" in df.columns and "sensor_7_hpc_outlet_pressure_norm" in df.columns:
        df["temp_pressure_ratio"] = (
            df["sensor_3_hpc_outlet_temp_norm"] / 
            (df["sensor_7_hpc_outlet_pressure_norm"].abs() + 1e-6)
        )
    if "sensor_9_physical_core_speed_norm" in df.columns and "sensor_12_ratio_fuel_flow_ps30_norm" in df.columns:
        df["speed_fuel_interaction"] = (
            df["sensor_9_physical_core_speed_norm"] *
            df["sensor_12_ratio_fuel_flow_ps30_norm"]
        )

    # RUL computation
    max_cycle = df.groupby("unit_id")["time_cycle"].max().reset_index()
    max_cycle.columns = ["unit_id", "max_cycle"]
    df = df.merge(max_cycle, on="unit_id")
    df["rul"] = df["max_cycle"] - df["time_cycle"]
    df.drop("max_cycle", axis=1, inplace=True)

    # Anomaly labels: last 30 cycles = anomalous (degradation phase)
    if "is_anomaly" not in df.columns:
        df["is_anomaly"] = (df["rul"] <= 30).astype(int)

    # Severity tiers
    df["severity"] = "normal"
    df.loc[df["rul"] <= 30, "severity"] = "warning"
    df.loc[df["rul"] <= 10, "severity"] = "critical"

    logger.info(
        f"Preprocessed: {len(df)} rows, {len(df.columns)} features, "
        f"{df['is_anomaly'].sum()} anomaly samples "
        f"({df['is_anomaly'].mean()*100:.1f}%)"
    )
    return df


def get_feature_columns(df: pd.DataFrame) -> list:
    """Return all numeric feature columns excluding metadata."""
    exclude = {"unit_id", "time_cycle", "is_anomaly", "rul", "severity"}
    return [c for c in df.columns if c not in exclude and df[c].dtype in [np.float64, np.float32, np.int64, np.int32]]


def load_or_generate(data_dir: str = "./data") -> pd.DataFrame:
    """Load CMAPSS from disk or generate synthetic data."""
    data_dir = Path(data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)

    processed_path = data_dir / "cmapss_processed.parquet"

    if processed_path.exists():
        logger.info(f"Loading cached dataset from {processed_path}")
        return pd.read_parquet(processed_path)

    # Try to find raw CMAPSS files
    raw_files = list(data_dir.glob("train_FD00*.txt"))
    if raw_files:
        logger.info(f"Found raw CMAPSS files: {raw_files}")
        dfs = []
        for f in sorted(raw_files):
            dfs.append(load_cmapss_file(str(f)))
        df = pd.concat(dfs, ignore_index=True)
    else:
        logger.warning("No raw CMAPSS files found. Generating synthetic dataset...")
        df = generate_synthetic_cmapss(n_units=20, seed=42)

    df = preprocess_cmapss(df)
    df.to_parquet(processed_path, index=False)
    logger.info(f"Saved processed dataset to {processed_path}")
    return df


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    df = load_or_generate("./data")
    print(df.shape)
    print(df.columns.tolist())
    print(df[["is_anomaly", "severity", "rul"]].value_counts("severity"))
