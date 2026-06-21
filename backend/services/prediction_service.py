# prediction_service.py
"""
SIGMAXIS Platform — ML Prediction Orchestration Service

High-level service that coordinates:
  • Feature engineering  → extract delivery / quality features from DB
  • Model training       → fit DelayPredictor + QualityPredictor (XGBoost / RandomForest)
  • Risk prediction       → per-supplier delay & quality risk scores
  • Model persistence    → save / load from backend/ml/trained_models/
  • Data-sufficiency check → minimum row counts before training

All ML-library imports are wrapped in try/except so the module loads
even when sklearn / xgboost / shap are not installed.
"""

from __future__ import annotations

import json
import logging
import os
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session
from sqlalchemy import func

# Try both import paths (package vs direct)
try:
    from backend.models import Supplier, Order
    from backend.models_v2 import DeliveryRecord, DefectIncident
except ImportError:
    from models import Supplier, Order
    from models_v2 import DeliveryRecord, DefectIncident

# ---------------------------------------------------------------------------
# ML library imports — gracefully optional
# ---------------------------------------------------------------------------
_ML_AVAILABLE = False
try:
    import numpy as np
    import pandas as pd
    from sklearn.model_selection import train_test_split
    from sklearn.metrics import (
        accuracy_score,
        precision_score,
        recall_score,
        f1_score,
        roc_auc_score,
        classification_report,
    )
    from sklearn.preprocessing import LabelEncoder

    _ML_AVAILABLE = True
except ImportError:
    np = None  # type: ignore[assignment]
    pd = None  # type: ignore[assignment]

_XGBOOST_AVAILABLE = False
try:
    from xgboost import XGBClassifier

    _XGBOOST_AVAILABLE = True
except ImportError:
    XGBClassifier = None  # type: ignore[assignment,misc]

_SKLEARN_ENSEMBLE_AVAILABLE = False
try:
    from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier

    _SKLEARN_ENSEMBLE_AVAILABLE = True
except ImportError:
    RandomForestClassifier = None  # type: ignore[assignment,misc]
    GradientBoostingClassifier = None  # type: ignore[assignment,misc]

_SHAP_AVAILABLE = False
try:
    import shap

    _SHAP_AVAILABLE = True
except ImportError:
    shap = None  # type: ignore[assignment]

_JOBLIB_AVAILABLE = False
try:
    import joblib

    _JOBLIB_AVAILABLE = True
except ImportError:
    joblib = None  # type: ignore[assignment]

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

_MODELS_DIR = Path(__file__).resolve().parent.parent / "ml" / "trained_models"
_MIN_DELIVERY_ROWS = 30
_MIN_DEFECT_ROWS = 20
_DELAY_MODEL_FILE = "delay_model.joblib"
_QUALITY_MODEL_FILE = "quality_model.joblib"
_MODEL_META_FILE = "model_meta.json"

# Ensure directory exists
_MODELS_DIR.mkdir(parents=True, exist_ok=True)


# ============================================
# FEATURE ENGINEERING HELPERS
# ============================================

def _extract_delivery_features(
    db: Session,
    workspace_id: Optional[uuid.UUID] = None,
    supplier_id: Optional[uuid.UUID] = None,
) -> "pd.DataFrame":
    """
    Build a feature matrix from DeliveryRecord rows.

    Features per record:
      - qty_planned, qty_delivered, qty_ratio
      - delay_days (target: is_late)
      - planned_month, planned_dow (cyclical)
      - cause_category (one-hot)
      - supplier rolling stats (historical avg delay, late-rate)
    """
    if not _ML_AVAILABLE:
        raise RuntimeError("ML libraries (numpy, pandas, scikit-learn) are not installed.")

    query = db.query(DeliveryRecord)
    if workspace_id:
        query = query.filter(DeliveryRecord.workspace_id == workspace_id)
    if supplier_id:
        query = query.filter(DeliveryRecord.supplier_id == supplier_id)

    records = query.order_by(DeliveryRecord.planned_date).all()
    if not records:
        return pd.DataFrame()

    rows: List[Dict[str, Any]] = []
    for r in records:
        planned = r.planned_date
        actual = r.actual_date
        delay = r.delay_days if r.delay_days is not None else (
            (actual - planned).days if actual and planned else 0
        )
        is_late = 1 if delay > 0 else 0

        qty_planned = r.qty_planned or 1
        qty_delivered = r.qty_delivered or qty_planned
        qty_ratio = qty_delivered / qty_planned if qty_planned > 0 else 1.0

        rows.append({
            "supplier_id": str(r.supplier_id),
            "record_id": str(r.id),
            "qty_planned": qty_planned,
            "qty_delivered": qty_delivered,
            "qty_ratio": round(qty_ratio, 4),
            "delay_days": delay,
            "is_late": is_late,
            "planned_month": planned.month if planned else 1,
            "planned_dow": planned.weekday() if planned else 0,
            "cause_category": r.cause_category.value if r.cause_category else "none",
            "status": r.status or "pending",
        })

    df = pd.DataFrame(rows)

    # ---- Supplier-level rolling features ----
    supplier_stats = df.groupby("supplier_id").agg(
        historical_avg_delay=("delay_days", "mean"),
        historical_late_rate=("is_late", "mean"),
        total_deliveries=("record_id", "count"),
    ).reset_index()

    df = df.merge(supplier_stats, on="supplier_id", how="left")

    # ---- One-hot encode cause_category ----
    cause_dummies = pd.get_dummies(df["cause_category"], prefix="cause")
    df = pd.concat([df, cause_dummies], axis=1)

    return df


def _extract_quality_features(
    db: Session,
    workspace_id: Optional[uuid.UUID] = None,
    supplier_id: Optional[uuid.UUID] = None,
) -> "pd.DataFrame":
    """
    Build a feature matrix from DefectIncident rows.

    Features per incident:
      - qty_defective, qty_inspected, ppm
      - severity encoded (minor=0, major=1, critical=2)
      - cause_category one-hot
      - is_recurrence
      - supplier rolling stats (avg_ppm, defect_rate, total_incidents)
    Target: high_risk (1 if severity is major/critical OR ppm > 5000)
    """
    if not _ML_AVAILABLE:
        raise RuntimeError("ML libraries (numpy, pandas, scikit-learn) are not installed.")

    query = db.query(DefectIncident)
    if workspace_id:
        query = query.filter(DefectIncident.workspace_id == workspace_id)
    if supplier_id:
        query = query.filter(DefectIncident.supplier_id == supplier_id)

    incidents = query.order_by(DefectIncident.created_at).all()
    if not incidents:
        return pd.DataFrame()

    severity_map = {"minor": 0, "major": 1, "critical": 2}

    rows: List[Dict[str, Any]] = []
    for inc in incidents:
        sev_val = inc.severity.value if inc.severity else "minor"
        sev_score = severity_map.get(sev_val, 0)
        ppm = inc.ppm if inc.ppm is not None else 0.0
        qty_defective = inc.qty_defective or 0
        qty_inspected = inc.qty_inspected or 1

        # High-risk target: severe defect or high PPM
        high_risk = 1 if (sev_score >= 1 or ppm > 5000) else 0

        rows.append({
            "supplier_id": str(inc.supplier_id),
            "incident_id": str(inc.id),
            "qty_defective": qty_defective,
            "qty_inspected": qty_inspected,
            "ppm": ppm,
            "severity_score": sev_score,
            "is_recurrence": int(inc.is_recurrence) if inc.is_recurrence else 0,
            "cause_category": inc.cause_category.value if inc.cause_category else "none",
            "high_risk": high_risk,
        })

    df = pd.DataFrame(rows)

    # ---- Supplier-level rolling features ----
    supplier_stats = df.groupby("supplier_id").agg(
        historical_avg_ppm=("ppm", "mean"),
        historical_defect_rate=("high_risk", "mean"),
        total_incidents=("incident_id", "count"),
    ).reset_index()

    df = df.merge(supplier_stats, on="supplier_id", how="left")

    # ---- One-hot encode cause_category ----
    cause_dummies = pd.get_dummies(df["cause_category"], prefix="qcause")
    df = pd.concat([df, cause_dummies], axis=1)

    return df


# ============================================
# MODEL TRAINING
# ============================================

def _select_classifier(name: str = "delay"):
    """Pick the best available classifier: XGBoost → GradientBoosting → RandomForest."""
    if _XGBOOST_AVAILABLE and XGBClassifier is not None:
        return XGBClassifier(
            n_estimators=100,
            max_depth=5,
            learning_rate=0.1,
            use_label_encoder=False,
            eval_metric="logloss",
            random_state=42,
        )
    if _SKLEARN_ENSEMBLE_AVAILABLE and GradientBoostingClassifier is not None:
        return GradientBoostingClassifier(
            n_estimators=100, max_depth=5, learning_rate=0.1, random_state=42
        )
    if _SKLEARN_ENSEMBLE_AVAILABLE and RandomForestClassifier is not None:
        return RandomForestClassifier(
            n_estimators=100, max_depth=10, random_state=42
        )
    raise RuntimeError(
        "No classifier available. Install scikit-learn or xgboost."
    )


def _get_delay_feature_cols(df: "pd.DataFrame") -> List[str]:
    """Return column names used as delay-model features."""
    exclude = {
        "supplier_id", "record_id", "is_late", "delay_days",
        "cause_category", "status",
    }
    return [c for c in df.columns if c not in exclude]


def _get_quality_feature_cols(df: "pd.DataFrame") -> List[str]:
    """Return column names used as quality-model features."""
    exclude = {
        "supplier_id", "incident_id", "high_risk", "cause_category",
    }
    return [c for c in df.columns if c not in exclude]


def _save_model(model: Any, filename: str, workspace_id: Optional[uuid.UUID] = None) -> Path:
    """Persist a trained model via joblib."""
    if not _JOBLIB_AVAILABLE:
        raise RuntimeError("joblib is not installed — cannot save models.")

    target_dir = _MODELS_DIR
    if workspace_id:
        target_dir = target_dir / str(workspace_id)
        target_dir.mkdir(parents=True, exist_ok=True)

    path = target_dir / filename
    joblib.dump(model, path)
    logger.info("Model saved → %s", path)
    return path


def _load_model(filename: str, workspace_id: Optional[uuid.UUID] = None) -> Any:
    """Load a persisted model. Returns None if not found."""
    if not _JOBLIB_AVAILABLE:
        return None

    target_dir = _MODELS_DIR
    if workspace_id:
        target_dir = target_dir / str(workspace_id)

    path = target_dir / filename
    if path.exists():
        return joblib.load(path)
    return None


def _save_meta(meta: Dict[str, Any], workspace_id: Optional[uuid.UUID] = None) -> None:
    """Persist metadata about the last training run."""
    target_dir = _MODELS_DIR
    if workspace_id:
        target_dir = target_dir / str(workspace_id)
        target_dir.mkdir(parents=True, exist_ok=True)

    path = target_dir / _MODEL_META_FILE
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2, default=str)


def _load_meta(workspace_id: Optional[uuid.UUID] = None) -> Optional[Dict[str, Any]]:
    """Load training metadata. Returns None if not available."""
    target_dir = _MODELS_DIR
    if workspace_id:
        target_dir = target_dir / str(workspace_id)

    path = target_dir / _MODEL_META_FILE
    if path.exists():
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    return None


def _evaluate_model(
    model: Any,
    X_test: "pd.DataFrame",
    y_test: "pd.Series",
) -> Dict[str, Any]:
    """Compute classification metrics on the test set."""
    y_pred = model.predict(X_test)
    metrics: Dict[str, Any] = {
        "accuracy": round(float(accuracy_score(y_test, y_pred)), 4),
        "precision": round(float(precision_score(y_test, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_test, y_pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_test, y_pred, zero_division=0)), 4),
    }
    try:
        y_proba = model.predict_proba(X_test)[:, 1]
        metrics["roc_auc"] = round(float(roc_auc_score(y_test, y_proba)), 4)
    except Exception:
        metrics["roc_auc"] = None
    return metrics


def _get_feature_importances(
    model: Any, feature_names: List[str]
) -> List[Dict[str, Any]]:
    """Extract feature importances from a tree-based model."""
    try:
        importances = model.feature_importances_
        pairs = sorted(
            zip(feature_names, importances), key=lambda x: -x[1]
        )
        return [
            {"feature": name, "importance": round(float(imp), 4)}
            for name, imp in pairs
            if imp > 0.001
        ]
    except AttributeError:
        return []


# ============================================
# PUBLIC API
# ============================================

def train_models(
    db: Session,
    workspace_id: Optional[uuid.UUID] = None,
) -> Dict[str, Any]:
    """
    Train both delay and quality prediction models.

    1. Extract features from DeliveryRecord / DefectIncident
    2. Fit XGBoost (or fallback) classifiers
    3. Save to backend/ml/trained_models/
    4. Return training report with metrics, feature importances, class balance

    Returns
    -------
    dict with keys: status, delay_report, quality_report, trained_at
    """
    if not _ML_AVAILABLE:
        return {
            "status": "error",
            "message": "ML libraries not installed (numpy, pandas, scikit-learn). "
                       "Install them with: pip install numpy pandas scikit-learn xgboost",
        }

    started = datetime.utcnow()
    ws_id = workspace_id

    report: Dict[str, Any] = {
        "status": "success",
        "trained_at": started.isoformat(),
        "delay_report": None,
        "quality_report": None,
    }

    # -------------------------------------------------------
    # 1. DELAY MODEL
    # -------------------------------------------------------
    delay_df = _extract_delivery_features(db, workspace_id=ws_id)
    if len(delay_df) < _MIN_DELIVERY_ROWS:
        report["delay_report"] = {
            "status": "skipped",
            "reason": f"Insufficient data — {len(delay_df)} delivery rows "
                      f"(minimum {_MIN_DELIVERY_ROWS} required)",
            "rows_available": len(delay_df),
        }
    else:
        feature_cols = _get_delay_feature_cols(delay_df)
        X = delay_df[feature_cols].astype(float)
        y = delay_df["is_late"].astype(int)

        # Class balance
        class_counts = y.value_counts().to_dict()
        class_balance = {str(k): int(v) for k, v in class_counts.items()}

        # Train / test split
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42, stratify=y if y.nunique() > 1 else None
        )

        delay_model = _select_classifier("delay")
        delay_model.fit(X_train, y_train)

        metrics = _evaluate_model(delay_model, X_test, y_test)
        importances = _get_feature_importances(delay_model, feature_cols)

        # Save
        _save_model(
            {"model": delay_model, "feature_cols": feature_cols},
            _DELAY_MODEL_FILE, ws_id,
        )

        report["delay_report"] = {
            "status": "trained",
            "rows_used": len(delay_df),
            "train_size": len(X_train),
            "test_size": len(X_test),
            "class_balance": class_balance,
            "metrics": metrics,
            "feature_importances": importances[:15],
            "model_type": type(delay_model).__name__,
        }

    # -------------------------------------------------------
    # 2. QUALITY MODEL
    # -------------------------------------------------------
    quality_df = _extract_quality_features(db, workspace_id=ws_id)
    if len(quality_df) < _MIN_DEFECT_ROWS:
        report["quality_report"] = {
            "status": "skipped",
            "reason": f"Insufficient data — {len(quality_df)} defect rows "
                      f"(minimum {_MIN_DEFECT_ROWS} required)",
            "rows_available": len(quality_df),
        }
    else:
        feature_cols = _get_quality_feature_cols(quality_df)
        X = quality_df[feature_cols].astype(float)
        y = quality_df["high_risk"].astype(int)

        class_counts = y.value_counts().to_dict()
        class_balance = {str(k): int(v) for k, v in class_counts.items()}

        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42, stratify=y if y.nunique() > 1 else None
        )

        quality_model = _select_classifier("quality")
        quality_model.fit(X_train, y_train)

        metrics = _evaluate_model(quality_model, X_test, y_test)
        importances = _get_feature_importances(quality_model, feature_cols)

        _save_model(
            {"model": quality_model, "feature_cols": feature_cols},
            _QUALITY_MODEL_FILE, ws_id,
        )

        report["quality_report"] = {
            "status": "trained",
            "rows_used": len(quality_df),
            "train_size": len(X_train),
            "test_size": len(X_test),
            "class_balance": class_balance,
            "metrics": metrics,
            "feature_importances": importances[:15],
            "model_type": type(quality_model).__name__,
        }

    # ---- Save metadata ----
    elapsed = (datetime.utcnow() - started).total_seconds()
    meta: Dict[str, Any] = {
        "trained_at": started.isoformat(),
        "elapsed_seconds": round(elapsed, 2),
        "workspace_id": str(ws_id) if ws_id else None,
        "delay_model_status": report["delay_report"]["status"] if report["delay_report"] else "missing",
        "quality_model_status": report["quality_report"]["status"] if report["quality_report"] else "missing",
    }
    _save_meta(meta, ws_id)

    report["elapsed_seconds"] = round(elapsed, 2)
    return report


# ============================================
# SINGLE-SUPPLIER PREDICTION
# ============================================

def predict_supplier_risk(
    db: Session,
    supplier_id: uuid.UUID,
    workspace_id: Optional[uuid.UUID] = None,
) -> Dict[str, Any]:
    """
    Predict delay & quality risk for a single supplier.

    Returns
    -------
    {
      supplier_id, supplier_name,
      delay_risk (float 0-1), quality_risk (float 0-1),
      risk_factors (list), explanation (dict),
      models_available (dict)
    }
    """
    if not _ML_AVAILABLE:
        return {
            "status": "error",
            "message": "ML libraries not installed.",
        }

    # Verify supplier exists
    supplier = db.query(Supplier).filter(Supplier.id == supplier_id).first()
    if not supplier:
        return {"status": "error", "message": f"Supplier {supplier_id} not found."}

    ws_id = workspace_id
    result: Dict[str, Any] = {
        "status": "success",
        "supplier_id": str(supplier_id),
        "supplier_name": supplier.name,
        "delay_risk": None,
        "quality_risk": None,
        "risk_factors": [],
        "explanation": {},
        "models_available": {"delay": False, "quality": False},
    }

    # ---- Delay prediction ----
    delay_bundle = _load_model(_DELAY_MODEL_FILE, ws_id)
    if delay_bundle is not None:
        result["models_available"]["delay"] = True
        delay_model = delay_bundle["model"]
        delay_feature_cols = delay_bundle["feature_cols"]

        delay_df = _extract_delivery_features(db, workspace_id=ws_id, supplier_id=supplier_id)
        if not delay_df.empty:
            # Use the latest record's features (or aggregate)
            latest = delay_df.iloc[-1:]
            avail_cols = [c for c in delay_feature_cols if c in latest.columns]
            missing_cols = [c for c in delay_feature_cols if c not in latest.columns]

            X_pred = latest.reindex(columns=delay_feature_cols, fill_value=0).astype(float)
            try:
                proba = delay_model.predict_proba(X_pred)[0]
                delay_risk = float(proba[1]) if len(proba) > 1 else float(proba[0])
                result["delay_risk"] = round(delay_risk, 4)

                # Feature contributions
                importances = _get_feature_importances(delay_model, delay_feature_cols)
                for feat in importances[:5]:
                    col = feat["feature"]
                    if col in X_pred.columns:
                        val = float(X_pred[col].iloc[0])
                        if val != 0 and feat["importance"] > 0.01:
                            result["risk_factors"].append({
                                "factor": col,
                                "value": round(val, 4),
                                "importance": feat["importance"],
                                "direction": "delay",
                            })
            except Exception as exc:
                logger.warning("Delay prediction failed for %s: %s", supplier_id, exc)
                result["explanation"]["delay_error"] = str(exc)
    else:
        result["explanation"]["delay"] = "Delay model not trained yet. Call POST /api/predictions/train first."

    # ---- Quality prediction ----
    quality_bundle = _load_model(_QUALITY_MODEL_FILE, ws_id)
    if quality_bundle is not None:
        result["models_available"]["quality"] = True
        quality_model = quality_bundle["model"]
        quality_feature_cols = quality_bundle["feature_cols"]

        quality_df = _extract_quality_features(db, workspace_id=ws_id, supplier_id=supplier_id)
        if not quality_df.empty:
            latest = quality_df.iloc[-1:]
            X_pred = latest.reindex(columns=quality_feature_cols, fill_value=0).astype(float)
            try:
                proba = quality_model.predict_proba(X_pred)[0]
                quality_risk = float(proba[1]) if len(proba) > 1 else float(proba[0])
                result["quality_risk"] = round(quality_risk, 4)

                importances = _get_feature_importances(quality_model, quality_feature_cols)
                for feat in importances[:5]:
                    col = feat["feature"]
                    if col in X_pred.columns:
                        val = float(X_pred[col].iloc[0])
                        if val != 0 and feat["importance"] > 0.01:
                            result["risk_factors"].append({
                                "factor": col,
                                "value": round(val, 4),
                                "importance": feat["importance"],
                                "direction": "quality",
                            })
            except Exception as exc:
                logger.warning("Quality prediction failed for %s: %s", supplier_id, exc)
                result["explanation"]["quality_error"] = str(exc)
    else:
        result["explanation"]["quality"] = "Quality model not trained yet. Call POST /api/predictions/train first."

    # ---- SHAP explanation (if available) ----
    if _SHAP_AVAILABLE and delay_bundle is not None:
        try:
            delay_df = _extract_delivery_features(db, workspace_id=ws_id, supplier_id=supplier_id)
            if not delay_df.empty:
                delay_feature_cols = delay_bundle["feature_cols"]
                X_explain = delay_df.reindex(columns=delay_feature_cols, fill_value=0).astype(float).iloc[-1:]
                explainer = shap.TreeExplainer(delay_bundle["model"])
                shap_values = explainer.shap_values(X_explain)
                if isinstance(shap_values, list):
                    shap_values = shap_values[1]
                shap_dict = {
                    col: round(float(val), 4)
                    for col, val in zip(delay_feature_cols, shap_values[0])
                    if abs(val) > 0.001
                }
                result["explanation"]["shap_delay"] = dict(
                    sorted(shap_dict.items(), key=lambda x: -abs(x[1]))[:10]
                )
        except Exception as exc:
            logger.debug("SHAP explanation skipped: %s", exc)

    return result


# ============================================
# BATCH PREDICTION
# ============================================

def predict_all_suppliers(
    db: Session,
    workspace_id: Optional[uuid.UUID] = None,
) -> Dict[str, Any]:
    """
    Run risk predictions for every supplier in the database.

    Returns a list of per-supplier risk assessments sorted by combined risk
    (descending).
    """
    if not _ML_AVAILABLE:
        return {"status": "error", "message": "ML libraries not installed."}

    suppliers = db.query(Supplier).order_by(Supplier.name).all()
    if not suppliers:
        return {
            "status": "success",
            "total": 0,
            "predictions": [],
            "message": "No suppliers found.",
        }

    predictions: List[Dict[str, Any]] = []
    errors: List[str] = []

    for sup in suppliers:
        try:
            pred = predict_supplier_risk(db, sup.id, workspace_id)
            delay_risk = pred.get("delay_risk") or 0.0
            quality_risk = pred.get("quality_risk") or 0.0
            combined = round((delay_risk * 0.5 + quality_risk * 0.5), 4)

            predictions.append({
                "supplier_id": str(sup.id),
                "supplier_name": sup.name,
                "delay_risk": pred.get("delay_risk"),
                "quality_risk": pred.get("quality_risk"),
                "combined_risk": combined,
                "risk_level": (
                    "critical" if combined > 0.7
                    else "high" if combined > 0.5
                    else "medium" if combined > 0.3
                    else "low"
                ),
                "risk_factors": pred.get("risk_factors", [])[:5],
                "models_available": pred.get("models_available", {}),
            })
        except Exception as exc:
            logger.warning("Prediction failed for supplier %s: %s", sup.id, exc)
            errors.append(f"{sup.name}: {exc}")

    # Sort by combined risk descending
    predictions.sort(key=lambda p: p.get("combined_risk", 0), reverse=True)

    return {
        "status": "success",
        "total": len(predictions),
        "predictions": predictions,
        "errors": errors if errors else None,
    }


# ============================================
# MODEL INFO
# ============================================

def get_model_info(
    workspace_id: Optional[uuid.UUID] = None,
) -> Dict[str, Any]:
    """
    Return information about the currently trained models.

    Includes: training timestamp, model types, file sizes, metadata.
    """
    ws_id = workspace_id
    target_dir = _MODELS_DIR
    if ws_id:
        target_dir = target_dir / str(ws_id)

    info: Dict[str, Any] = {
        "ml_available": _ML_AVAILABLE,
        "xgboost_available": _XGBOOST_AVAILABLE,
        "shap_available": _SHAP_AVAILABLE,
        "joblib_available": _JOBLIB_AVAILABLE,
        "models_directory": str(target_dir),
        "delay_model": {"exists": False},
        "quality_model": {"exists": False},
        "last_training": None,
    }

    # Delay model file
    delay_path = target_dir / _DELAY_MODEL_FILE
    if delay_path.exists():
        info["delay_model"] = {
            "exists": True,
            "file": str(delay_path),
            "size_bytes": delay_path.stat().st_size,
            "modified_at": datetime.fromtimestamp(
                delay_path.stat().st_mtime
            ).isoformat(),
        }

    # Quality model file
    quality_path = target_dir / _QUALITY_MODEL_FILE
    if quality_path.exists():
        info["quality_model"] = {
            "exists": True,
            "file": str(quality_path),
            "size_bytes": quality_path.stat().st_size,
            "modified_at": datetime.fromtimestamp(
                quality_path.stat().st_mtime
            ).isoformat(),
        }

    # Training metadata
    meta = _load_meta(ws_id)
    if meta:
        info["last_training"] = meta

    return info


# ============================================
# DATA SUFFICIENCY CHECK
# ============================================

def check_data_sufficiency(
    db: Session,
    workspace_id: Optional[uuid.UUID] = None,
) -> Dict[str, Any]:
    """
    Check whether the database has enough data to train meaningful models.

    Returns counts, minimums, and a boolean ``ready`` flag for each model.
    """
    ws_id = workspace_id

    # Count delivery records
    delivery_q = db.query(func.count(DeliveryRecord.id))
    if ws_id:
        delivery_q = delivery_q.filter(DeliveryRecord.workspace_id == ws_id)
    delivery_count: int = delivery_q.scalar() or 0

    # Count defect incidents
    defect_q = db.query(func.count(DefectIncident.id))
    if ws_id:
        defect_q = defect_q.filter(DefectIncident.workspace_id == ws_id)
    defect_count: int = defect_q.scalar() or 0

    # Count suppliers
    supplier_count: int = db.query(func.count(Supplier.id)).scalar() or 0

    # Unique suppliers with deliveries
    suppliers_with_deliveries_q = db.query(
        func.count(func.distinct(DeliveryRecord.supplier_id))
    )
    if ws_id:
        suppliers_with_deliveries_q = suppliers_with_deliveries_q.filter(
            DeliveryRecord.workspace_id == ws_id
        )
    suppliers_with_deliveries: int = suppliers_with_deliveries_q.scalar() or 0

    delay_ready = delivery_count >= _MIN_DELIVERY_ROWS
    quality_ready = defect_count >= _MIN_DEFECT_ROWS

    return {
        "status": "success",
        "overall_ready": delay_ready or quality_ready,
        "delay_model": {
            "ready": delay_ready,
            "rows_available": delivery_count,
            "rows_required": _MIN_DELIVERY_ROWS,
            "rows_needed": max(0, _MIN_DELIVERY_ROWS - delivery_count),
        },
        "quality_model": {
            "ready": quality_ready,
            "rows_available": defect_count,
            "rows_required": _MIN_DEFECT_ROWS,
            "rows_needed": max(0, _MIN_DEFECT_ROWS - defect_count),
        },
        "context": {
            "total_suppliers": supplier_count,
            "suppliers_with_deliveries": suppliers_with_deliveries,
            "total_delivery_records": delivery_count,
            "total_defect_incidents": defect_count,
        },
        "ml_libraries_installed": _ML_AVAILABLE,
    }
