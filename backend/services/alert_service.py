# alert_service.py
"""
SIGMAXIS Platform — Alert Generation & Management Service (Step 6)

Scans supplier data to generate alerts for:
  • OTD below threshold (default 90%)
  • PPM above threshold (default 5000)
  • Increasing defect trend (3-month worsening)
  • Critical defects detected
  • Data quality issues

Each alert is persisted via the ``Alert`` model from ``models_v2`` and can
be listed, read-marked, or dismissed through the companion route layer.
"""

import logging
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any

from sqlalchemy import func, desc, and_
from sqlalchemy.orm import Session

# Dual-path imports
try:
    from backend.models import Supplier
    from backend.models_v2 import (
        Alert, DeliveryRecord, DefectIncident, SeverityLevel,
    )
except ImportError:
    from models import Supplier
    from models_v2 import (
        Alert, DeliveryRecord, DefectIncident, SeverityLevel,
    )

# Graceful KPI engine import — the engine may not be implemented yet
try:
    try:
        from backend.services.kpi_engine import compute_otd, compute_ppm
    except ImportError:
        from services.kpi_engine import compute_otd, compute_ppm
    _KPI_ENGINE_AVAILABLE = True
except (ImportError, AttributeError):
    _KPI_ENGINE_AVAILABLE = False

logger = logging.getLogger(__name__)

# ============================================
# DEFAULT THRESHOLDS
# ============================================

DEFAULT_OTD_THRESHOLD = 90.0       # % — alert when OTD drops below this
DEFAULT_PPM_THRESHOLD = 5000.0     # parts per million — alert when above
TREND_WINDOW_MONTHS = 3            # look-back for trend detection


# ============================================
# INTERNAL HELPERS
# ============================================

def _compute_otd_for_supplier(
    db: Session,
    supplier_id: uuid.UUID,
    workspace_id: Optional[uuid.UUID] = None,
) -> Optional[float]:
    """Return OTD percentage for a supplier (fallback when kpi_engine unavailable)."""
    if _KPI_ENGINE_AVAILABLE:
        try:
            return compute_otd(db, supplier_id=supplier_id, workspace_id=workspace_id)
        except Exception:
            pass  # fall through to inline calculation

    filters = [DeliveryRecord.supplier_id == supplier_id]
    if workspace_id:
        filters.append(DeliveryRecord.workspace_id == workspace_id)
    filters.append(DeliveryRecord.actual_date.isnot(None))

    total = db.query(func.count(DeliveryRecord.id)).filter(*filters).scalar() or 0
    if total == 0:
        return None

    on_time = (
        db.query(func.count(DeliveryRecord.id))
        .filter(*filters, DeliveryRecord.delay_days <= 0)
        .scalar()
    ) or 0

    return round((on_time / total) * 100, 2)


def _compute_ppm_for_supplier(
    db: Session,
    supplier_id: uuid.UUID,
    workspace_id: Optional[uuid.UUID] = None,
) -> Optional[float]:
    """Return PPM for a supplier (fallback when kpi_engine unavailable)."""
    if _KPI_ENGINE_AVAILABLE:
        try:
            return compute_ppm(db, supplier_id=supplier_id, workspace_id=workspace_id)
        except Exception:
            pass

    filters = [DefectIncident.supplier_id == supplier_id]
    if workspace_id:
        filters.append(DefectIncident.workspace_id == workspace_id)

    total_inspected = (
        db.query(func.sum(DefectIncident.qty_inspected))
        .filter(*filters)
        .scalar()
    ) or 0
    total_defective = (
        db.query(func.sum(DefectIncident.qty_defective))
        .filter(*filters)
        .scalar()
    ) or 0

    if total_inspected == 0:
        return None

    return round((total_defective / total_inspected) * 1_000_000, 2)


def _detect_defect_trend(
    db: Session,
    supplier_id: uuid.UUID,
    workspace_id: Optional[uuid.UUID] = None,
) -> bool:
    """
    Return True when defect counts have been *strictly increasing* over the
    last ``TREND_WINDOW_MONTHS`` calendar months.
    """
    now = datetime.utcnow()
    periods: List[str] = []
    for i in range(TREND_WINDOW_MONTHS):
        dt = now - timedelta(days=30 * (TREND_WINDOW_MONTHS - 1 - i))
        periods.append(dt.strftime("%Y-%m"))

    counts: List[int] = []
    for period in periods:
        filters = [
            DefectIncident.supplier_id == supplier_id,
            DefectIncident.period == period,
        ]
        if workspace_id:
            filters.append(DefectIncident.workspace_id == workspace_id)
        cnt = db.query(func.count(DefectIncident.id)).filter(*filters).scalar() or 0
        counts.append(cnt)

    # Only flag when we have data and each month is strictly higher
    if all(c == 0 for c in counts):
        return False
    return all(counts[i] < counts[i + 1] for i in range(len(counts) - 1))


def _has_critical_defects(
    db: Session,
    supplier_id: uuid.UUID,
    workspace_id: Optional[uuid.UUID] = None,
    since_days: int = 30,
) -> int:
    """Return count of critical-severity defects in the last *since_days*."""
    cutoff = datetime.utcnow() - timedelta(days=since_days)
    filters = [
        DefectIncident.supplier_id == supplier_id,
        DefectIncident.severity == SeverityLevel.critical,
        DefectIncident.created_at >= cutoff,
    ]
    if workspace_id:
        filters.append(DefectIncident.workspace_id == workspace_id)

    return db.query(func.count(DefectIncident.id)).filter(*filters).scalar() or 0


def _create_alert(
    db: Session,
    *,
    workspace_id: Optional[uuid.UUID],
    supplier_id: Optional[uuid.UUID],
    kpi_name: Optional[str],
    alert_type: str,
    severity: str,
    title: str,
    message: str,
    current_value: Optional[float] = None,
    threshold_value: Optional[float] = None,
) -> Alert:
    """Persist a new alert and return it."""
    alert = Alert(
        workspace_id=workspace_id,
        supplier_id=supplier_id,
        kpi_name=kpi_name,
        alert_type=alert_type,
        severity=severity,
        title=title,
        message=message,
        current_value=current_value,
        threshold_value=threshold_value,
    )
    db.add(alert)
    return alert


# ============================================
# CORE — CHECK & GENERATE ALERTS
# ============================================

def check_and_generate_alerts(
    db: Session,
    workspace_id: Optional[uuid.UUID] = None,
    otd_threshold: float = DEFAULT_OTD_THRESHOLD,
    ppm_threshold: float = DEFAULT_PPM_THRESHOLD,
) -> Dict[str, Any]:
    """
    Scan all suppliers and generate alerts for KPI breaches.

    Parameters
    ----------
    db : Session
        Active SQLAlchemy session.
    workspace_id : uuid.UUID | None
        Optionally scope the scan to a single workspace.
    otd_threshold : float
        OTD percentage below which a warning/critical alert fires.
    ppm_threshold : float
        PPM above which a warning/critical alert fires.

    Returns
    -------
    dict
        Summary with counts of generated alerts by type.
    """
    suppliers = db.query(Supplier).all()
    generated: Dict[str, int] = {
        "otd_breach": 0,
        "ppm_breach": 0,
        "defect_trend": 0,
        "critical_defects": 0,
        "total": 0,
    }

    for supplier in suppliers:
        sid = supplier.id

        # --- OTD check ---
        otd = _compute_otd_for_supplier(db, sid, workspace_id)
        if otd is not None and otd < otd_threshold:
            severity = "critical" if otd < (otd_threshold - 15) else "warning"
            _create_alert(
                db,
                workspace_id=workspace_id,
                supplier_id=sid,
                kpi_name="otd",
                alert_type="threshold_breach",
                severity=severity,
                title=f"OTD below threshold for {supplier.name}",
                message=(
                    f"On-Time Delivery is {otd:.1f}% — "
                    f"below the {otd_threshold:.0f}% target."
                ),
                current_value=otd,
                threshold_value=otd_threshold,
            )
            generated["otd_breach"] += 1

        # --- PPM check ---
        ppm = _compute_ppm_for_supplier(db, sid, workspace_id)
        if ppm is not None and ppm > ppm_threshold:
            severity = "critical" if ppm > (ppm_threshold * 2) else "warning"
            _create_alert(
                db,
                workspace_id=workspace_id,
                supplier_id=sid,
                kpi_name="ppm",
                alert_type="threshold_breach",
                severity=severity,
                title=f"PPM above threshold for {supplier.name}",
                message=(
                    f"Defect rate is {ppm:.0f} PPM — "
                    f"exceeds the {ppm_threshold:.0f} PPM limit."
                ),
                current_value=ppm,
                threshold_value=ppm_threshold,
            )
            generated["ppm_breach"] += 1

        # --- Defect trend ---
        if _detect_defect_trend(db, sid, workspace_id):
            _create_alert(
                db,
                workspace_id=workspace_id,
                supplier_id=sid,
                kpi_name="defect_trend",
                alert_type="prediction_risk",
                severity="warning",
                title=f"Increasing defect trend for {supplier.name}",
                message=(
                    f"Defect counts have risen for {TREND_WINDOW_MONTHS} "
                    f"consecutive months."
                ),
            )
            generated["defect_trend"] += 1

        # --- Critical defects ---
        crit_count = _has_critical_defects(db, sid, workspace_id)
        if crit_count > 0:
            _create_alert(
                db,
                workspace_id=workspace_id,
                supplier_id=sid,
                kpi_name="critical_defects",
                alert_type="threshold_breach",
                severity="critical",
                title=f"Critical defects detected for {supplier.name}",
                message=f"{crit_count} critical defect(s) in the last 30 days.",
                current_value=float(crit_count),
            )
            generated["critical_defects"] += 1

    generated["total"] = sum(
        v for k, v in generated.items() if k != "total"
    )

    try:
        db.commit()
    except Exception:
        db.rollback()
        raise

    logger.info("Alert scan complete — %d alert(s) generated.", generated["total"])
    return generated


# ============================================
# CRUD — LIST, READ, DISMISS
# ============================================

def get_alerts(
    db: Session,
    workspace_id: Optional[uuid.UUID] = None,
    is_read: Optional[bool] = None,
    severity: Optional[str] = None,
    limit: int = 50,
) -> List[Dict[str, Any]]:
    """
    Retrieve alerts with optional filters.

    Parameters
    ----------
    db : Session
    workspace_id : uuid.UUID | None
    is_read : bool | None
        Filter by read status.
    severity : str | None
        Filter by severity level (info / warning / critical).
    limit : int
        Maximum number of alerts to return.

    Returns
    -------
    list[dict]
    """
    query = db.query(Alert).filter(Alert.is_dismissed == False)  # noqa: E712

    if workspace_id:
        query = query.filter(
            (Alert.workspace_id == workspace_id) | (Alert.workspace_id.is_(None))
        )
    if is_read is not None:
        query = query.filter(Alert.is_read == is_read)
    if severity:
        query = query.filter(Alert.severity == severity)

    alerts = query.order_by(desc(Alert.created_at)).limit(limit).all()
    return [a.to_dict() for a in alerts]


def mark_alert_read(db: Session, alert_id: uuid.UUID) -> Optional[Dict[str, Any]]:
    """Mark a single alert as read. Returns the updated alert dict or None."""
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        return None

    alert.is_read = True
    db.commit()
    db.refresh(alert)
    return alert.to_dict()


def dismiss_alert(db: Session, alert_id: uuid.UUID) -> Optional[Dict[str, Any]]:
    """Dismiss a single alert (soft-delete). Returns the updated alert dict or None."""
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        return None

    alert.is_dismissed = True
    db.commit()
    db.refresh(alert)
    return alert.to_dict()


def get_alert_counts(
    db: Session,
    workspace_id: Optional[uuid.UUID] = None,
) -> Dict[str, int]:
    """
    Return alert counts grouped by severity for the given workspace.

    Returns
    -------
    dict
        Keys: ``info``, ``warning``, ``critical``, ``total``, ``unread``.
    """
    base = db.query(Alert).filter(Alert.is_dismissed == False)  # noqa: E712
    if workspace_id:
        base = base.filter(
            (Alert.workspace_id == workspace_id) | (Alert.workspace_id.is_(None))
        )

    counts: Dict[str, int] = {"info": 0, "warning": 0, "critical": 0, "total": 0, "unread": 0}

    rows = (
        base
        .with_entities(Alert.severity, func.count(Alert.id))
        .group_by(Alert.severity)
        .all()
    )
    for sev, cnt in rows:
        key = sev if sev in counts else "info"
        counts[key] = cnt

    counts["total"] = sum(counts[k] for k in ("info", "warning", "critical"))
    counts["unread"] = (
        base.filter(Alert.is_read == False).count()  # noqa: E712
    )

    return counts
