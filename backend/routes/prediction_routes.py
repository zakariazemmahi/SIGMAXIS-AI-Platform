"""
SIGMAXIS — Prediction Routes (Step 4)
ML-powered delay and quality risk prediction endpoints.
"""
import uuid
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from sqlalchemy.orm import Session

# RBAC
try:
    from backend.auth.rbac import require_viewer, require_analyst, CurrentUser
except ImportError:
    from auth.rbac import require_viewer, require_analyst, CurrentUser

try:
    from backend.database import get_db
    from backend.services.prediction_service import (
        train_models, predict_supplier_risk,
        predict_all_suppliers, get_model_info, check_data_sufficiency,
    )
except ImportError:
    from database import get_db
    from services.prediction_service import (
        train_models, predict_supplier_risk,
        predict_all_suppliers, get_model_info, check_data_sufficiency,
    )

router = APIRouter(
    prefix="/api/predictions",
    tags=["Prédictions IA"],
    dependencies=[Depends(require_viewer)],   # lecture = viewer+
)


@router.post("/train")
async def train_prediction_models(
    workspace_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    _user: CurrentUser = Depends(require_analyst),   # entraînement = analyst+
):
    """Train ML models on current data."""
    ws_id = uuid.UUID(workspace_id) if workspace_id else None
    result = train_models(db, workspace_id=ws_id)
    return result


@router.get("/model-info")
async def model_info(workspace_id: Optional[str] = Query(None)):
    """Get information about the currently trained models."""
    ws_id = uuid.UUID(workspace_id) if workspace_id else None
    return get_model_info(workspace_id=ws_id)


@router.get("/sufficiency")
async def data_sufficiency(
    workspace_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """Check if data is sufficient for ML training."""
    ws_id = uuid.UUID(workspace_id) if workspace_id else None
    return check_data_sufficiency(db, workspace_id=ws_id)


@router.get("/suppliers")
async def predict_all(
    workspace_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """Batch risk predictions for all suppliers."""
    ws_id = uuid.UUID(workspace_id) if workspace_id else None
    return predict_all_suppliers(db, workspace_id=ws_id)


@router.get("/suppliers/{supplier_id}")
async def predict_supplier(
    supplier_id: str,
    workspace_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """Predict risk for a specific supplier."""
    try:
        sid = uuid.UUID(supplier_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid supplier_id")
    ws_id = uuid.UUID(workspace_id) if workspace_id else None
    return predict_supplier_risk(db, supplier_id=sid, workspace_id=ws_id)
