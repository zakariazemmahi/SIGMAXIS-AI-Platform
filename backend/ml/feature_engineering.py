# backend/ml/feature_engineering.py
"""
SIGMAXIS Platform — Feature Engineering for Predictive Models

Extracts rolling statistics, seasonal indicators, trend signals, and
cause-category frequencies from delivery and defect records to feed
the delay / quality prediction models.

All functions accept a SQLAlchemy ``Session`` and return a pandas
``DataFrame`` (or a ``(X, y)`` tuple for ``prepare_training_data``).
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Optional, Tuple, List, Literal
from uuid import UUID

import numpy as np
import pandas as pd
from sqlalchemy import func
from sqlalchemy.orm import Session

# Dual-import pattern for flexible execution context
try:
    from backend.models import Supplier
    from backend.models_v2 import (
        DeliveryRecord, DefectIncident, CauseCategory,
        Component, DesignVersion,
    )
except ImportError:
    from models import Supplier
    from models_v2 import (
        DeliveryRecord, DefectIncident, CauseCategory,
        Component, DesignVersion,
    )

logger = logging.getLogger(__name__)

# ============================================================
# Constants
# ============================================================

_CAUSE_CATEGORIES: List[str] = [c.value for c in CauseCategory]
"""All possible cause-category values (used for one-hot encoding)."""


# ============================================================
# Internal helpers
# ============================================================

def _safe_ratio(numerator: float, denominator: float, default: float = 0.0) -> float:
    """Division that never raises ``ZeroDivisionError``."""
    return numerator / denominator if denominator else default


def _rolling_mean(series: pd.Series, window: int) -> pd.Series:
    """Expanding-then-rolling mean so early rows still get a value."""
    return series.rolling(window=window, min_periods=1).mean()


def _months_back(n: int) -> datetime:
    """Return a datetime *n* months before now (approximate)."""
    return datetime.utcnow() - timedelta(days=30 * n)


def _load_deliveries(
    db: Session,
    supplier_id: UUID,
    workspace_id: Optional[UUID] = None,
) -> pd.DataFrame:
    """Load delivery records for a supplier into a DataFrame."""
    query = db.query(DeliveryRecord).filter(
        DeliveryRecord.supplier_id == supplier_id,
    )
    if workspace_id is not None:
        query = query.filter(DeliveryRecord.workspace_id == workspace_id)
    query = query.order_by(DeliveryRecord.planned_date.asc())

    rows = query.all()
    if not rows:
        return pd.DataFrame()

    data = []
    for r in rows:
        data.append({
            "id": str(r.id),
            "supplier_id": str(r.supplier_id),
            "component_id": str(r.component_id) if r.component_id else None,
            "design_version_id": str(r.design_version_id) if r.design_version_id else None,
            "planned_date": r.planned_date,
            "actual_date": r.actual_date,
            "qty_planned": r.qty_planned or 0,
            "qty_delivered": r.qty_delivered or 0,
            "delay_days": r.delay_days or 0,
            "status": r.status,
            "cause_category": r.cause_category.value if r.cause_category else None,
            "period": r.period,
        })
    return pd.DataFrame(data)


def _load_defects(
    db: Session,
    supplier_id: UUID,
    workspace_id: Optional[UUID] = None,
) -> pd.DataFrame:
    """Load defect incidents for a supplier into a DataFrame."""
    query = db.query(DefectIncident).filter(
        DefectIncident.supplier_id == supplier_id,
    )
    if workspace_id is not None:
        query = query.filter(DefectIncident.workspace_id == workspace_id)
    query = query.order_by(DefectIncident.created_at.asc())

    rows = query.all()
    if not rows:
        return pd.DataFrame()

    data = []
    for r in rows:
        data.append({
            "id": str(r.id),
            "supplier_id": str(r.supplier_id),
            "component_id": str(r.component_id) if r.component_id else None,
            "severity": r.severity.value if r.severity else None,
            "qty_defective": r.qty_defective or 0,
            "qty_inspected": r.qty_inspected or 0,
            "ppm": r.ppm or 0.0,
            "cause_category": r.cause_category.value if r.cause_category else None,
            "is_recurrence": r.is_recurrence or False,
            "period": r.period,
            "created_at": r.created_at,
        })
    return pd.DataFrame(data)


# ============================================================
# Public API — Feature Extraction
# ============================================================

def extract_delivery_features(
    db: Session,
    supplier_id: UUID,
    workspace_id: Optional[UUID] = None,
) -> pd.DataFrame:
    """
    Build a feature matrix from delivery records for a single supplier.

    Returns a ``DataFrame`` with one row per delivery record containing:

    * **Rolling averages** (3 / 6 / 12-month windows) of ``delay_days``
      and ``qty_ratio`` (delivered / planned).
    * **Defect frequency** — cumulative defect count up to each delivery date.
    * **PPM trend** — rolling mean of PPM values.
    * **Seasonal indicators** — ``month`` (1–12) and ``quarter`` (1–4).
    * **Order volume trend** — rolling count of deliveries in the window.
    * **Days since last defect** — recency signal for quality events.
    * **Cause-category frequencies** — one column per ``CauseCategory``
      counting occurrences *up to* each delivery.
    * **Design version change indicator** — binary flag when the
      ``design_version_id`` differs from the previous delivery.
    """
    deliveries = _load_deliveries(db, supplier_id, workspace_id)
    if deliveries.empty:
        logger.info("No delivery records for supplier %s — returning empty DataFrame", supplier_id)
        return pd.DataFrame()

    defects = _load_defects(db, supplier_id, workspace_id)

    # ---- basic numeric columns ----
    deliveries["qty_ratio"] = deliveries.apply(
        lambda r: _safe_ratio(r["qty_delivered"], r["qty_planned"], 1.0), axis=1,
    )
    deliveries["is_late"] = (deliveries["delay_days"] > 0).astype(int)

    # ---- rolling averages ----
    for window in (3, 6, 12):
        deliveries[f"delay_avg_{window}m"] = _rolling_mean(deliveries["delay_days"], window)
        deliveries[f"qty_ratio_avg_{window}m"] = _rolling_mean(deliveries["qty_ratio"], window)

    # ---- seasonal indicators ----
    planned = pd.to_datetime(deliveries["planned_date"])
    deliveries["month"] = planned.dt.month
    deliveries["quarter"] = planned.dt.quarter

    # ---- order volume trend (cumulative count in rolling windows) ----
    deliveries["order_volume_3m"] = deliveries["delay_days"].rolling(3, min_periods=1).count()
    deliveries["order_volume_6m"] = deliveries["delay_days"].rolling(6, min_periods=1).count()

    # ---- defect-related features ----
    if not defects.empty:
        defects["created_at"] = pd.to_datetime(defects["created_at"])

        # cumulative defect count up to each delivery date
        cum_defects: List[int] = []
        ppm_means: List[float] = []
        days_since_last_defect: List[float] = []

        for _, row in deliveries.iterrows():
            cutoff = pd.Timestamp(row["planned_date"])
            prior = defects[defects["created_at"] <= cutoff]
            cum_defects.append(len(prior))
            ppm_means.append(prior["ppm"].mean() if not prior.empty else 0.0)
            if not prior.empty:
                last_dt = prior["created_at"].max()
                days_since_last_defect.append((cutoff - last_dt).days)
            else:
                days_since_last_defect.append(-1)  # sentinel: no defect yet

        deliveries["cum_defect_count"] = cum_defects
        deliveries["ppm_trend"] = ppm_means
        deliveries["days_since_last_defect"] = days_since_last_defect
    else:
        deliveries["cum_defect_count"] = 0
        deliveries["ppm_trend"] = 0.0
        deliveries["days_since_last_defect"] = -1

    # ---- cause-category frequencies (cumulative) ----
    for cat in _CAUSE_CATEGORIES:
        col = f"cause_freq_{cat}"
        deliveries[col] = (
            (deliveries["cause_category"] == cat)
            .cumsum()
            .astype(int)
        )

    # ---- design version change indicator ----
    deliveries["design_version_changed"] = (
        deliveries["design_version_id"] != deliveries["design_version_id"].shift(1)
    ).astype(int)
    # first row has no previous → set to 0
    deliveries.iloc[0, deliveries.columns.get_loc("design_version_changed")] = 0

    # ---- cleanup: drop raw columns not useful as features ----
    feature_cols = [
        c for c in deliveries.columns
        if c not in {
            "id", "supplier_id", "component_id", "design_version_id",
            "planned_date", "actual_date", "status", "cause_category",
            "period",
        }
    ]
    return deliveries[feature_cols].copy()


def extract_quality_features(
    db: Session,
    supplier_id: UUID,
    workspace_id: Optional[UUID] = None,
) -> pd.DataFrame:
    """
    Build a feature matrix oriented toward *defect prediction*.

    Returns a ``DataFrame`` with one row per **monthly period** containing:

    * Rolling PPM averages (3 / 6 / 12 months).
    * Defect counts and severity breakdowns.
    * Delivery-performance signals (avg delay, late-delivery rate).
    * Cause-category frequencies.
    * Seasonal indicators.
    * Design version change flag for the period.
    """
    deliveries = _load_deliveries(db, supplier_id, workspace_id)
    defects = _load_defects(db, supplier_id, workspace_id)

    if deliveries.empty and defects.empty:
        logger.info("No data for supplier %s — returning empty DataFrame", supplier_id)
        return pd.DataFrame()

    # Build a unified period index from both sources
    periods: set = set()
    if not deliveries.empty:
        periods.update(deliveries["period"].dropna().unique())
    if not defects.empty:
        periods.update(defects["period"].dropna().unique())

    if not periods:
        return pd.DataFrame()

    sorted_periods = sorted(periods)
    records: List[dict] = []

    for period in sorted_periods:
        row: dict = {"period": period}

        # -- delivery stats for the period --
        p_del = deliveries[deliveries["period"] == period] if not deliveries.empty else pd.DataFrame()
        row["delivery_count"] = len(p_del)
        row["avg_delay"] = p_del["delay_days"].mean() if not p_del.empty else 0.0
        row["late_rate"] = (
            (p_del["delay_days"] > 0).mean() if not p_del.empty else 0.0
        )
        row["avg_qty_ratio"] = (
            p_del.apply(
                lambda r: _safe_ratio(r["qty_delivered"], r["qty_planned"], 1.0), axis=1,
            ).mean()
            if not p_del.empty
            else 1.0
        )

        # -- defect stats for the period --
        p_def = defects[defects["period"] == period] if not defects.empty else pd.DataFrame()
        row["defect_count"] = len(p_def)
        row["total_qty_defective"] = int(p_def["qty_defective"].sum()) if not p_def.empty else 0
        row["avg_ppm"] = p_def["ppm"].mean() if not p_def.empty else 0.0
        row["recurrence_count"] = int(p_def["is_recurrence"].sum()) if not p_def.empty else 0

        # severity breakdown
        for sev in ("minor", "major", "critical"):
            row[f"severity_{sev}"] = int(
                (p_def["severity"] == sev).sum() if not p_def.empty else 0
            )

        # cause-category counts
        for cat in _CAUSE_CATEGORIES:
            combined_causes = pd.concat([
                p_del["cause_category"] if not p_del.empty else pd.Series(dtype=str),
                p_def["cause_category"] if not p_def.empty else pd.Series(dtype=str),
            ])
            row[f"cause_{cat}"] = int((combined_causes == cat).sum())

        # -- seasonal --
        try:
            dt = datetime.strptime(period, "%Y-%m")
            row["month"] = dt.month
            row["quarter"] = (dt.month - 1) // 3 + 1
        except (ValueError, TypeError):
            row["month"] = 0
            row["quarter"] = 0

        # -- design version change --
        row["design_version_changed"] = int(
            p_del["design_version_id"].nunique() > 1 if not p_del.empty else False
        )

        # -- target: had_defect --
        row["had_defect"] = int(len(p_def) > 0)

        records.append(row)

    result = pd.DataFrame(records)

    # Add rolling PPM features
    for window in (3, 6, 12):
        result[f"ppm_avg_{window}m"] = _rolling_mean(result["avg_ppm"], window)
        result[f"defect_count_avg_{window}m"] = _rolling_mean(
            result["defect_count"].astype(float), window,
        )

    return result


def prepare_training_data(
    db: Session,
    workspace_id: Optional[UUID] = None,
    target: Literal["delay", "defect"] = "delay",
) -> Tuple[pd.DataFrame, pd.Series]:
    """
    Aggregate features across **all suppliers** in a workspace and return
    a ``(X, y)`` tuple ready for scikit-learn.

    Parameters
    ----------
    db : Session
        Active SQLAlchemy session.
    workspace_id : UUID, optional
        Restrict to a specific workspace.
    target : ``"delay"`` | ``"defect"``
        Which prediction target to build:

        * ``"delay"``  → ``y = is_late`` (1 if delivery was late)
        * ``"defect"`` → ``y = had_defect`` (1 if period had a defect)

    Returns
    -------
    X : DataFrame
        Numeric feature matrix (NaNs filled with 0).
    y : Series
        Binary target vector.

    Raises
    ------
    ValueError
        If no data is available for the requested workspace / target.
    """
    # Fetch all suppliers (optionally scoped by workspace via delivery records)
    if workspace_id is not None:
        supplier_ids = (
            db.query(DeliveryRecord.supplier_id)
            .filter(DeliveryRecord.workspace_id == workspace_id)
            .distinct()
            .all()
        )
    else:
        supplier_ids = db.query(Supplier.id).all()

    supplier_ids = [sid[0] for sid in supplier_ids]

    if not supplier_ids:
        raise ValueError("No suppliers found — cannot prepare training data.")

    frames: List[pd.DataFrame] = []

    for sid in supplier_ids:
        try:
            if target == "delay":
                df = extract_delivery_features(db, sid, workspace_id)
            else:
                df = extract_quality_features(db, sid, workspace_id)

            if not df.empty:
                frames.append(df)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Feature extraction failed for supplier %s: %s", sid, exc)

    if not frames:
        raise ValueError(
            f"No feature data produced for target='{target}' — "
            "check that delivery/defect records exist."
        )

    combined = pd.concat(frames, ignore_index=True)

    # Determine target column
    if target == "delay":
        target_col = "is_late"
    else:
        target_col = "had_defect"

    if target_col not in combined.columns:
        raise ValueError(f"Target column '{target_col}' not found in extracted features.")

    y = combined[target_col].astype(int)
    X = combined.drop(columns=[target_col], errors="ignore")

    # Keep only numeric columns and fill NaNs
    X = X.select_dtypes(include=[np.number]).fillna(0)

    logger.info(
        "Training data ready: %d samples, %d features, target=%s (positive rate=%.1f%%)",
        len(X), X.shape[1], target, y.mean() * 100,
    )
    return X, y
