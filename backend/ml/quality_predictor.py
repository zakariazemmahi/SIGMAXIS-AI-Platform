# backend/ml/quality_predictor.py
"""
SIGMAXIS Platform — Quality Defect Prediction Model

Binary classifier that predicts whether a future period will
experience a quality defect (``had_defect = 1``).

The architecture mirrors :class:`DelayPredictor` for consistency:
same ``train / predict / predict_proba / save / load`` interface,
same RF / XGBoost option, same persistence format.

Usage
-----
>>> from backend.ml.quality_predictor import QualityPredictor
>>> model = QualityPredictor(algorithm="random_forest")
>>> model.train(X_train, y_train)
>>> predictions = model.predict(X_test)
>>> probabilities = model.predict_proba(X_test)
>>> model.save("models/quality_v1.joblib")
>>> loaded = QualityPredictor.load("models/quality_v1.joblib")
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Union

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import cross_val_score
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)

logger = logging.getLogger(__name__)

# Try importing XGBoost — it's optional
try:
    from xgboost import XGBClassifier

    _XGBOOST_AVAILABLE = True
except ImportError:  # pragma: no cover
    _XGBOOST_AVAILABLE = False
    logger.info("xgboost not installed — XGBClassifier will not be available.")


# ============================================================
# Default hyper-parameters
# ============================================================

_RF_DEFAULTS: Dict[str, Any] = {
    "n_estimators": 200,
    "max_depth": 10,
    "min_samples_split": 5,
    "min_samples_leaf": 3,
    "class_weight": "balanced",
    "random_state": 42,
    "n_jobs": -1,
}

_XGB_DEFAULTS: Dict[str, Any] = {
    "n_estimators": 200,
    "max_depth": 6,
    "learning_rate": 0.1,
    "subsample": 0.8,
    "colsample_bytree": 0.8,
    "scale_pos_weight": 1,  # overridden at train time
    "eval_metric": "logloss",
    "use_label_encoder": False,
    "random_state": 42,
    "n_jobs": -1,
}


# ============================================================
# QualityPredictor
# ============================================================

class QualityPredictor:
    """
    Binary classifier for quality defect prediction.

    Parameters
    ----------
    algorithm : ``"random_forest"`` | ``"xgboost"``
        Which base learner to use.  Defaults to ``"random_forest"``.
        If ``"xgboost"`` is requested but the package is not installed,
        falls back to Random Forest with a warning.
    params : dict, optional
        Override default hyper-parameters for the chosen algorithm.
    """

    def __init__(
        self,
        algorithm: Literal["random_forest", "xgboost"] = "random_forest",
        params: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.algorithm = algorithm
        self._feature_names: Optional[List[str]] = None
        self._is_trained: bool = False
        self._train_metrics: Dict[str, float] = {}

        # Build the underlying estimator
        if algorithm == "xgboost" and _XGBOOST_AVAILABLE:
            merged = {**_XGB_DEFAULTS, **(params or {})}
            self.model = XGBClassifier(**merged)
            logger.info("QualityPredictor initialised with XGBClassifier")
        else:
            if algorithm == "xgboost" and not _XGBOOST_AVAILABLE:
                logger.warning(
                    "xgboost requested but not installed — falling back to RandomForest"
                )
                self.algorithm = "random_forest"
            merged = {**_RF_DEFAULTS, **(params or {})}
            self.model = RandomForestClassifier(**merged)
            logger.info("QualityPredictor initialised with RandomForestClassifier")

    # ----------------------------------------------------------------
    # Training
    # ----------------------------------------------------------------

    def train(
        self,
        X: Union[pd.DataFrame, np.ndarray],
        y: Union[pd.Series, np.ndarray],
        *,
        cv_folds: int = 5,
    ) -> Dict[str, float]:
        """
        Fit the model on ``(X, y)`` and return cross-validated metrics.

        Parameters
        ----------
        X : array-like of shape (n_samples, n_features)
        y : array-like of shape (n_samples,)  — binary (0/1)
        cv_folds : int
            Number of stratified CV folds for evaluation.

        Returns
        -------
        dict
            Keys: ``accuracy``, ``precision``, ``recall``, ``f1``,
            ``roc_auc``, ``cv_accuracy_mean``, ``cv_accuracy_std``.
        """
        if isinstance(X, pd.DataFrame):
            self._feature_names = list(X.columns)

        X_arr = np.asarray(X, dtype=np.float64)
        y_arr = np.asarray(y, dtype=np.int64)

        # Handle class imbalance for XGBoost
        if self.algorithm == "xgboost" and hasattr(self.model, "scale_pos_weight"):
            n_pos = int(y_arr.sum())
            n_neg = len(y_arr) - n_pos
            if n_pos > 0:
                self.model.set_params(scale_pos_weight=n_neg / n_pos)

        # Cross-validation (skip if too few samples)
        if len(X_arr) >= cv_folds * 2:
            cv_scores = cross_val_score(
                self.model, X_arr, y_arr, cv=cv_folds, scoring="accuracy",
            )
            cv_mean = float(cv_scores.mean())
            cv_std = float(cv_scores.std())
        else:
            cv_mean = 0.0
            cv_std = 0.0
            logger.warning(
                "Too few samples (%d) for %d-fold CV — skipping", len(X_arr), cv_folds,
            )

        # Final fit on full data
        self.model.fit(X_arr, y_arr)
        self._is_trained = True

        # In-sample metrics
        y_pred = self.model.predict(X_arr)
        y_proba = self.model.predict_proba(X_arr)[:, 1]

        self._train_metrics = {
            "accuracy": float(accuracy_score(y_arr, y_pred)),
            "precision": float(precision_score(y_arr, y_pred, zero_division=0)),
            "recall": float(recall_score(y_arr, y_pred, zero_division=0)),
            "f1": float(f1_score(y_arr, y_pred, zero_division=0)),
            "roc_auc": float(roc_auc_score(y_arr, y_proba)) if len(set(y_arr)) > 1 else 0.0,
            "cv_accuracy_mean": cv_mean,
            "cv_accuracy_std": cv_std,
            "n_samples": len(y_arr),
            "n_features": X_arr.shape[1],
            "positive_rate": float(y_arr.mean()),
        }

        logger.info(
            "QualityPredictor trained — CV accuracy: %.3f ± %.3f, F1: %.3f",
            cv_mean, cv_std, self._train_metrics["f1"],
        )
        return self._train_metrics

    # ----------------------------------------------------------------
    # Prediction
    # ----------------------------------------------------------------

    def predict(self, X: Union[pd.DataFrame, np.ndarray]) -> np.ndarray:
        """
        Return binary predictions: 1 = will have defect, 0 = no defect.

        Raises
        ------
        RuntimeError
            If the model has not been trained or loaded.
        """
        self._check_trained()
        X_arr = np.asarray(X, dtype=np.float64)
        return self.model.predict(X_arr)

    def predict_proba(self, X: Union[pd.DataFrame, np.ndarray]) -> np.ndarray:
        """
        Return probability estimates ``[P(no_defect), P(defect)]`` per sample.

        The second column (``[:, 1]``) is the *confidence score* that the
        period will experience a defect.
        """
        self._check_trained()
        X_arr = np.asarray(X, dtype=np.float64)
        return self.model.predict_proba(X_arr)

    # ----------------------------------------------------------------
    # Persistence
    # ----------------------------------------------------------------

    def save(self, path: Union[str, Path]) -> Path:
        """
        Serialise the predictor (model + metadata) to disk via ``joblib``.

        Returns the resolved path that was written.
        """
        self._check_trained()
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)

        payload = {
            "model": self.model,
            "algorithm": self.algorithm,
            "feature_names": self._feature_names,
            "train_metrics": self._train_metrics,
        }
        joblib.dump(payload, path)
        logger.info("QualityPredictor saved to %s", path)
        return path

    @classmethod
    def load(cls, path: Union[str, Path]) -> "QualityPredictor":
        """
        Deserialise a saved predictor.

        Returns a fully initialised ``QualityPredictor`` instance.
        """
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"Model file not found: {path}")

        payload = joblib.load(path)

        instance = cls.__new__(cls)
        instance.model = payload["model"]
        instance.algorithm = payload.get("algorithm", "random_forest")
        instance._feature_names = payload.get("feature_names")
        instance._train_metrics = payload.get("train_metrics", {})
        instance._is_trained = True

        logger.info("QualityPredictor loaded from %s", path)
        return instance

    # ----------------------------------------------------------------
    # Utilities
    # ----------------------------------------------------------------

    @property
    def feature_names(self) -> Optional[List[str]]:
        """Feature names seen during training (if a DataFrame was provided)."""
        return self._feature_names

    @property
    def train_metrics(self) -> Dict[str, float]:
        """Metrics computed during the last call to :meth:`train`."""
        return self._train_metrics

    @property
    def is_trained(self) -> bool:
        """Whether the model has been trained or loaded."""
        return self._is_trained

    def _check_trained(self) -> None:
        if not self._is_trained:
            raise RuntimeError(
                "QualityPredictor has not been trained — call train() or load() first."
            )

    def __repr__(self) -> str:
        status = "trained" if self._is_trained else "untrained"
        return f"<QualityPredictor(algorithm='{self.algorithm}', {status})>"
