"""
SIGMAXIS — Alert Routes (Step 6)
Endpoints for alert management: list, counts, generate, read, dismiss.
"""
import uuid
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from pydantic import BaseModel
from sqlalchemy.orm import Session

# RBAC
try:
    from backend.auth.rbac import require_viewer, require_analyst, CurrentUser
except ImportError:
    from auth.rbac import require_viewer, require_analyst, CurrentUser

try:
    from backend.database import get_db
    from backend.services.alert_service import (
        get_alerts, get_alert_counts, mark_alert_read,
        dismiss_alert, check_and_generate_alerts,
    )
except ImportError:
    from database import get_db
    from services.alert_service import (
        get_alerts, get_alert_counts, mark_alert_read,
        dismiss_alert, check_and_generate_alerts,
    )

router = APIRouter(
    prefix="/api/alerts",
    tags=["Alertes"],
    dependencies=[Depends(require_viewer)],   # lecture = viewer+
)


@router.get("")
async def list_alerts(
    workspace_id: Optional[str] = Query(None),
    severity: Optional[str] = Query(None),
    is_read: Optional[bool] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """List alerts with optional filters."""
    ws_id = uuid.UUID(workspace_id) if workspace_id else None
    alerts = get_alerts(db, workspace_id=ws_id, is_read=is_read, severity=severity, limit=limit)
    return {"count": len(alerts), "alerts": alerts}


@router.get("/counts")
async def alert_counts(
    workspace_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """Get alert counts by severity."""
    ws_id = uuid.UUID(workspace_id) if workspace_id else None
    return get_alert_counts(db, workspace_id=ws_id)


@router.post("/generate")
async def generate_alerts(
    workspace_id: Optional[str] = Query(None),
    background_tasks: BackgroundTasks = BackgroundTasks(),
    db: Session = Depends(get_db),
    _user: CurrentUser = Depends(require_analyst),   # génération = analyst+
):
    """Trigger alert generation scan for all suppliers."""
    ws_id = uuid.UUID(workspace_id) if workspace_id else None
    result = check_and_generate_alerts(db, workspace_id=ws_id)
    return {"status": "completed", "alerts_generated": result.get("generated", 0), "details": result}


@router.put("/{alert_id}/read")
async def read_alert(alert_id: str, db: Session = Depends(get_db)):
    """Mark an alert as read."""
    try:
        aid = uuid.UUID(alert_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid alert_id")
    success = mark_alert_read(db, alert_id=aid)
    if not success:
        raise HTTPException(status_code=404, detail="Alert not found")
    return {"status": "ok"}


@router.put("/{alert_id}/dismiss")
async def dismiss_alert_endpoint(alert_id: str, db: Session = Depends(get_db)):
    """Dismiss an alert."""
    try:
        aid = uuid.UUID(alert_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid alert_id")
    success = dismiss_alert(db, alert_id=aid)
    if not success:
        raise HTTPException(status_code=404, detail="Alert not found")
    return {"status": "ok"}
