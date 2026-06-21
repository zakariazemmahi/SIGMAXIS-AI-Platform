"""
SIGMAXIS — Engineering Change Routes (Step 7)
Components, design versions, ECN management and timeline.
"""
import uuid
from typing import Optional
from datetime import date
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
    from backend.services.engineering_service import (
        get_or_create_component, create_design_version,
        get_component_versions, get_design_version_timeline,
    )
    from backend.models_v2 import Component, DesignVersion
except ImportError:
    from database import get_db
    from services.engineering_service import (
        get_or_create_component, create_design_version,
        get_component_versions, get_design_version_timeline,
    )
    from models_v2 import Component, DesignVersion

router = APIRouter(
    prefix="/api/engineering",
    tags=["Ingénierie"],
    dependencies=[Depends(require_viewer)],   # lecture = viewer+
)


class ComponentCreate(BaseModel):
    code: str
    name: Optional[str] = None
    description: Optional[str] = None
    supplier_id: Optional[str] = None


class VersionCreate(BaseModel):
    version_code: str
    ecn_number: Optional[str] = None
    effective_date: Optional[str] = None   # ISO date
    change_type: Optional[str] = None      # major / minor / cosmetic
    description: Optional[str] = None
    supplier_id: Optional[str] = None


@router.get("/components")
async def list_components(
    workspace_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """List all components."""
    query = db.query(Component).order_by(Component.code)
    components = query.all()
    return {
        "total": len(components),
        "components": [
            {
                "id": str(c.id),
                "code": c.code,
                "name": c.name,
                "description": c.description,
                "supplier_id": str(c.supplier_id) if c.supplier_id else None,
                "created_at": c.created_at.isoformat() if c.created_at else None,
            }
            for c in components
        ],
    }


@router.post("/components")
async def create_component(
    payload: ComponentCreate,
    db: Session = Depends(get_db),
    _user: CurrentUser = Depends(require_analyst),   # écriture = analyst+
):
    """Create or get a component."""
    component = get_or_create_component(
        db,
        code=payload.code,
        name=payload.name,
    )
    return {
        "id": str(component.id),
        "code": component.code,
        "name": component.name,
    }


@router.get("/components/{component_id}/versions")
async def get_versions(component_id: str, db: Session = Depends(get_db)):
    """Get all design versions for a component."""
    try:
        cid = uuid.UUID(component_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid component_id")
    versions = get_component_versions(db, component_id=cid)
    return {"component_id": component_id, "versions": versions}


@router.post("/components/{component_id}/versions")
async def add_version(
    component_id: str,
    payload: VersionCreate,
    db: Session = Depends(get_db),
    _user: CurrentUser = Depends(require_analyst),   # écriture = analyst+
):
    """Add a new design version to a component."""
    try:
        cid = uuid.UUID(component_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid component_id")

    eff_date = None
    if payload.effective_date:
        try:
            eff_date = date.fromisoformat(payload.effective_date)
        except ValueError:
            pass

    version = create_design_version(
        db,
        component_id=cid,
        version_code=payload.version_code,
        ecn_number=payload.ecn_number,
        effective_date=eff_date,
    )
    return {
        "id": str(version.id),
        "component_id": component_id,
        "version_code": version.version_code,
        "ecn_number": version.ecn_number,
        "effective_date": version.effective_date.isoformat() if version.effective_date else None,
    }


@router.get("/timeline")
async def design_version_timeline(
    supplier_id: Optional[str] = Query(None),
    workspace_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """Get engineering change timeline with quality impact."""
    sup_id = uuid.UUID(supplier_id) if supplier_id else None
    ws_id = uuid.UUID(workspace_id) if workspace_id else None
    timeline = get_design_version_timeline(db, supplier_id=sup_id, workspace_id=ws_id)
    return {"events": timeline}
