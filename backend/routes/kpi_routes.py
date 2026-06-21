# kpi_routes.py
"""
SIGMAXIS Platform — KPI Engine API Routes (Step 3)

FastAPI router exposing the KPI computation engine.  All endpoints
accept optional ``workspace_id``, ``period_from``, and ``period_to``
query parameters for flexible filtering.

Endpoints
---------
GET /api/kpis/global               — Platform-wide KPI summary
GET /api/kpis/suppliers             — All suppliers KPIs with ranking
GET /api/kpis/suppliers/{id}        — Single supplier full KPI payload
GET /api/kpis/suppliers/{id}/trends — Monthly KPI trend time-series
GET /api/kpis/abc                   — ABC classification breakdown
GET /api/kpis/compare?ids=...       — Side-by-side supplier comparison
"""

from __future__ import annotations

import uuid
from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

# RBAC
try:
    from backend.auth.rbac import require_viewer, CurrentUser
except ImportError:
    from auth.rbac import require_viewer, CurrentUser

# Dual-import pattern
try:
    from backend.database import get_db
    from backend.services.kpi_engine import (
        compute_supplier_kpis,
        compute_all_suppliers_kpis,
        compute_kpi_trends,
        classify_suppliers_abc,
        compare_suppliers,
        get_global_kpi_summary,
    )
except ImportError:
    from database import get_db
    from services.kpi_engine import (
        compute_supplier_kpis,
        compute_all_suppliers_kpis,
        compute_kpi_trends,
        classify_suppliers_abc,
        compare_suppliers,
        get_global_kpi_summary,
    )


# Tous les KPIs sont en lecture seule → viewer+ (tout utilisateur connecté)
router = APIRouter(
    prefix="/api/kpis",
    tags=["KPI Engine"],
    dependencies=[Depends(require_viewer)],
)


# ============================================================
# HELPERS
# ============================================================

def _parse_uuid(value: Optional[str], name: str = "parameter") -> Optional[uuid.UUID]:
    """Validate and convert a string to UUID, or raise 400."""
    if value is None:
        return None
    try:
        return uuid.UUID(value)
    except (ValueError, AttributeError):
        raise HTTPException(status_code=400, detail=f"Invalid {name} format: '{value}'")


def _parse_date(value: Optional[str], name: str = "date") -> Optional[date]:
    """Validate and convert a string to date (ISO format), or raise 400."""
    if value is None:
        return None
    try:
        return date.fromisoformat(value)
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=400,
            detail=f"Invalid {name} format: '{value}'. Expected YYYY-MM-DD.",
        )


# ============================================================
# GET /api/kpis/global
# ============================================================

@router.get("/global")
async def global_kpi_summary(
    workspace_id: Optional[str] = Query(None, description="Filter by workspace UUID"),
    period_from: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    period_to: Optional[str] = Query(None, description="End date (YYYY-MM-DD)"),
    db: Session = Depends(get_db),
):
    """
    Global KPI summary across all suppliers.

    Returns aggregated delivery and quality KPIs, ABC classification
    summary, and top/bottom performer lists.
    """
    wid = _parse_uuid(workspace_id, "workspace_id")
    p_from = _parse_date(period_from, "period_from")
    p_to = _parse_date(period_to, "period_to")

    try:
        result = get_global_kpi_summary(db, wid, p_from, p_to)
        return {"status": "success", "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"KPI computation error: {str(e)}")


# ============================================================
# GET /api/kpis/suppliers
# ============================================================

@router.get("/suppliers")
async def all_suppliers_kpis(
    workspace_id: Optional[str] = Query(None, description="Filter by workspace UUID"),
    period_from: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    period_to: Optional[str] = Query(None, description="End date (YYYY-MM-DD)"),
    db: Session = Depends(get_db),
):
    """
    Compute KPIs for all suppliers, ranked by composite score.

    Each supplier entry includes full delivery, quality, and composite
    KPI breakdowns plus a ``rank`` field.
    """
    wid = _parse_uuid(workspace_id, "workspace_id")
    p_from = _parse_date(period_from, "period_from")
    p_to = _parse_date(period_to, "period_to")

    try:
        result = compute_all_suppliers_kpis(db, wid, p_from, p_to)
        return {"status": "success", "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"KPI computation error: {str(e)}")


# ============================================================
# GET /api/kpis/suppliers/{supplier_id}
# ============================================================

@router.get("/suppliers/{supplier_id}")
async def single_supplier_kpis(
    supplier_id: str,
    workspace_id: Optional[str] = Query(None, description="Filter by workspace UUID"),
    period_from: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    period_to: Optional[str] = Query(None, description="End date (YYYY-MM-DD)"),
    db: Session = Depends(get_db),
):
    """
    Full KPI payload for a single supplier.

    Returns delivery, quality, and composite KPIs including score
    breakdown, ABC class, risk score, and trend.
    """
    sid = _parse_uuid(supplier_id, "supplier_id")
    wid = _parse_uuid(workspace_id, "workspace_id")
    p_from = _parse_date(period_from, "period_from")
    p_to = _parse_date(period_to, "period_to")

    try:
        result = compute_supplier_kpis(db, sid, wid, p_from, p_to)
        return {"status": "success", "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"KPI computation error: {str(e)}")


# ============================================================
# GET /api/kpis/suppliers/{supplier_id}/trends
# ============================================================

@router.get("/suppliers/{supplier_id}/trends")
async def supplier_kpi_trends(
    supplier_id: str,
    workspace_id: Optional[str] = Query(None, description="Filter by workspace UUID"),
    periods: int = Query(6, ge=1, le=24, description="Number of months to look back"),
    db: Session = Depends(get_db),
):
    """
    Monthly KPI trend time-series for a supplier.

    Returns up to ``periods`` months of delivery, quality, and composite
    score data points for charting.
    """
    sid = _parse_uuid(supplier_id, "supplier_id")
    wid = _parse_uuid(workspace_id, "workspace_id")

    try:
        result = compute_kpi_trends(db, sid, wid, periods)
        return {"status": "success", "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"KPI trend computation error: {str(e)}")


# ============================================================
# GET /api/kpis/abc
# ============================================================

@router.get("/abc")
async def abc_classification(
    workspace_id: Optional[str] = Query(None, description="Filter by workspace UUID"),
    period_from: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    period_to: Optional[str] = Query(None, description="End date (YYYY-MM-DD)"),
    db: Session = Depends(get_db),
):
    """
    ABC supplier classification.

    Classifies all suppliers into three tiers:
    - **A** (score ≥ 85): Best performers
    - **B** (60 ≤ score < 85): Acceptable performers
    - **C** (score < 60): At-risk suppliers requiring attention
    """
    wid = _parse_uuid(workspace_id, "workspace_id")
    p_from = _parse_date(period_from, "period_from")
    p_to = _parse_date(period_to, "period_to")

    try:
        result = classify_suppliers_abc(db, wid, p_from, p_to)
        return {"status": "success", "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"ABC classification error: {str(e)}")


# ============================================================
# GET /api/kpis/compare
# ============================================================

@router.get("/compare")
async def compare_suppliers_endpoint(
    ids: str = Query(
        ...,
        description="Comma-separated supplier UUIDs to compare (e.g. uuid1,uuid2,uuid3)",
    ),
    workspace_id: Optional[str] = Query(None, description="Filter by workspace UUID"),
    period_from: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    period_to: Optional[str] = Query(None, description="End date (YYYY-MM-DD)"),
    db: Session = Depends(get_db),
):
    """
    Side-by-side supplier comparison.

    Pass two or more supplier UUIDs as a comma-separated ``ids`` query
    parameter.  Returns full KPIs for each supplier plus a comparison
    matrix highlighting best/worst for each metric.
    """
    # Parse and validate supplier IDs
    raw_ids = [s.strip() for s in ids.split(",") if s.strip()]
    if len(raw_ids) < 2:
        raise HTTPException(
            status_code=400,
            detail="At least 2 supplier IDs are required for comparison.",
        )

    supplier_uuids: List[uuid.UUID] = []
    for raw in raw_ids:
        parsed = _parse_uuid(raw, "supplier id")
        if parsed is not None:
            supplier_uuids.append(parsed)

    wid = _parse_uuid(workspace_id, "workspace_id")
    p_from = _parse_date(period_from, "period_from")
    p_to = _parse_date(period_to, "period_to")

    try:
        result = compare_suppliers(db, supplier_uuids, wid, p_from, p_to)
        return {"status": "success", "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Comparison error: {str(e)}")
