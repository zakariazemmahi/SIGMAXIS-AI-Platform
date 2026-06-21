# kpi_engine.py
"""
SIGMAXIS Platform — KPI Computation Engine (Step 3)

Comprehensive KPI computation service that calculates delivery, quality,
and composite KPIs from the database.  All functions accept an SQLAlchemy
``Session`` and optional filter parameters (supplier, workspace, date range).

KPI categories
--------------
Delivery  : OTD, average delay, max delay, late rate, early rate, volume
Quality   : PPM, defect rate, critical defect rate, recurrence rate, MTBD
Composite : supplier score (weighted), ABC class, risk score, trend

Public API
----------
- ``compute_supplier_kpis``     — all KPIs for one supplier
- ``compute_all_suppliers_kpis``— all KPIs for every supplier + ranking
- ``compute_kpi_trends``        — monthly time-series of KPIs
- ``classify_suppliers_abc``    — ABC classification for all suppliers
- ``compare_suppliers``         — side-by-side comparison matrix
- ``get_global_kpi_summary``    — platform-wide aggregated KPIs
"""

from __future__ import annotations

import uuid
import statistics
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import func, case, and_, or_, extract, desc, asc
from sqlalchemy.orm import Session

# Dual-import pattern for flexibility
try:
    from backend.models import Supplier
    from backend.models_v2 import DeliveryRecord, DefectIncident, SeverityLevel
except ImportError:
    from models import Supplier
    from models_v2 import DeliveryRecord, DefectIncident, SeverityLevel


# ============================================================
# CONSTANTS
# ============================================================

# Composite score weights
WEIGHT_OTD = 0.40
WEIGHT_QUALITY = 0.30
WEIGHT_VOLUME = 0.15
WEIGHT_TREND = 0.15

# ABC classification thresholds
ABC_A_THRESHOLD = 85
ABC_B_THRESHOLD = 60

# Trend lookback windows (months)
TREND_RECENT_MONTHS = 3
TREND_PREVIOUS_MONTHS = 3


# ============================================================
# INTERNAL HELPERS
# ============================================================

def _uuid(value: Any) -> Optional[uuid.UUID]:
    """Safely coerce *value* to ``uuid.UUID`` or return ``None``."""
    if value is None:
        return None
    if isinstance(value, uuid.UUID):
        return value
    try:
        return uuid.UUID(str(value))
    except (ValueError, AttributeError):
        return None


def _apply_filters(
    query,
    model,
    supplier_id: Optional[uuid.UUID] = None,
    workspace_id: Optional[uuid.UUID] = None,
    period_from: Optional[date] = None,
    period_to: Optional[date] = None,
):
    """Apply common filters (supplier, workspace, date range) to a query."""
    if supplier_id is not None:
        query = query.filter(model.supplier_id == supplier_id)
    if workspace_id is not None:
        query = query.filter(model.workspace_id == workspace_id)

    # Date-range filter — use planned_date for deliveries, created_at for defects
    date_col = getattr(model, "planned_date", None) or getattr(model, "created_at", None)
    if date_col is not None:
        if period_from is not None:
            query = query.filter(date_col >= period_from)
        if period_to is not None:
            query = query.filter(date_col <= period_to)

    return query


def _period_label(dt: date) -> str:
    """Return ``'YYYY-MM'`` string for a date."""
    return dt.strftime("%Y-%m")


def _safe_pct(numerator: float, denominator: float) -> float:
    """Return percentage, avoiding ZeroDivisionError."""
    if denominator == 0:
        return 0.0
    return round((numerator / denominator) * 100, 2)


def _safe_div(numerator: float, denominator: float, default: float = 0.0) -> float:
    """Safe division returning *default* on zero denominator."""
    if denominator == 0:
        return default
    return round(numerator / denominator, 2)


# ============================================================
# DELIVERY KPIs
# ============================================================

def _compute_delivery_kpis(
    db: Session,
    supplier_id: Optional[uuid.UUID] = None,
    workspace_id: Optional[uuid.UUID] = None,
    period_from: Optional[date] = None,
    period_to: Optional[date] = None,
) -> Dict[str, Any]:
    """
    Calculate delivery performance KPIs.

    Returns
    -------
    dict
        Keys: otd_rate, average_delay, max_delay, late_rate, early_rate,
        delivery_volume, total_deliveries, on_time_count, late_count,
        early_count.
    """
    base = db.query(DeliveryRecord).filter(DeliveryRecord.actual_date.isnot(None))
    base = _apply_filters(base, DeliveryRecord, supplier_id, workspace_id, period_from, period_to)
    records = base.all()

    total = len(records)
    if total == 0:
        return {
            "otd_rate": 0.0,
            "average_delay": 0.0,
            "max_delay": 0,
            "late_rate": 0.0,
            "early_rate": 0.0,
            "delivery_volume": 0,
            "total_deliveries": 0,
            "on_time_count": 0,
            "late_count": 0,
            "early_count": 0,
        }

    on_time = 0
    late = 0
    early = 0
    delays: List[int] = []
    volume = 0

    for rec in records:
        delay = (rec.actual_date - rec.planned_date).days if rec.actual_date and rec.planned_date else 0
        delays.append(delay)
        volume += rec.qty_delivered or 0

        if delay <= 0:
            on_time += 1
        if delay > 0:
            late += 1
        if delay < 0:
            early += 1

    avg_delay = round(statistics.mean(delays), 2) if delays else 0.0
    max_delay = max(delays) if delays else 0

    return {
        "otd_rate": _safe_pct(on_time, total),
        "average_delay": avg_delay,
        "max_delay": max_delay,
        "late_rate": _safe_pct(late, total),
        "early_rate": _safe_pct(early, total),
        "delivery_volume": volume,
        "total_deliveries": total,
        "on_time_count": on_time,
        "late_count": late,
        "early_count": early,
    }


# ============================================================
# QUALITY KPIs
# ============================================================

def _compute_quality_kpis(
    db: Session,
    supplier_id: Optional[uuid.UUID] = None,
    workspace_id: Optional[uuid.UUID] = None,
    period_from: Optional[date] = None,
    period_to: Optional[date] = None,
) -> Dict[str, Any]:
    """
    Calculate quality performance KPIs.

    Returns
    -------
    dict
        Keys: ppm, defect_rate, critical_defect_rate, recurrence_rate,
        mean_time_between_defects_days, total_defective, total_inspected,
        total_defect_incidents, critical_count, recurrence_count.
    """
    base = db.query(DefectIncident)
    base = _apply_filters(base, DefectIncident, supplier_id, workspace_id, period_from, period_to)
    defects = base.order_by(DefectIncident.created_at.asc()).all()

    total_incidents = len(defects)
    total_defective = sum(d.qty_defective or 0 for d in defects)
    total_inspected = sum(d.qty_inspected or 0 for d in defects)
    critical_count = sum(1 for d in defects if d.severity == SeverityLevel.critical)
    recurrence_count = sum(1 for d in defects if d.is_recurrence)

    # PPM
    ppm = round((total_defective / total_inspected) * 1_000_000, 2) if total_inspected > 0 else 0.0

    # Defect rate: % of deliveries that had at least one defect
    # Count distinct delivery_record_ids that have defects vs total deliveries
    delivery_base = db.query(func.count(DeliveryRecord.id)).filter(
        DeliveryRecord.actual_date.isnot(None)
    )
    delivery_base = _apply_filters(delivery_base, DeliveryRecord, supplier_id, workspace_id, period_from, period_to)
    total_deliveries = delivery_base.scalar() or 0

    defect_delivery_count = (
        db.query(func.count(func.distinct(DefectIncident.delivery_record_id)))
        .filter(DefectIncident.delivery_record_id.isnot(None))
    )
    defect_delivery_count = _apply_filters(
        defect_delivery_count, DefectIncident, supplier_id, workspace_id, period_from, period_to
    )
    deliveries_with_defects = defect_delivery_count.scalar() or 0

    defect_rate = _safe_pct(deliveries_with_defects, total_deliveries)

    # Critical defect rate
    critical_defect_rate = _safe_pct(critical_count, total_incidents)

    # Recurrence rate
    recurrence_rate = _safe_pct(recurrence_count, total_incidents)

    # Mean Time Between Defects (MTBD)
    mtbd = 0.0
    if len(defects) >= 2:
        dates = [d.created_at for d in defects if d.created_at is not None]
        dates.sort()
        if len(dates) >= 2:
            gaps = []
            for i in range(1, len(dates)):
                delta = (dates[i] - dates[i - 1]).days
                gaps.append(delta)
            mtbd = round(statistics.mean(gaps), 2) if gaps else 0.0

    return {
        "ppm": ppm,
        "defect_rate": defect_rate,
        "critical_defect_rate": critical_defect_rate,
        "recurrence_rate": recurrence_rate,
        "mean_time_between_defects_days": mtbd,
        "total_defective": total_defective,
        "total_inspected": total_inspected,
        "total_defect_incidents": total_incidents,
        "critical_count": critical_count,
        "recurrence_count": recurrence_count,
    }


# ============================================================
# TREND COMPUTATION
# ============================================================

def _compute_trend_label(
    db: Session,
    supplier_id: uuid.UUID,
    workspace_id: Optional[uuid.UUID] = None,
) -> str:
    """
    Determine trend direction by comparing the recent 3-month OTD
    against the previous 3-month OTD.

    Returns
    -------
    str
        One of ``'improving'``, ``'stable'``, ``'degrading'``.
    """
    today = date.today()
    recent_end = today
    recent_start = today - timedelta(days=TREND_RECENT_MONTHS * 30)
    prev_end = recent_start - timedelta(days=1)
    prev_start = prev_end - timedelta(days=TREND_PREVIOUS_MONTHS * 30)

    recent = _compute_delivery_kpis(db, supplier_id, workspace_id, recent_start, recent_end)
    previous = _compute_delivery_kpis(db, supplier_id, workspace_id, prev_start, prev_end)

    recent_otd = recent["otd_rate"]
    prev_otd = previous["otd_rate"]

    # If we have no historical data, call it stable
    if previous["total_deliveries"] == 0:
        return "stable"

    delta = recent_otd - prev_otd
    if delta > 3:
        return "improving"
    elif delta < -3:
        return "degrading"
    return "stable"


# ============================================================
# COMPOSITE / SCORING KPIs
# ============================================================

def _compute_composite_score(
    delivery_kpis: Dict[str, Any],
    quality_kpis: Dict[str, Any],
    trend_label: str,
) -> Dict[str, Any]:
    """
    Build weighted composite score and ABC classification.

    Weights
    -------
    OTD performance  : 40%
    Quality (PPM)    : 30%  — scaled so that 0 PPM = 100, ≥ 10 000 PPM = 0
    Volume consistency: 15% — based on qty_delivered / qty match ratio
    Trend bonus      : 15% — improving=100, stable=70, degrading=30

    Returns
    -------
    dict
        Keys: supplier_score, abc_class, risk_score, trend.
    """
    # OTD component (already 0-100)
    otd_score = delivery_kpis.get("otd_rate", 0.0)

    # Quality component — invert PPM to a 0-100 scale
    ppm = quality_kpis.get("ppm", 0.0)
    # Clamp PPM so that 10 000+ maps to score 0
    quality_score = max(0.0, 100.0 - (ppm / 100.0))
    quality_score = min(quality_score, 100.0)

    # Volume consistency — simplified: if we have deliveries, score = 75 base
    # Adjust by on_time ratio to keep it delivery-correlated
    if delivery_kpis.get("total_deliveries", 0) > 0:
        volume_score = min(100.0, 50.0 + (delivery_kpis["otd_rate"] / 2.0))
    else:
        volume_score = 0.0

    # Trend component
    trend_map = {"improving": 100.0, "stable": 70.0, "degrading": 30.0}
    trend_score = trend_map.get(trend_label, 70.0)

    # Weighted composite
    composite = (
        WEIGHT_OTD * otd_score
        + WEIGHT_QUALITY * quality_score
        + WEIGHT_VOLUME * volume_score
        + WEIGHT_TREND * trend_score
    )
    composite = round(min(100.0, max(0.0, composite)), 2)

    # ABC class
    if composite >= ABC_A_THRESHOLD:
        abc = "A"
    elif composite >= ABC_B_THRESHOLD:
        abc = "B"
    else:
        abc = "C"

    # Risk score — inverse of supplier score
    risk = round(100.0 - composite, 2)

    return {
        "supplier_score": composite,
        "abc_class": abc,
        "risk_score": risk,
        "trend": trend_label,
        "score_breakdown": {
            "otd_component": round(WEIGHT_OTD * otd_score, 2),
            "quality_component": round(WEIGHT_QUALITY * quality_score, 2),
            "volume_component": round(WEIGHT_VOLUME * volume_score, 2),
            "trend_component": round(WEIGHT_TREND * trend_score, 2),
        },
    }


# ============================================================
# PUBLIC API — compute_supplier_kpis
# ============================================================

def compute_supplier_kpis(
    db: Session,
    supplier_id: Any,
    workspace_id: Optional[Any] = None,
    period_from: Optional[date] = None,
    period_to: Optional[date] = None,
) -> Dict[str, Any]:
    """
    Compute **all** KPIs for a single supplier.

    Parameters
    ----------
    db : Session
        Active SQLAlchemy database session.
    supplier_id : UUID-like
        Supplier primary key.
    workspace_id : UUID-like, optional
        Restrict to a specific workspace.
    period_from / period_to : date, optional
        Date-range filter.

    Returns
    -------
    dict
        Full KPI payload including delivery, quality, composite sections
        and supplier metadata.
    """
    sid = _uuid(supplier_id)
    wid = _uuid(workspace_id)

    # Fetch supplier metadata
    supplier = db.query(Supplier).filter(Supplier.id == sid).first()
    supplier_name = supplier.name if supplier else "Unknown"

    # Compute sub-KPIs
    delivery = _compute_delivery_kpis(db, sid, wid, period_from, period_to)
    quality = _compute_quality_kpis(db, sid, wid, period_from, period_to)
    trend = _compute_trend_label(db, sid, wid)
    composite = _compute_composite_score(delivery, quality, trend)

    return {
        "supplier_id": str(sid),
        "supplier_name": supplier_name,
        "period": {
            "from": period_from.isoformat() if period_from else None,
            "to": period_to.isoformat() if period_to else None,
        },
        "delivery": delivery,
        "quality": quality,
        "composite": composite,
    }


# ============================================================
# PUBLIC API — compute_all_suppliers_kpis
# ============================================================

def compute_all_suppliers_kpis(
    db: Session,
    workspace_id: Optional[Any] = None,
    period_from: Optional[date] = None,
    period_to: Optional[date] = None,
) -> Dict[str, Any]:
    """
    Compute KPIs for **every** supplier that has at least one delivery
    record, ranked by composite supplier score (descending).

    Returns
    -------
    dict
        ``{"suppliers": [...], "count": int}`` where each element
        carries the full KPI payload plus ``rank``.
    """
    wid = _uuid(workspace_id)

    # Get all supplier IDs that have delivery data
    q = db.query(DeliveryRecord.supplier_id).distinct()
    if wid is not None:
        q = q.filter(DeliveryRecord.workspace_id == wid)
    supplier_ids = [row[0] for row in q.all()]

    results: List[Dict[str, Any]] = []
    for sid in supplier_ids:
        kpis = compute_supplier_kpis(db, sid, wid, period_from, period_to)
        results.append(kpis)

    # Sort by composite score descending
    results.sort(key=lambda x: x["composite"]["supplier_score"], reverse=True)

    # Assign ranks
    for idx, item in enumerate(results, start=1):
        item["rank"] = idx

    return {
        "suppliers": results,
        "count": len(results),
    }


# ============================================================
# PUBLIC API — compute_kpi_trends
# ============================================================

def compute_kpi_trends(
    db: Session,
    supplier_id: Any,
    workspace_id: Optional[Any] = None,
    periods: int = 6,
) -> Dict[str, Any]:
    """
    Compute monthly KPI trends for a supplier over the last *periods* months.

    Parameters
    ----------
    periods : int
        Number of months to look back (default 6).

    Returns
    -------
    dict
        ``{"supplier_id": ..., "trends": [...]}`` where each trend entry
        has ``period``, ``delivery``, ``quality``, ``composite`` dicts.
    """
    sid = _uuid(supplier_id)
    wid = _uuid(workspace_id)
    today = date.today()
    trends: List[Dict[str, Any]] = []

    for i in range(periods - 1, -1, -1):
        # Calculate month boundaries
        month_end_approx = today - timedelta(days=i * 30)
        year = month_end_approx.year
        month = month_end_approx.month

        period_start = date(year, month, 1)
        # End of month
        if month == 12:
            period_end = date(year + 1, 1, 1) - timedelta(days=1)
        else:
            period_end = date(year, month + 1, 1) - timedelta(days=1)

        delivery = _compute_delivery_kpis(db, sid, wid, period_start, period_end)
        quality = _compute_quality_kpis(db, sid, wid, period_start, period_end)

        # Simplified composite for trend (no recursive trend lookup)
        otd_score = delivery.get("otd_rate", 0.0)
        ppm = quality.get("ppm", 0.0)
        quality_score = max(0.0, 100.0 - (ppm / 100.0))
        simple_score = round(WEIGHT_OTD * otd_score + WEIGHT_QUALITY * quality_score + 25.0, 2)
        simple_score = min(100.0, max(0.0, simple_score))

        trends.append({
            "period": _period_label(period_start),
            "period_start": period_start.isoformat(),
            "period_end": period_end.isoformat(),
            "delivery": delivery,
            "quality": quality,
            "composite_score": simple_score,
        })

    return {
        "supplier_id": str(sid),
        "months": periods,
        "trends": trends,
    }


# ============================================================
# PUBLIC API — classify_suppliers_abc
# ============================================================

def classify_suppliers_abc(
    db: Session,
    workspace_id: Optional[Any] = None,
    period_from: Optional[date] = None,
    period_to: Optional[date] = None,
) -> Dict[str, Any]:
    """
    Classify all suppliers into A / B / C tiers based on composite score.

    Returns
    -------
    dict
        ``{"classification": {"A": [...], "B": [...], "C": [...]},
          "summary": {"A": int, "B": int, "C": int, "total": int}}``
    """
    all_kpis = compute_all_suppliers_kpis(db, workspace_id, period_from, period_to)

    classification: Dict[str, List[Dict[str, Any]]] = {"A": [], "B": [], "C": []}

    for item in all_kpis["suppliers"]:
        abc = item["composite"]["abc_class"]
        entry = {
            "supplier_id": item["supplier_id"],
            "supplier_name": item["supplier_name"],
            "score": item["composite"]["supplier_score"],
            "risk_score": item["composite"]["risk_score"],
            "trend": item["composite"]["trend"],
            "rank": item.get("rank"),
        }
        classification[abc].append(entry)

    summary = {
        "A": len(classification["A"]),
        "B": len(classification["B"]),
        "C": len(classification["C"]),
        "total": all_kpis["count"],
    }

    return {
        "classification": classification,
        "summary": summary,
    }


# ============================================================
# PUBLIC API — compare_suppliers
# ============================================================

def compare_suppliers(
    db: Session,
    supplier_ids: List[Any],
    workspace_id: Optional[Any] = None,
    period_from: Optional[date] = None,
    period_to: Optional[date] = None,
) -> Dict[str, Any]:
    """
    Side-by-side comparison of selected suppliers.

    Parameters
    ----------
    supplier_ids : list
        Two or more supplier UUIDs to compare.

    Returns
    -------
    dict
        ``{"suppliers": [...], "comparison_matrix": {...}}`` with each
        supplier's full KPIs and a summary comparison matrix.
    """
    results: List[Dict[str, Any]] = []
    for sid in supplier_ids:
        kpis = compute_supplier_kpis(db, sid, workspace_id, period_from, period_to)
        results.append(kpis)

    # Build comparison matrix
    matrix: Dict[str, Dict[str, Any]] = {}
    kpi_keys = [
        ("otd_rate", "delivery"),
        ("average_delay", "delivery"),
        ("late_rate", "delivery"),
        ("ppm", "quality"),
        ("defect_rate", "quality"),
        ("critical_defect_rate", "quality"),
        ("recurrence_rate", "quality"),
    ]
    for key, section in kpi_keys:
        values = {}
        raw_values = []
        for r in results:
            val = r.get(section, {}).get(key, 0)
            values[r["supplier_id"]] = val
            raw_values.append(val)
        matrix[key] = {
            "values": values,
            "best": min(values, key=values.get) if values else None,  # type: ignore[arg-type]
            "worst": max(values, key=values.get) if values else None,  # type: ignore[arg-type]
            "average": round(statistics.mean(raw_values), 2) if raw_values else 0,
        }

    # For OTD, higher is better — swap best/worst
    if "otd_rate" in matrix and matrix["otd_rate"]["values"]:
        vals = matrix["otd_rate"]["values"]
        matrix["otd_rate"]["best"] = max(vals, key=vals.get)  # type: ignore[arg-type]
        matrix["otd_rate"]["worst"] = min(vals, key=vals.get)  # type: ignore[arg-type]

    # Composite scores
    scores = {r["supplier_id"]: r["composite"]["supplier_score"] for r in results}
    matrix["supplier_score"] = {
        "values": scores,
        "best": max(scores, key=scores.get) if scores else None,  # type: ignore[arg-type]
        "worst": min(scores, key=scores.get) if scores else None,  # type: ignore[arg-type]
        "average": round(statistics.mean(scores.values()), 2) if scores else 0,
    }

    return {
        "suppliers": results,
        "comparison_matrix": matrix,
        "count": len(results),
    }


# ============================================================
# PUBLIC API — get_global_kpi_summary
# ============================================================

def get_global_kpi_summary(
    db: Session,
    workspace_id: Optional[Any] = None,
    period_from: Optional[date] = None,
    period_to: Optional[date] = None,
) -> Dict[str, Any]:
    """
    Aggregate KPIs across **all** suppliers for a global dashboard view.

    Returns
    -------
    dict
        Global delivery KPIs, quality KPIs, classification summary,
        and top/bottom performers.
    """
    wid = _uuid(workspace_id)

    # Global delivery & quality KPIs (no supplier filter)
    delivery = _compute_delivery_kpis(db, None, wid, period_from, period_to)
    quality = _compute_quality_kpis(db, None, wid, period_from, period_to)

    # ABC classification summary
    abc = classify_suppliers_abc(db, workspace_id, period_from, period_to)

    # All supplier scores for top/bottom lists
    all_kpis = compute_all_suppliers_kpis(db, workspace_id, period_from, period_to)
    suppliers_list = all_kpis.get("suppliers", [])

    top_performers = [
        {
            "supplier_id": s["supplier_id"],
            "supplier_name": s["supplier_name"],
            "score": s["composite"]["supplier_score"],
            "abc_class": s["composite"]["abc_class"],
        }
        for s in suppliers_list[:5]
    ]

    bottom_performers = [
        {
            "supplier_id": s["supplier_id"],
            "supplier_name": s["supplier_name"],
            "score": s["composite"]["supplier_score"],
            "abc_class": s["composite"]["abc_class"],
        }
        for s in suppliers_list[-5:]
    ] if len(suppliers_list) > 5 else [
        {
            "supplier_id": s["supplier_id"],
            "supplier_name": s["supplier_name"],
            "score": s["composite"]["supplier_score"],
            "abc_class": s["composite"]["abc_class"],
        }
        for s in reversed(suppliers_list)
    ]

    # Suppliers at risk (score < 60)
    at_risk = [
        {
            "supplier_id": s["supplier_id"],
            "supplier_name": s["supplier_name"],
            "score": s["composite"]["supplier_score"],
            "risk_score": s["composite"]["risk_score"],
            "trend": s["composite"]["trend"],
        }
        for s in suppliers_list
        if s["composite"]["supplier_score"] < ABC_B_THRESHOLD
    ]

    return {
        "global_delivery": delivery,
        "global_quality": quality,
        "abc_summary": abc["summary"],
        "total_suppliers": all_kpis["count"],
        "top_performers": top_performers,
        "bottom_performers": bottom_performers,
        "suppliers_at_risk": at_risk,
        "period": {
            "from": period_from.isoformat() if period_from else None,
            "to": period_to.isoformat() if period_to else None,
        },
    }
