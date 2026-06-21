# pfmea_service.py
"""
SIGMAXIS Platform — PFMEA Auto-Update Service (Step 8)

Process Failure Mode and Effects Analysis management:
  • CRUD for PFMEARecord
  • Auto-update occurrence_score based on real defect frequencies
  • RPN summary with high-risk item identification
  • Rule-based control plan suggestions
"""

import logging
import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from sqlalchemy import func, desc
from sqlalchemy.orm import Session

# Dual-path imports
try:
    from backend.models_v2 import (
        PFMEARecord, DefectIncident, Component,
    )
except ImportError:
    from models_v2 import (
        PFMEARecord, DefectIncident, Component,
    )

logger = logging.getLogger(__name__)

# ============================================
# THRESHOLDS
# ============================================

HIGH_RPN_THRESHOLD = 200           # RPN ≥ 200 considered high-risk
OCCURRENCE_LOOKBACK_DAYS = 365     # 12-month window for occurrence scoring


# ============================================
# SERIALISER
# ============================================

def _pfmea_to_dict(rec: PFMEARecord) -> Dict[str, Any]:
    """Serialise a PFMEARecord to a plain dictionary."""
    return {
        "id": str(rec.id),
        "component_id": str(rec.component_id) if rec.component_id else None,
        "workspace_id": str(rec.workspace_id) if rec.workspace_id else None,
        "process_step": rec.process_step,
        "failure_mode": rec.failure_mode,
        "failure_effect": rec.failure_effect,
        "severity_score": rec.severity_score,
        "occurrence_score": rec.occurrence_score,
        "detection_score": rec.detection_score,
        "rpn": rec.rpn,
        "current_controls": rec.current_controls,
        "recommended_action": rec.recommended_action,
        "auto_updated": rec.auto_updated,
        "last_auto_update": (
            rec.last_auto_update.isoformat() if rec.last_auto_update else None
        ),
        "created_at": rec.created_at.isoformat() if rec.created_at else None,
        "updated_at": rec.updated_at.isoformat() if rec.updated_at else None,
    }


# ============================================
# CRUD
# ============================================

def get_pfmea_records(
    db: Session,
    component_id: Optional[uuid.UUID] = None,
    workspace_id: Optional[uuid.UUID] = None,
    high_rpn_only: bool = False,
    limit: int = 100,
) -> List[Dict[str, Any]]:
    """
    Retrieve PFMEA records with optional filters.

    Parameters
    ----------
    db : Session
    component_id : uuid.UUID | None
    workspace_id : uuid.UUID | None
    high_rpn_only : bool
        If True, only return records with RPN ≥ HIGH_RPN_THRESHOLD.
    limit : int

    Returns
    -------
    list[dict]
    """
    query = db.query(PFMEARecord)

    if component_id:
        query = query.filter(PFMEARecord.component_id == component_id)
    if workspace_id:
        query = query.filter(PFMEARecord.workspace_id == workspace_id)
    if high_rpn_only:
        query = query.filter(PFMEARecord.rpn >= HIGH_RPN_THRESHOLD)

    records = query.order_by(desc(PFMEARecord.rpn)).limit(limit).all()
    return [_pfmea_to_dict(r) for r in records]


def create_pfmea_record(
    db: Session,
    data_dict: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Create a new PFMEA record from a dictionary.

    Expected keys (all optional except ``failure_mode``):
        component_id, workspace_id, process_step, failure_mode,
        failure_effect, severity_score, occurrence_score, detection_score,
        current_controls, recommended_action.

    RPN is computed automatically as S × O × D.

    Returns
    -------
    dict
        The created record serialised.
    """
    severity = data_dict.get("severity_score") or 1
    occurrence = data_dict.get("occurrence_score") or 1
    detection = data_dict.get("detection_score") or 1

    # Parse UUID fields
    component_id = data_dict.get("component_id")
    if component_id and isinstance(component_id, str):
        component_id = uuid.UUID(component_id)

    workspace_id = data_dict.get("workspace_id")
    if workspace_id and isinstance(workspace_id, str):
        workspace_id = uuid.UUID(workspace_id)

    rec = PFMEARecord(
        component_id=component_id,
        workspace_id=workspace_id,
        process_step=data_dict.get("process_step"),
        failure_mode=data_dict.get("failure_mode"),
        failure_effect=data_dict.get("failure_effect"),
        severity_score=severity,
        occurrence_score=occurrence,
        detection_score=detection,
        rpn=severity * occurrence * detection,
        current_controls=data_dict.get("current_controls"),
        recommended_action=data_dict.get("recommended_action"),
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    logger.info("Created PFMEA record %s (failure_mode=%s, rpn=%d).",
                rec.id, rec.failure_mode, rec.rpn or 0)
    return _pfmea_to_dict(rec)


# ============================================
# AUTO-UPDATE FROM DEFECT DATA
# ============================================

def _defect_count_to_occurrence(count: int) -> int:
    """
    Map a 12-month defect count to an AIAG-style occurrence score (1-10).

    Mapping (approximate):
        0          → 1  (remote)
        1          → 2  (very low)
        2-3        → 3  (low)
        4-6        → 4
        7-10       → 5  (moderate)
        11-20      → 6
        21-50      → 7  (moderately high)
        51-100     → 8  (high)
        101-500    → 9  (very high)
        > 500      → 10 (almost inevitable)
    """
    if count == 0:
        return 1
    elif count == 1:
        return 2
    elif count <= 3:
        return 3
    elif count <= 6:
        return 4
    elif count <= 10:
        return 5
    elif count <= 20:
        return 6
    elif count <= 50:
        return 7
    elif count <= 100:
        return 8
    elif count <= 500:
        return 9
    else:
        return 10


def update_pfmea_from_defects(
    db: Session,
    workspace_id: Optional[uuid.UUID] = None,
) -> Dict[str, Any]:
    """
    Auto-update ``occurrence_score`` for every PFMEA record based on actual
    defect incident frequencies over the last 12 months.

    For each PFMEA record that has a ``component_id``, the service counts
    defect incidents with a matching ``defect_type`` ≈ ``failure_mode``
    and converts that count to an AIAG occurrence score.

    Returns
    -------
    dict
        Summary with ``records_scanned``, ``records_updated``, and details.
    """
    cutoff = datetime.utcnow() - timedelta(days=OCCURRENCE_LOOKBACK_DAYS)

    query = db.query(PFMEARecord)
    if workspace_id:
        query = query.filter(PFMEARecord.workspace_id == workspace_id)

    records = query.all()
    updated_count = 0
    details: List[Dict[str, Any]] = []

    for rec in records:
        if not rec.component_id or not rec.failure_mode:
            continue

        # Count defects matching this failure mode / component
        defect_filters = [
            DefectIncident.component_id == rec.component_id,
            DefectIncident.created_at >= cutoff,
        ]
        if workspace_id:
            defect_filters.append(DefectIncident.workspace_id == workspace_id)

        # Match by defect_type containing the failure_mode text (case-insensitive)
        defect_filters.append(
            func.lower(DefectIncident.defect_type).contains(
                rec.failure_mode.lower()
            )
        )

        defect_count = (
            db.query(func.count(DefectIncident.id))
            .filter(*defect_filters)
            .scalar()
        ) or 0

        new_occurrence = _defect_count_to_occurrence(defect_count)
        old_occurrence = rec.occurrence_score or 1

        if new_occurrence != old_occurrence:
            rec.occurrence_score = new_occurrence
            rec.rpn = (rec.severity_score or 1) * new_occurrence * (rec.detection_score or 1)
            rec.auto_updated = True
            rec.last_auto_update = datetime.utcnow()
            updated_count += 1

            details.append({
                "pfmea_id": str(rec.id),
                "failure_mode": rec.failure_mode,
                "defect_count": defect_count,
                "old_occurrence": old_occurrence,
                "new_occurrence": new_occurrence,
                "new_rpn": rec.rpn,
            })

    try:
        db.commit()
    except Exception:
        db.rollback()
        raise

    logger.info(
        "PFMEA auto-update: scanned %d records, updated %d.",
        len(records), updated_count,
    )
    return {
        "records_scanned": len(records),
        "records_updated": updated_count,
        "details": details,
    }


# ============================================
# RPN SUMMARY
# ============================================

def get_rpn_summary(
    db: Session,
    workspace_id: Optional[uuid.UUID] = None,
) -> Dict[str, Any]:
    """
    Return a summary of RPN distribution, including high-risk items.

    Returns
    -------
    dict
        Keys: ``total_records``, ``high_rpn_count``, ``avg_rpn``,
        ``max_rpn``, ``high_rpn_items``.
    """
    query = db.query(PFMEARecord)
    if workspace_id:
        query = query.filter(PFMEARecord.workspace_id == workspace_id)

    all_records = query.all()

    if not all_records:
        return {
            "total_records": 0,
            "high_rpn_count": 0,
            "avg_rpn": 0,
            "max_rpn": 0,
            "high_rpn_items": [],
        }

    rpn_values = [r.rpn or 0 for r in all_records]
    all_dicts = sorted(
        [_pfmea_to_dict(r) for r in all_records],
        key=lambda x: x.get("rpn") or 0,
        reverse=True,
    )
    high_rpn_items = [d for d in all_dicts if (d.get("rpn") or 0) >= HIGH_RPN_THRESHOLD]

    return {
        "total_records": len(all_records),
        "high_rpn_count": len(high_rpn_items),
        "avg_rpn": round(sum(rpn_values) / len(rpn_values), 1),
        "max_rpn": max(rpn_values),
        "high_rpn_items": high_rpn_items,
        "records": all_dicts,   # all records sorted by RPN desc
    }


# ============================================
# CONTROL PLAN SUGGESTION
# ============================================

def suggest_control_plan(
    failure_mode: str,
    severity_score: int,
    occurrence_score: int,
) -> Dict[str, Any]:
    """
    Provide rule-based control plan suggestions.

    The recommendation priority is driven by RPN-component analysis:
    - High severity (≥8) → focus on design / process changes
    - High occurrence (≥7) → focus on source elimination
    - Both high → escalate to management review

    Parameters
    ----------
    failure_mode : str
    severity_score : int
        1-10.
    occurrence_score : int
        1-10.

    Returns
    -------
    dict
        Keys: ``risk_level``, ``suggested_actions``, ``inspection_frequency``,
        ``recommended_controls``.
    """
    rpn_proxy = severity_score * occurrence_score  # simplified (no detection)

    # Determine risk level
    if severity_score >= 9 or rpn_proxy >= 72:
        risk_level = "critical"
    elif severity_score >= 7 or rpn_proxy >= 40:
        risk_level = "high"
    elif rpn_proxy >= 20:
        risk_level = "medium"
    else:
        risk_level = "low"

    # Build action list
    actions: List[str] = []
    controls: List[str] = []
    inspection = "standard"

    if severity_score >= 8:
        actions.append("Initiate design review to reduce failure severity.")
        actions.append("Evaluate alternative materials or process steps.")
        controls.append("100% inspection at critical process step.")
        inspection = "100% inline"

    if occurrence_score >= 7:
        actions.append("Perform root cause analysis (5-Why / Ishikawa).")
        actions.append("Implement mistake-proofing (poka-yoke) at source.")
        controls.append("SPC monitoring with tightened control limits.")
        inspection = "100% inline" if inspection != "100% inline" else inspection

    if severity_score >= 9 and occurrence_score >= 7:
        actions.insert(0, "ESCALATE: Schedule management review immediately.")
        actions.append("Consider supplier qualification audit.")
        controls.append("Quarantine-and-sort before shipment.")

    if risk_level == "medium":
        actions.append("Add periodic audit checkpoint.")
        controls.append("Sampling inspection per AQL standard.")
        inspection = "enhanced sampling"

    if risk_level == "low":
        actions.append("Monitor via standard quality reporting.")
        controls.append("Standard sampling plan.")
        inspection = "standard"

    # Failure-mode-specific hints
    fm_lower = failure_mode.lower()
    if any(kw in fm_lower for kw in ("crack", "fracture", "break")):
        actions.append(f"Consider fatigue / stress testing for '{failure_mode}'.")
    elif any(kw in fm_lower for kw in ("corrosion", "rust", "oxidation")):
        actions.append(f"Evaluate surface treatment or coating for '{failure_mode}'.")
    elif any(kw in fm_lower for kw in ("dimension", "tolerance", "fit")):
        actions.append(f"Tighten dimensional inspection for '{failure_mode}'.")
    elif any(kw in fm_lower for kw in ("contamination", "foreign")):
        actions.append(f"Implement cleanliness audit for '{failure_mode}'.")

    return {
        "failure_mode": failure_mode,
        "severity_score": severity_score,
        "occurrence_score": occurrence_score,
        "risk_level": risk_level,
        "suggested_actions": actions,
        "inspection_frequency": inspection,
        "recommended_controls": controls,
    }
