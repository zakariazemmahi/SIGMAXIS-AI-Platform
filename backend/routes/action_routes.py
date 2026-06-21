"""
SIGMAXIS — Corrective Action Routes (Step 6)
CRUD for corrective actions with history tracking.
"""
import uuid
from typing import Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

# RBAC
try:
    from backend.auth.rbac import require_viewer, require_analyst, CurrentUser
except ImportError:
    from auth.rbac import require_viewer, require_analyst, CurrentUser

try:
    from backend.database import get_db
    from backend.models_v2 import CorrectiveAction, CorrectiveActionHistory
    from backend.models import Supplier
except ImportError:
    from database import get_db
    from models_v2 import CorrectiveAction, CorrectiveActionHistory
    from models import Supplier

router = APIRouter(
    prefix="/api/actions",
    tags=["Actions Correctives"],
    # Lecture = viewer+ | Écriture (création/changement statut) = analyst+
    # Les routes individuelles surchargent si nécessaire
    dependencies=[Depends(require_viewer)],
)

# ---- Pydantic schemas ----

class ActionCreate(BaseModel):
    supplier_id: str
    workspace_id: Optional[str] = None
    title: str
    description: Optional[str] = None
    action_type: str = "corrective"   # corrective / preventive / improvement
    assigned_to: Optional[str] = None
    assigned_email: Optional[str] = None
    priority: str = "medium"          # low / medium / high / critical
    due_date: Optional[str] = None    # ISO date string
    defect_incident_id: Optional[str] = None
    alert_id: Optional[str] = None


class ActionUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    action_type: Optional[str] = None
    assigned_to: Optional[str] = None
    assigned_email: Optional[str] = None
    priority: Optional[str] = None
    due_date: Optional[str] = None
    closure_notes: Optional[str] = None


class StatusChange(BaseModel):
    new_status: str   # open / in_progress / pending_review / closed
    comment: Optional[str] = None
    changed_by: Optional[str] = None


def _action_to_dict(a: CorrectiveAction) -> dict:
    return {
        "id": str(a.id),
        "workspace_id": str(a.workspace_id) if a.workspace_id else None,
        "supplier_id": str(a.supplier_id),
        "title": a.title,
        "description": a.description,
        "action_type": a.action_type,
        "assigned_to": a.assigned_to,
        "assigned_email": a.assigned_email,
        "status": a.status,
        "priority": a.priority,
        "due_date": a.due_date.isoformat() if a.due_date else None,
        "created_at": a.created_at.isoformat() if a.created_at else None,
        "closed_at": a.closed_at.isoformat() if a.closed_at else None,
        "closure_notes": a.closure_notes,
    }


@router.post("")
async def create_action(
    payload: ActionCreate,
    db: Session = Depends(get_db),
    _user: CurrentUser = Depends(require_analyst),   # création = analyst+
):
    """Create a new corrective action."""
    try:
        supplier_uuid = uuid.UUID(payload.supplier_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid supplier_id")

    from datetime import date
    due = None
    if payload.due_date:
        try:
            due = date.fromisoformat(payload.due_date)
        except ValueError:
            pass

    action = CorrectiveAction(
        supplier_id=supplier_uuid,
        workspace_id=uuid.UUID(payload.workspace_id) if payload.workspace_id else None,
        title=payload.title,
        description=payload.description,
        action_type=payload.action_type,
        assigned_to=payload.assigned_to,
        assigned_email=payload.assigned_email,
        priority=payload.priority,
        due_date=due,
        status="open",
        created_at=datetime.utcnow(),
    )
    db.add(action)
    db.commit()
    db.refresh(action)
    return _action_to_dict(action)


@router.get("")
async def list_actions(
    workspace_id: Optional[str] = Query(None),
    supplier_id: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    priority: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    """List corrective actions with filters."""
    query = db.query(CorrectiveAction).order_by(CorrectiveAction.created_at.desc())
    if workspace_id:
        query = query.filter(
            (CorrectiveAction.workspace_id == uuid.UUID(workspace_id)) | (CorrectiveAction.workspace_id.is_(None))
        )
    if supplier_id:
        query = query.filter(CorrectiveAction.supplier_id == uuid.UUID(supplier_id))
    if status:
        query = query.filter(CorrectiveAction.status == status)
    if priority:
        query = query.filter(CorrectiveAction.priority == priority)
    actions = query.limit(limit).all()
    return {"total": len(actions), "actions": [_action_to_dict(a) for a in actions]}


@router.get("/{action_id}")
async def get_action(action_id: str, db: Session = Depends(get_db)):
    """Get action detail with history."""
    try:
        aid = uuid.UUID(action_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid action_id")
    action = db.query(CorrectiveAction).filter(CorrectiveAction.id == aid).first()
    if not action:
        raise HTTPException(status_code=404, detail="Action not found")
    history = db.query(CorrectiveActionHistory).filter(
        CorrectiveActionHistory.action_id == aid
    ).order_by(CorrectiveActionHistory.created_at.asc()).all()
    result = _action_to_dict(action)
    result["history"] = [
        {
            "id": str(h.id),
            "field_changed": h.field_changed,
            "old_value": h.old_value,
            "new_value": h.new_value,
            "comment": h.comment,
            "created_at": h.created_at.isoformat() if h.created_at else None,
        }
        for h in history
    ]
    return result


@router.put("/{action_id}")
async def update_action(action_id: str, payload: ActionUpdate, db: Session = Depends(get_db)):
    """Update action fields."""
    try:
        aid = uuid.UUID(action_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid action_id")
    action = db.query(CorrectiveAction).filter(CorrectiveAction.id == aid).first()
    if not action:
        raise HTTPException(status_code=404, detail="Action not found")
    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(action, field, value)
    db.commit()
    db.refresh(action)
    return _action_to_dict(action)


@router.put("/{action_id}/status")
async def change_status(
    action_id: str,
    payload: StatusChange,
    db: Session = Depends(get_db),
    _user: CurrentUser = Depends(require_analyst),   # changement statut = analyst+
):
    """Change action status with automatic history entry."""
    try:
        aid = uuid.UUID(action_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid action_id")
    action = db.query(CorrectiveAction).filter(CorrectiveAction.id == aid).first()
    if not action:
        raise HTTPException(status_code=404, detail="Action not found")

    valid_statuses = ["open", "in_progress", "pending_review", "closed"]
    if payload.new_status not in valid_statuses:
        raise HTTPException(status_code=400, detail=f"Invalid status. Must be one of: {valid_statuses}")

    old_status = action.status
    action.status = payload.new_status
    now = datetime.utcnow()

    # Timestamps
    if payload.new_status == "in_progress" and not action.started_at:
        action.started_at = now
    elif payload.new_status == "pending_review" and not action.reviewed_at:
        action.reviewed_at = now
    elif payload.new_status == "closed":
        action.closed_at = now

    # History entry
    hist = CorrectiveActionHistory(
        action_id=aid,
        field_changed="status",
        old_value=old_status,
        new_value=payload.new_status,
        comment=payload.comment,
        created_at=now,
    )
    db.add(hist)
    db.commit()
    db.refresh(action)
    return _action_to_dict(action)


@router.get("/{action_id}/history")
async def get_history(action_id: str, db: Session = Depends(get_db)):
    """Get action change history."""
    try:
        aid = uuid.UUID(action_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid action_id")
    history = db.query(CorrectiveActionHistory).filter(
        CorrectiveActionHistory.action_id == aid
    ).order_by(CorrectiveActionHistory.created_at.asc()).all()
    return [
        {
            "id": str(h.id),
            "field_changed": h.field_changed,
            "old_value": h.old_value,
            "new_value": h.new_value,
            "comment": h.comment,
            "created_at": h.created_at.isoformat() if h.created_at else None,
        }
        for h in history
    ]
