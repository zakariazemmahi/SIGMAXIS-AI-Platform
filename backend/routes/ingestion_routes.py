# ingestion_routes.py
"""
SIGMAXIS Platform — Ingestion API Routes

Endpoints for CSV data import with quality gate integration.
Supports incremental and full reload modes with complete traceability.
"""

import uuid
from typing import Optional

from fastapi import APIRouter, UploadFile, File, Form, Depends, HTTPException, Query
from sqlalchemy.orm import Session

# Try both import paths
try:
    from backend.database import get_db
    from backend.services.ingestion_service import (
        ingest_csv,
        get_import_logs,
        get_import_log_detail,
    )
except ImportError:
    from database import get_db
    from services.ingestion_service import (
        ingest_csv,
        get_import_logs,
        get_import_log_detail,
    )


router = APIRouter(prefix="/api/import", tags=["Import & Ingestion"])


# ============================================
# UPLOAD CSV
# ============================================

@router.post("/upload")
async def upload_csv(
    file: UploadFile = File(...),
    mode: str = Form("incremental"),
    workspace_id: Optional[str] = Form(None),
    user_id: Optional[str] = Form(None),
    db: Session = Depends(get_db),
):
    """
    Upload and ingest a CSV file into the platform.

    - **file**: CSV file (comma or semicolon separated)
    - **mode**: 'incremental' (append new rows) or 'full_reload' (replace all workspace data)
    - **workspace_id**: Optional workspace UUID to associate data with
    - **user_id**: Optional user UUID for audit trail

    Returns import stats and data quality report.
    """
    # Validate file type
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")

    allowed_extensions = {".csv", ".txt"}
    ext = "." + file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(allowed_extensions)}"
        )

    # Validate mode
    if mode not in ("incremental", "full_reload"):
        raise HTTPException(
            status_code=400,
            detail=f"Invalid mode '{mode}'. Use 'incremental' or 'full_reload'"
        )

    # Parse optional UUIDs
    ws_id = None
    if workspace_id:
        try:
            ws_id = uuid.UUID(workspace_id)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid workspace_id format")

    u_id = None
    if user_id:
        try:
            u_id = uuid.UUID(user_id)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid user_id format")

    # Read file content
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Empty file")

    # Run ingestion
    result = ingest_csv(
        db=db,
        file_content=content,
        filename=file.filename,
        workspace_id=ws_id,
        user_id=u_id,
        mode=mode,
    )

    if result["status"] == "error":
        raise HTTPException(status_code=422, detail=result.get("message", "Import failed"))

    return result


# ============================================
# IMPORT LOGS
# ============================================

@router.get("/logs")
async def list_import_logs(
    workspace_id: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """
    List import history with stats.

    - **workspace_id**: Optional filter by workspace
    - **limit**: Max number of logs to return (default 50)
    """
    ws_id = None
    if workspace_id:
        try:
            ws_id = uuid.UUID(workspace_id)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid workspace_id format")

    logs = get_import_logs(db=db, workspace_id=ws_id, limit=limit)
    return {"count": len(logs), "logs": logs}


@router.get("/logs/{import_id}")
async def get_import_detail(
    import_id: str,
    db: Session = Depends(get_db),
):
    """
    Get detailed import log including full data quality report.

    - **import_id**: UUID of the import log entry
    """
    try:
        log_uuid = uuid.UUID(import_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid import_id format")

    detail = get_import_log_detail(db=db, import_id=log_uuid)
    if not detail:
        raise HTTPException(status_code=404, detail="Import log not found")

    return detail
