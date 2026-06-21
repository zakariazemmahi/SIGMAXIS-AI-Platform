# engineering_service.py
"""
SIGMAXIS Platform — Engineering Change Tracking Service (Step 7)

Manages components and their design versions (ECN tracking).  Provides:
  • Component get-or-create with deduplication by code
  • Design version creation with effective-date & ECN metadata
  • Timeline view correlating version changes with quality impact
"""

import logging
import uuid
from datetime import date, datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import func, desc, and_
from sqlalchemy.orm import Session

# Dual-path imports
try:
    from backend.models_v2 import (
        Component, DesignVersion, DeliveryRecord, DefectIncident,
    )
except ImportError:
    from models_v2 import (
        Component, DesignVersion, DeliveryRecord, DefectIncident,
    )

logger = logging.getLogger(__name__)


# ============================================
# SERIALISERS
# ============================================

def _component_to_dict(comp: Component) -> Dict[str, Any]:
    """Serialise a Component instance to a plain dictionary."""
    return {
        "id": str(comp.id),
        "code": comp.code,
        "name": comp.name,
        "description": comp.description,
        "current_design_version": comp.current_design_version,
        "category": comp.category,
        "created_at": comp.created_at.isoformat() if comp.created_at else None,
        "updated_at": comp.updated_at.isoformat() if comp.updated_at else None,
    }


def _version_to_dict(ver: DesignVersion) -> Dict[str, Any]:
    """Serialise a DesignVersion instance to a plain dictionary."""
    return {
        "id": str(ver.id),
        "component_id": str(ver.component_id),
        "version_code": ver.version_code,
        "ecn_number": ver.ecn_number,
        "effective_date": ver.effective_date.isoformat() if ver.effective_date else None,
        "description": ver.description,
        "change_type": ver.change_type,
        "created_at": ver.created_at.isoformat() if ver.created_at else None,
    }


# ============================================
# COMPONENT CRUD
# ============================================

def get_or_create_component(
    db: Session,
    code: str,
    name: Optional[str] = None,
    description: Optional[str] = None,
    category: Optional[str] = None,
) -> Component:
    """
    Retrieve an existing component by ``code`` or create a new one.

    Parameters
    ----------
    db : Session
    code : str
        Unique part/component code.
    name : str | None
        Human-readable name (defaults to *code* if absent).
    description : str | None
    category : str | None

    Returns
    -------
    Component
        The existing or newly created component (already committed).
    """
    existing = db.query(Component).filter(Component.code == code).first()
    if existing:
        return existing

    comp = Component(
        code=code,
        name=name or code,
        description=description,
        category=category,
    )
    db.add(comp)
    db.commit()
    db.refresh(comp)
    logger.info("Created component %s (%s).", comp.code, comp.id)
    return comp


def get_components(
    db: Session,
    category: Optional[str] = None,
    limit: int = 100,
) -> List[Dict[str, Any]]:
    """List components with optional category filter."""
    query = db.query(Component)
    if category:
        query = query.filter(Component.category == category)
    comps = query.order_by(Component.code).limit(limit).all()
    return [_component_to_dict(c) for c in comps]


def get_component_by_id(
    db: Session,
    component_id: uuid.UUID,
) -> Optional[Dict[str, Any]]:
    """Return a single component dict or None."""
    comp = db.query(Component).filter(Component.id == component_id).first()
    return _component_to_dict(comp) if comp else None


# ============================================
# DESIGN VERSION CRUD
# ============================================

def create_design_version(
    db: Session,
    component_id: uuid.UUID,
    version_code: str,
    ecn_number: Optional[str] = None,
    effective_date: Optional[date] = None,
    description: Optional[str] = None,
    change_type: Optional[str] = None,
) -> DesignVersion:
    """
    Create a new design version for a component.

    Parameters
    ----------
    db : Session
    component_id : uuid.UUID
    version_code : str
        E.g. "A", "B", "Rev-02".
    ecn_number : str | None
        Engineering Change Notice reference.
    effective_date : date | None
        Defaults to today.
    description : str | None
    change_type : str | None
        E.g. major / minor / cosmetic.

    Returns
    -------
    DesignVersion
    """
    if effective_date is None:
        effective_date = date.today()

    ver = DesignVersion(
        component_id=component_id,
        version_code=version_code,
        ecn_number=ecn_number,
        effective_date=effective_date,
        description=description,
        change_type=change_type,
    )
    db.add(ver)

    # Update the component's current version pointer
    comp = db.query(Component).filter(Component.id == component_id).first()
    if comp:
        comp.current_design_version = version_code

    db.commit()
    db.refresh(ver)
    logger.info(
        "Created design version %s for component %s (ECN: %s).",
        version_code, component_id, ecn_number,
    )
    return ver


def get_component_versions(
    db: Session,
    component_id: uuid.UUID,
) -> List[Dict[str, Any]]:
    """Return all design versions for a component, ordered by effective date."""
    versions = (
        db.query(DesignVersion)
        .filter(DesignVersion.component_id == component_id)
        .order_by(DesignVersion.effective_date)
        .all()
    )
    return [_version_to_dict(v) for v in versions]


# ============================================
# TIMELINE — VERSION CHANGES + QUALITY IMPACT
# ============================================

def get_design_version_timeline(
    db: Session,
    supplier_id: Optional[uuid.UUID] = None,
    workspace_id: Optional[uuid.UUID] = None,
    limit: int = 50,
) -> List[Dict[str, Any]]:
    """
    Build a timeline of design-version changes with associated quality
    impact metrics (defect count / PPM) in the 30 days following each
    version's effective date.

    Parameters
    ----------
    db : Session
    supplier_id : uuid.UUID | None
        Optionally scope to deliveries from a single supplier.
    workspace_id : uuid.UUID | None
        Optionally scope to a workspace.
    limit : int
        Max timeline entries.

    Returns
    -------
    list[dict]
        Each entry contains version info plus ``defects_after`` and
        ``ppm_after`` quality-impact fields.
    """
    versions = (
        db.query(DesignVersion)
        .join(Component, DesignVersion.component_id == Component.id)
        .order_by(desc(DesignVersion.effective_date))
        .limit(limit)
        .all()
    )

    timeline: List[Dict[str, Any]] = []

    for ver in versions:
        entry = _version_to_dict(ver)
        entry["component_code"] = ver.component.code if ver.component else None
        entry["component_name"] = ver.component.name if ver.component else None

        # Quality impact: defects in the 30 days following effective_date
        if ver.effective_date:
            start = ver.effective_date
            end = date(start.year, start.month, start.day)
            from datetime import timedelta
            end = start + timedelta(days=30)

            defect_filters = [
                DefectIncident.component_id == ver.component_id,
                DefectIncident.created_at >= datetime.combine(start, datetime.min.time()),
                DefectIncident.created_at <= datetime.combine(end, datetime.max.time()),
            ]
            if supplier_id:
                defect_filters.append(DefectIncident.supplier_id == supplier_id)
            if workspace_id:
                defect_filters.append(DefectIncident.workspace_id == workspace_id)

            defect_count = (
                db.query(func.count(DefectIncident.id))
                .filter(*defect_filters)
                .scalar()
            ) or 0

            total_inspected = (
                db.query(func.sum(DefectIncident.qty_inspected))
                .filter(*defect_filters)
                .scalar()
            ) or 0
            total_defective = (
                db.query(func.sum(DefectIncident.qty_defective))
                .filter(*defect_filters)
                .scalar()
            ) or 0

            ppm_after = (
                round((total_defective / total_inspected) * 1_000_000, 2)
                if total_inspected > 0
                else None
            )

            entry["defects_after"] = defect_count
            entry["ppm_after"] = ppm_after
        else:
            entry["defects_after"] = None
            entry["ppm_after"] = None

        timeline.append(entry)

    return timeline
