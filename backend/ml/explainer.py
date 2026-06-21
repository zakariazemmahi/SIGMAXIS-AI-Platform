# backend/ml/explainer.py
"""
SIGMAXIS Platform — SHAP-Based Model Explainability

Provides human-readable explanations of individual predictions
(local explanations) and overall model behaviour (global feature
importance).

Falls back gracefully to ``model.feature_importances_`` when
``shap`` is not installed.

Usage
-----
>>> from backend.ml.explainer import explain_prediction, explain_global
>>> result = explain_prediction(model, X_single, feature_names)
>>> print(result["top_factors"])
>>> global_imp = explain_global(model, X_all, feature_names)
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

# ---- Optional SHAP import ----
try:
    import shap

    _SHAP_AVAILABLE = True
    logger.debug("shap %s loaded successfully", shap.__version__)
except ImportError:  # pragma: no cover
    _SHAP_AVAILABLE = False
    logger.info("shap not installed — using feature_importances_ fallback.")


# ============================================================
# Internal helpers
# ============================================================

def _get_underlying_model(model_or_wrapper: Any) -> Any:
    """
    Unwrap a ``DelayPredictor`` / ``QualityPredictor`` wrapper to get the
    raw scikit-learn (or XGBoost) estimator.
    """
    if hasattr(model_or_wrapper, "model"):
        return model_or_wrapper.model
    return model_or_wrapper


def _resolve_feature_names(
    model_or_wrapper: Any,
    feature_names: Optional[List[str]],
    n_features: int,
) -> List[str]:
    """Determine feature names from wrapper metadata, explicit argument, or generate generic names."""
    if feature_names is not None:
        return list(feature_names)
    if hasattr(model_or_wrapper, "feature_names") and model_or_wrapper.feature_names:
        return model_or_wrapper.feature_names
    return [f"feature_{i}" for i in range(n_features)]


def _ensure_2d(X: Union[pd.DataFrame, np.ndarray]) -> np.ndarray:
    """Guarantee a 2-D numpy array."""
    arr = np.asarray(X, dtype=np.float64)
    if arr.ndim == 1:
        arr = arr.reshape(1, -1)
    return arr


def _fallback_importances(
    raw_model: Any,
    X: np.ndarray,
    feature_names: List[str],
) -> Dict[str, Any]:
    """
    Produce a simplified explanation using the model's built-in
    ``feature_importances_`` attribute (available on RF, XGBoost, etc.).
    """
    if not hasattr(raw_model, "feature_importances_"):
        logger.warning("Model has no feature_importances_ — returning empty explanation.")
        return {
            "shap_values": {},
            "top_factors": [],
            "base_value": None,
            "method": "none",
        }

    importances = raw_model.feature_importances_
    imp_dict = {name: float(imp) for name, imp in zip(feature_names, importances)}

    # Sort by absolute importance (descending)
    sorted_factors: List[Tuple[str, float, str]] = sorted(
        [(name, float(imp), "positive") for name, imp in zip(feature_names, importances)],
        key=lambda t: abs(t[1]),
        reverse=True,
    )

    return {
        "shap_values": imp_dict,
        "top_factors": sorted_factors,
        "base_value": None,
        "method": "feature_importances",
    }


# ============================================================
# Public API — Local Explanation
# ============================================================

def explain_prediction(
    model: Any,
    X: Union[pd.DataFrame, np.ndarray],
    feature_names: Optional[List[str]] = None,
    *,
    max_factors: int = 10,
) -> Dict[str, Any]:
    """
    Explain a **single prediction** (or a small batch) using SHAP values.

    Parameters
    ----------
    model
        A trained predictor.  May be a raw scikit-learn / XGBoost model
        **or** a ``DelayPredictor`` / ``QualityPredictor`` wrapper.
    X : array-like
        Feature matrix — one or more samples.  If 1-D, reshaped to (1, n).
    feature_names : list[str], optional
        Human-readable feature names.  Auto-detected from wrapper if omitted.
    max_factors : int
        Maximum number of factors to include in ``top_factors``.

    Returns
    -------
    dict
        ``shap_values``   — ``{feature: shap_value}`` for each feature.
        ``top_factors``    — sorted list of ``(feature, importance, direction)``
                             where *direction* is ``"positive"`` or ``"negative"``.
        ``base_value``     — model baseline expectation (E[f(x)]).
        ``method``         — ``"shap"`` or ``"feature_importances"`` (fallback).
    """
    raw_model = _get_underlying_model(model)
    X_arr = _ensure_2d(X)
    names = _resolve_feature_names(model, feature_names, X_arr.shape[1])

    if not _SHAP_AVAILABLE:
        logger.info("SHAP not available — using feature_importances_ fallback")
        return _fallback_importances(raw_model, X_arr, names)

    try:
        # Choose the right SHAP explainer based on model type
        try:
            from xgboost import XGBClassifier as _XGB
            is_tree = isinstance(raw_model, _XGB)
        except ImportError:
            is_tree = False

        from sklearn.ensemble import (
            RandomForestClassifier,
            GradientBoostingClassifier,
        )

        if is_tree or isinstance(raw_model, (RandomForestClassifier, GradientBoostingClassifier)):
            explainer = shap.TreeExplainer(raw_model)
        else:
            # Generic kernel-based explainer (slower, but works for anything)
            background = shap.sample(X_arr, min(100, len(X_arr)))
            explainer = shap.KernelExplainer(raw_model.predict_proba, background)

        shap_values_raw = explainer.shap_values(X_arr)

        # For binary classification TreeExplainer returns a list of two arrays
        if isinstance(shap_values_raw, list):
            # Use the positive-class SHAP values (index 1)
            sv = shap_values_raw[1] if len(shap_values_raw) > 1 else shap_values_raw[0]
        else:
            sv = shap_values_raw

        # Average across samples if multiple rows
        if sv.ndim == 2 and sv.shape[0] > 1:
            sv_mean = sv.mean(axis=0)
        else:
            sv_mean = sv.flatten()

        # Build output dict
        shap_dict = {name: float(val) for name, val in zip(names, sv_mean)}

        sorted_factors: List[Tuple[str, float, str]] = sorted(
            [
                (name, abs(float(val)), "positive" if float(val) >= 0 else "negative")
                for name, val in zip(names, sv_mean)
            ],
            key=lambda t: t[1],
            reverse=True,
        )[:max_factors]

        # Resolve base value
        base_val = explainer.expected_value
        if isinstance(base_val, (list, np.ndarray)):
            base_val = float(base_val[1]) if len(base_val) > 1 else float(base_val[0])
        else:
            base_val = float(base_val)

        return {
            "shap_values": shap_dict,
            "top_factors": sorted_factors,
            "base_value": base_val,
            "method": "shap",
        }

    except Exception as exc:
        logger.warning("SHAP explanation failed (%s) — falling back to feature_importances_", exc)
        return _fallback_importances(raw_model, X_arr, names)


# ============================================================
# Public API — Global Explanation
# ============================================================

def explain_global(
    model: Any,
    X: Union[pd.DataFrame, np.ndarray],
    feature_names: Optional[List[str]] = None,
    *,
    max_features: int = 20,
) -> Dict[str, Any]:
    """
    Compute **global** feature importance for the model.

    Parameters
    ----------
    model
        Trained predictor (wrapper or raw model).
    X : array-like
        Representative dataset for background context.
    feature_names : list[str], optional
        Human-readable feature names.
    max_features : int
        Maximum number of top features to return in the ranking.

    Returns
    -------
    dict
        ``feature_importance`` — ``{feature: importance}`` for all features.
        ``top_features``       — sorted list of ``(feature, importance)``,
                                  truncated to ``max_features``.
        ``method``             — ``"shap"`` or ``"feature_importances"``.
    """
    raw_model = _get_underlying_model(model)
    X_arr = _ensure_2d(X)
    names = _resolve_feature_names(model, feature_names, X_arr.shape[1])

    if not _SHAP_AVAILABLE:
        logger.info("SHAP not available — using feature_importances_ for global explanation")
        result = _fallback_importances(raw_model, X_arr, names)
        return {
            "feature_importance": result["shap_values"],
            "top_features": [(f, imp) for f, imp, _ in result["top_factors"][:max_features]],
            "method": result["method"],
        }

    try:
        # Attempt TreeExplainer first
        try:
            from xgboost import XGBClassifier as _XGB
            is_tree = isinstance(raw_model, _XGB)
        except ImportError:
            is_tree = False

        from sklearn.ensemble import (
            RandomForestClassifier,
            GradientBoostingClassifier,
        )

        if is_tree or isinstance(raw_model, (RandomForestClassifier, GradientBoostingClassifier)):
            explainer = shap.TreeExplainer(raw_model)
        else:
            background = shap.sample(X_arr, min(100, len(X_arr)))
            explainer = shap.KernelExplainer(raw_model.predict_proba, background)

        # Limit to a reasonable sample for global explanation
        sample_size = min(500, len(X_arr))
        X_sample = X_arr[:sample_size]
        shap_values_raw = explainer.shap_values(X_sample)

        # For binary classification, use positive-class SHAP values
        if isinstance(shap_values_raw, list):
            sv = shap_values_raw[1] if len(shap_values_raw) > 1 else shap_values_raw[0]
        else:
            sv = shap_values_raw

        # Mean absolute SHAP value per feature → global importance
        global_imp = np.abs(sv).mean(axis=0)
        imp_dict = {name: float(val) for name, val in zip(names, global_imp)}

        sorted_features: List[Tuple[str, float]] = sorted(
            imp_dict.items(), key=lambda t: t[1], reverse=True,
        )[:max_features]

        return {
            "feature_importance": imp_dict,
            "top_features": sorted_features,
            "method": "shap",
        }

    except Exception as exc:
        logger.warning("SHAP global explanation failed (%s) — falling back", exc)
        result = _fallback_importances(raw_model, X_arr, names)
        return {
            "feature_importance": result["shap_values"],
            "top_features": [(f, imp) for f, imp, _ in result["top_factors"][:max_features]],
            "method": result["method"],
        }
