"""Crop price prediction service using Scikit-learn (Random Forest + Linear Regression baseline).

Clearly distinguishes model-generated estimates from farmer-listed prices and historical data.
"""
from datetime import date
from typing import Optional

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from ..models import PriceHistory

MIN_TRAINING_ROWS = 20


def predict_crop_price(
    crop_name: str,
    district: str = "Ernakulam",
    target_date: Optional[date] = None,
) -> dict:
    """Train on stored PriceHistory and return an estimated price with MAE/RMSE metrics."""
    target_date = target_date or date.today()
    rows = (
        PriceHistory.query
        .order_by(PriceHistory.recorded_date.asc())
        .all()
    )

    if len(rows) < MIN_TRAINING_ROWS:
        crop_rows = [float(r.recorded_price) for r in rows if r.crop_name.lower() == crop_name.lower()]
        avg_price = round(sum(crop_rows) / len(crop_rows), 2) if crop_rows else None
        return {
            "crop_name": crop_name,
            "district": district,
            "target_date": target_date.isoformat(),
            "estimated_price": avg_price,
            "model_used": "historical_mean_fallback",
            "is_demo_estimate": True,
            "metrics": None,
            "disclaimer": (
                "Insufficient historical data (<20 rows) to train ML regression models; "
                "showing historical mean where available."
            ),
        }

    records = [
        {
            "crop_name": r.crop_name,
            "district": r.district,
            "recorded_price": float(r.recorded_price),
            "recorded_date": r.recorded_date,
            "unit": r.unit,
            "data_source": r.data_source,
        }
        for r in rows
    ]
    df = pd.DataFrame(records)
    df["recorded_date"] = pd.to_datetime(df["recorded_date"])
    df = df.sort_values("recorded_date").reset_index(drop=True)

    min_date = df["recorded_date"].min()
    df["days_since_start"] = (df["recorded_date"] - min_date).dt.days
    df["month"] = df["recorded_date"].dt.month
    df["month_sin"] = np.sin(2 * np.pi * df["month"] / 12.0)
    df["month_cos"] = np.cos(2 * np.pi * df["month"] / 12.0)

    # Recent rolling average per (crop_name, district), shifted by 1 to avoid target leakage
    df["recent_avg"] = (
        df.groupby(["crop_name", "district"])["recorded_price"]
        .transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean())
    )
    crop_means = df.groupby("crop_name")["recorded_price"].transform("mean")
    df["recent_avg"] = df["recent_avg"].fillna(crop_means).fillna(df["recorded_price"].mean())

    feature_cols = ["crop_name", "district", "days_since_start", "month_sin", "month_cos", "recent_avg"]
    X = df[feature_cols]
    y = df["recorded_price"]

    split_idx = max(1, int(len(df) * 0.8))
    if split_idx >= len(df):
        split_idx = len(df) - 1
    X_train, X_test = X.iloc[:split_idx], X.iloc[split_idx:]
    y_train, y_test = y.iloc[:split_idx], y.iloc[split_idx:]

    preprocessor = ColumnTransformer(
        transformers=[
            ("cat", OneHotEncoder(handle_unknown="ignore"), ["crop_name", "district"]),
            ("num", "passthrough", ["days_since_start", "month_sin", "month_cos", "recent_avg"]),
        ]
    )

    rf_pipe = Pipeline([
        ("prep", preprocessor),
        ("model", RandomForestRegressor(n_estimators=80, random_state=42)),
    ])
    lr_pipe = Pipeline([
        ("prep", preprocessor),
        ("model", LinearRegression()),
    ])

    rf_pipe.fit(X_train, y_train)
    lr_pipe.fit(X_train, y_train)

    rf_pred_test = rf_pipe.predict(X_test)
    lr_pred_test = lr_pipe.predict(X_test)

    rf_mae = round(float(mean_absolute_error(y_test, rf_pred_test)), 2)
    rf_rmse = round(float(np.sqrt(mean_squared_error(y_test, rf_pred_test))), 2)
    lr_mae = round(float(mean_absolute_error(y_test, lr_pred_test)), 2)
    lr_rmse = round(float(np.sqrt(mean_squared_error(y_test, lr_pred_test))), 2)

    best_name = "RandomForestRegressor" if rf_rmse <= lr_rmse else "LinearRegression"
    best_pipe = rf_pipe if rf_rmse <= lr_rmse else lr_pipe
    # Re-fit chosen model on full history for the final forecast
    best_pipe.fit(X, y)

    crop_match = df[df["crop_name"].str.lower() == crop_name.lower()]
    if crop_match.empty:
        return {
            "crop_name": crop_name,
            "district": district,
            "target_date": target_date.isoformat(),
            "estimated_price": None,
            "model_used": best_name,
            "is_demo_estimate": True,
            "metrics": {
                "random_forest": {"mae": rf_mae, "rmse": rf_rmse},
                "linear_regression": {"mae": lr_mae, "rmse": lr_rmse},
                "training_rows": len(X_train),
                "test_rows": len(X_test),
            },
            "disclaimer": f"No historical price rows stored for '{crop_name}'.",
        }

    canonical_crop = crop_match["crop_name"].iloc[0]
    unit = crop_match["unit"].iloc[0]
    sub = crop_match[crop_match["district"].str.lower() == district.lower()]
    if sub.empty:
        sub = crop_match
    canonical_district = sub["district"].iloc[0]
    recent_val = float(sub["recorded_price"].tail(3).mean())

    target_ts = pd.Timestamp(target_date)
    pred_df = pd.DataFrame([{
        "crop_name": canonical_crop,
        "district": canonical_district,
        "days_since_start": (target_ts - min_date).days,
        "month_sin": float(np.sin(2 * np.pi * target_ts.month / 12.0)),
        "month_cos": float(np.cos(2 * np.pi * target_ts.month / 12.0)),
        "recent_avg": recent_val,
    }])
    predicted_price = round(max(1.0, float(best_pipe.predict(pred_df)[0])), 2)

    return {
        "crop_name": canonical_crop,
        "district": canonical_district,
        "unit": unit,
        "target_date": target_date.isoformat(),
        "estimated_price": predicted_price,
        "model_used": best_name,
        "is_demo_estimate": True,
        "data_source": df["data_source"].iloc[-1],
        "metrics": {
            "random_forest": {"mae": rf_mae, "rmse": rf_rmse},
            "linear_regression": {"mae": lr_mae, "rmse": lr_rmse},
            "training_rows": len(X_train),
            "test_rows": len(X_test),
        },
        "disclaimer": (
            "Model-generated estimate trained on synthetic historical demo data; "
            "not verified official market pricing."
        ),
    }
