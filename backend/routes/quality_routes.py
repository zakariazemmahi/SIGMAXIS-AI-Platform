# quality_routes.py
"""
SIGMAXIS Platform — Data Quality API Routes

Endpoints for:
- Pre-import data quality validation (Quality Gate)
- Quality report retrieval
- PFMEA records (placeholder for Step 8)
"""

import uuid
from typing import Optional

from fastapi import APIRouter, UploadFile, File, Form, Depends, HTTPException, Query
from sqlalchemy.orm import Session

# Try both import paths
try:
    from backend.database import get_db
    from backend.services.data_quality_service import run_quality_gate
    from backend.services.ingestion_service import get_import_log_detail
    from backend.models_v2 import ImportLog, DefectIncident
except ImportError:
    from database import get_db
    from services.data_quality_service import run_quality_gate
    from services.ingestion_service import get_import_log_detail
    from models_v2 import ImportLog, DefectIncident


router = APIRouter(prefix="/api/quality", tags=["Data Quality"])


# ============================================
# PRE-IMPORT QUALITY GATE
# ============================================

@router.post("/validate")
async def validate_csv(
    file: UploadFile = File(...),
    workspace_id: Optional[str] = Form(None),
    db: Session = Depends(get_db),
):
    """
    Run the Data Quality Gate on a CSV file WITHOUT importing it.
    Returns a comprehensive quality report with score, grade, and anomalies.

    Use this endpoint to preview data quality before committing to import.
    """
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")

    allowed_extensions = {".csv", ".txt"}
    ext = "." + file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in allowed_extensions:
        raise HTTPException(status_code=400, detail=f"Unsupported file type '{ext}'")

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Empty file")

    # Parse optional workspace_id
    ws_id = None
    if workspace_id:
        try:
            ws_id = uuid.UUID(workspace_id)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid workspace_id format")

    # Run quality gate (read-only, no DB writes)
    report = run_quality_gate(
        file_content=content,
        filename=file.filename,
        db=db,
        workspace_id=ws_id,
    )

    return report


# ============================================
# IMPORT QUALITY REPORTS
# ============================================

@router.get("/report/{import_id}")
async def get_quality_report(
    import_id: str,
    db: Session = Depends(get_db),
):
    """
    Get the quality report from a completed import.
    """
    try:
        log_uuid = uuid.UUID(import_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid import_id format")

    detail = get_import_log_detail(db=db, import_id=log_uuid)
    if not detail:
        raise HTTPException(status_code=404, detail="Import log not found")

    return {
        "import_id": detail["id"],
        "filename": detail["filename"],
        "status": detail["status"],
        "stats": {
            "row_count": detail["row_count"],
            "rows_inserted": detail["rows_inserted"],
            "rows_skipped": detail["rows_skipped"],
            "rows_with_errors": detail["rows_with_errors"],
            "anomalies_detected": detail["anomalies_detected"],
        },
        "quality_report": detail.get("quality_report"),
    }


# ============================================
# DEFECT INCIDENTS
# ============================================

@router.get("/defects")
async def list_defects(
    workspace_id: Optional[str] = Query(None),
    supplier_id: Optional[str] = Query(None),
    severity: Optional[str] = Query(None),
    period: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    """
    List defect incidents with optional filters.
    """
    query = db.query(DefectIncident).order_by(DefectIncident.created_at.desc())

    if workspace_id:
        try:
            query = query.filter(DefectIncident.workspace_id == uuid.UUID(workspace_id))
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid workspace_id")

    if supplier_id:
        try:
            query = query.filter(DefectIncident.supplier_id == uuid.UUID(supplier_id))
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid supplier_id")

    if severity:
        query = query.filter(DefectIncident.severity == severity)

    if period:
        query = query.filter(DefectIncident.period == period)

    total = query.count()
    defects = query.offset(offset).limit(limit).all()

    return {
        "total": total,
        "offset": offset,
        "limit": limit,
        "defects": [
            {
                "id": str(d.id),
                "supplier_id": str(d.supplier_id),
                "defect_type": d.defect_type,
                "defect_code": d.defect_code,
                "severity": d.severity.value if d.severity else None,
                "qty_defective": d.qty_defective,
                "qty_inspected": d.qty_inspected,
                "ppm": d.ppm,
                "cause_category": d.cause_category.value if d.cause_category else None,
                "cause_text": d.cause_text,
                "detection_method": d.detection_method,
                "period": d.period,
                "is_recurrence": d.is_recurrence,
                "created_at": d.created_at.isoformat() if d.created_at else None,
            }
            for d in defects
        ],
    }


# ============================================
# QUALITY SUMMARY
# ============================================

@router.get("/summary")
async def quality_summary(
    workspace_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """
    Get quality summary statistics: total defects, PPM trends,
    severity distribution, top causes.
    """
    query = db.query(DefectIncident)

    if workspace_id:
        try:
            query = query.filter(DefectIncident.workspace_id == uuid.UUID(workspace_id))
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid workspace_id")

    defects = query.all()
    total = len(defects)

    if total == 0:
        return {
            "total_defects": 0,
            "severity_distribution": {},
            "top_causes": {},
            "avg_ppm": 0,
            "periods": [],
        }

    # Severity distribution
    severity_dist = {}
    for d in defects:
        sev = d.severity.value if d.severity else "unknown"
        severity_dist[sev] = severity_dist.get(sev, 0) + 1

    # Top causes
    cause_dist = {}
    for d in defects:
        cause = d.cause_category.value if d.cause_category else "unknown"
        cause_dist[cause] = cause_dist.get(cause, 0) + 1
    top_causes = dict(sorted(cause_dist.items(), key=lambda x: -x[1])[:10])

    # Average PPM
    ppms = [d.ppm for d in defects if d.ppm is not None]
    avg_ppm = sum(ppms) / len(ppms) if ppms else 0

    # PPM by period
    period_ppm = {}
    for d in defects:
        if d.period and d.ppm is not None:
            if d.period not in period_ppm:
                period_ppm[d.period] = []
            period_ppm[d.period].append(d.ppm)

    periods = [
        {"period": k, "avg_ppm": round(sum(v) / len(v), 1), "count": len(v)}
        for k, v in sorted(period_ppm.items())
    ]

    return {
        "total_defects": total,
        "severity_distribution": severity_dist,
        "top_causes": top_causes,
        "avg_ppm": round(avg_ppm, 1),
        "periods": periods,
    }


# ============================================
# PFMEA ENDPOINTS (Step 8)
# ============================================

try:
    from backend.services.pfmea_service import (
        get_rpn_summary, update_pfmea_from_defects, suggest_control_plan,
    )
except ImportError:
    from services.pfmea_service import (
        get_rpn_summary, update_pfmea_from_defects, suggest_control_plan,
    )


@router.get("/pfmea/summary")
async def pfmea_summary(
    workspace_id: Optional[str] = Query(None),
    component_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """Get PFMEA records with RPN summary."""
    ws_id = uuid.UUID(workspace_id) if workspace_id else None
    cid = uuid.UUID(component_id) if component_id else None
    return get_rpn_summary(db, workspace_id=ws_id)


@router.post("/pfmea/auto-update")
async def pfmea_auto_update(
    workspace_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """Auto-update PFMEA occurrence scores from real defect data."""
    ws_id = uuid.UUID(workspace_id) if workspace_id else None
    result = update_pfmea_from_defects(db, workspace_id=ws_id)
    return {"status": "updated", "records_updated": result}


@router.get("/pfmea/control-suggestions")
async def pfmea_control_suggestions(
    workspace_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """Get suggested control plans based on PFMEA analysis."""
    ws_id = uuid.UUID(workspace_id) if workspace_id else None
    summary = get_rpn_summary(db, workspace_id=ws_id)
    suggestions = []
    for record in summary.get("records", []):
        suggestion = suggest_control_plan(
            failure_mode=record.get("failure_mode", ""),
            severity_score=record.get("severity_score", 5),
            occurrence_score=record.get("occurrence_score", 5),
        )
        # Merge both action lists into suggested_controls
        all_controls = suggestion.get("suggested_actions", []) + suggestion.get("recommended_controls", [])
        suggestions.append({
            "failure_mode": record.get("failure_mode"),
            "severity": record.get("severity_score"),
            "occurrence": record.get("occurrence_score"),
            "rpn": record.get("rpn"),
            "suggested_controls": all_controls[:5],  # Top 5
            "suggested_frequency": suggestion.get("inspection_frequency", "Mensuelle"),
            "priority": suggestion.get("risk_level", "medium"),
        })
    return {"suggestions": suggestions}
