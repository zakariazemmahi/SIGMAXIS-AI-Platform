# models_v2.py
"""
SIGMAXIS Platform — Extended SQLAlchemy Models (v2)

This module defines all the domain models for the SIGMAXIS supplier-performance
management platform.  Models cover:

  • Components & Design Versions – part catalogue with ECN tracking
  • Delivery Records          – planned vs. actual delivery tracking
  • Defect Incidents          – quality events linked to deliveries
  • Import Logs               – audit trail for CSV / Excel uploads
  • KPI Definitions           – configurable metric catalogue
  • Alerts                    – threshold-breach and prediction-risk alerts
  • Corrective Actions        – CAPA workflow with full status history
  • PFMEA Records             – Process FMEA with auto-updated RPN

All models inherit from ``backend.database.Base`` and use PostgreSQL UUID
primary keys with ``uuid.uuid4`` defaults.  Timestamps use
``datetime.utcnow``.  Computed fields (delay_days, rpn, ppm) are calculated
in Python — **not** via SQL ``GENERATED ALWAYS AS``.
"""

import uuid
from datetime import datetime
from enum import Enum

from sqlalchemy import (
    Column, String, Integer, Float, DateTime, Date, ForeignKey,
    Text, Boolean, JSON, UniqueConstraint,
    Enum as SQLEnum,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

# Try both import paths for flexibility
try:
    from backend.database import Base
except ImportError:
    from database import Base


# ============================================
# ENUMS
# ============================================

class CauseCategory(str, Enum):
    """Root-cause taxonomy used across deliveries and defects."""
    transport = "transport"
    capacity = "capacity"
    process_change = "process_change"
    material = "material"
    strike = "strike"
    weather = "weather"
    backlog = "backlog"
    tooling = "tooling"
    human_error = "human_error"
    supplier_tier2 = "supplier_tier2"
    documentation = "documentation"
    packaging = "packaging"
    contamination = "contamination"
    measurement = "measurement"
    other = "other"


class SeverityLevel(str, Enum):
    """Defect severity classification."""
    minor = "minor"
    major = "major"
    critical = "critical"


class ActionStatus(str, Enum):
    """Lifecycle status for corrective actions."""
    open = "open"
    in_progress = "in_progress"
    pending_review = "pending_review"
    closed = "closed"


class ActionType(str, Enum):
    """Classification of corrective / preventive actions."""
    corrective = "corrective"
    preventive = "preventive"
    improvement = "improvement"


# ============================================
# COMPONENT MODEL
# ============================================

class Component(Base):
    """
    A manufactured or purchased part tracked by the platform.
    Each component may have multiple design versions and is referenced
    by delivery records, defect incidents, and PFMEA records.
    """
    __tablename__ = "components"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code = Column(String(100), unique=True, nullable=False, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    current_design_version = Column(String(50), nullable=True)
    category = Column(String(100), nullable=True)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    design_versions = relationship("DesignVersion", back_populates="component", cascade="all, delete-orphan")
    delivery_records = relationship("DeliveryRecord", back_populates="component")
    defect_incidents = relationship("DefectIncident", back_populates="component")
    pfmea_records = relationship("PFMEARecord", back_populates="component")

    def __repr__(self):
        return f"<Component(id={self.id}, code='{self.code}', name='{self.name}')>"


# ============================================
# DESIGN VERSION MODEL
# ============================================

class DesignVersion(Base):
    """
    Tracks ECN-driven design revisions for a component.
    The pair (component_id, version_code) is unique.
    """
    __tablename__ = "design_versions"
    __table_args__ = (
        UniqueConstraint("component_id", "version_code", name="uq_component_version"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    component_id = Column(UUID(as_uuid=True), ForeignKey("components.id"), nullable=False)
    version_code = Column(String(50), nullable=False)
    ecn_number = Column(String(100), nullable=True)
    effective_date = Column(Date, nullable=False)
    description = Column(Text, nullable=True)
    change_type = Column(String(50), nullable=True)  # major / minor / cosmetic
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)

    # Relationships
    component = relationship("Component", back_populates="design_versions")

    def __repr__(self):
        return f"<DesignVersion(id={self.id}, version_code='{self.version_code}')>"


# ============================================
# DELIVERY RECORD MODEL
# ============================================

class DeliveryRecord(Base):
    """
    Records a single planned (and optionally fulfilled) delivery from a
    supplier.  ``delay_days`` is computed in Python, not via a SQL generated
    column.
    """
    __tablename__ = "delivery_records"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    supplier_id = Column(UUID(as_uuid=True), ForeignKey("suppliers.id"), nullable=False)
    component_id = Column(UUID(as_uuid=True), ForeignKey("components.id"), nullable=True)
    design_version_id = Column(UUID(as_uuid=True), ForeignKey("design_versions.id"), nullable=True)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("workspaces.id"), nullable=True)
    order_reference = Column(String(100), nullable=True)
    planned_date = Column(Date, nullable=False)
    actual_date = Column(Date, nullable=True)
    qty_planned = Column(Integer, default=1, nullable=False)
    qty_delivered = Column(Integer, nullable=True)
    status = Column(String(20), default="pending")  # pending / on_time / late / early
    delay_days = Column(Integer, nullable=True)  # computed in Python
    period = Column(String(20), nullable=True)  # YYYY-MM format
    cause_category = Column(SQLEnum(CauseCategory), nullable=True)
    cause_text = Column(Text, nullable=True)
    import_batch_id = Column(UUID(as_uuid=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)

    # Relationships
    supplier = relationship("Supplier", backref="delivery_records")
    component = relationship("Component", back_populates="delivery_records")
    design_version = relationship("DesignVersion", backref="delivery_records")
    defect_incidents = relationship("DefectIncident", back_populates="delivery_record")

    def __repr__(self):
        return f"<DeliveryRecord(id={self.id}, supplier_id={self.supplier_id}, status='{self.status}')>"


# ============================================
# DEFECT INCIDENT MODEL
# ============================================

class DefectIncident(Base):
    """
    A quality event (non-conformance) raised against a supplier delivery.
    ``ppm`` is computed in Python as ``(qty_defective / qty_inspected) * 1_000_000``.
    """
    __tablename__ = "defect_incidents"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    supplier_id = Column(UUID(as_uuid=True), ForeignKey("suppliers.id"), nullable=False)
    component_id = Column(UUID(as_uuid=True), ForeignKey("components.id"), nullable=True)
    design_version_id = Column(UUID(as_uuid=True), ForeignKey("design_versions.id"), nullable=True)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("workspaces.id"), nullable=True)
    delivery_record_id = Column(UUID(as_uuid=True), ForeignKey("delivery_records.id"), nullable=True)
    defect_type = Column(String(100), nullable=True)
    defect_code = Column(String(50), nullable=True)
    severity = Column(SQLEnum(SeverityLevel), default=SeverityLevel.minor)
    qty_defective = Column(Integer, default=1)
    qty_inspected = Column(Integer, nullable=True)
    ppm = Column(Float, nullable=True)  # computed in Python
    cause_category = Column(SQLEnum(CauseCategory), nullable=True)
    cause_text = Column(Text, nullable=True)
    detection_method = Column(String(100), nullable=True)
    containment_action = Column(Text, nullable=True)
    period = Column(String(20), nullable=True)
    is_recurrence = Column(Boolean, default=False)
    import_batch_id = Column(UUID(as_uuid=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)

    # Relationships
    supplier = relationship("Supplier", backref="defect_incidents")
    component = relationship("Component", back_populates="defect_incidents")
    design_version = relationship("DesignVersion", backref="defect_incidents")
    delivery_record = relationship("DeliveryRecord", back_populates="defect_incidents")
    corrective_actions = relationship("CorrectiveAction", back_populates="defect_incident")

    def __repr__(self):
        return f"<DefectIncident(id={self.id}, defect_type='{self.defect_type}', severity={self.severity})>"


# ============================================
# IMPORT LOG MODEL
# ============================================

class ImportLog(Base):
    """
    Audit record for every CSV / Excel import operation.
    Captures row-level stats and an optional quality report.
    """
    __tablename__ = "import_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("workspaces.id"), nullable=True)
    user_id = Column(UUID(as_uuid=True), nullable=True)
    filename = Column(String(255), nullable=False)
    mode = Column(String(20), nullable=False)  # incremental / full_reload
    row_count = Column(Integer, default=0)
    rows_inserted = Column(Integer, default=0)
    rows_skipped = Column(Integer, default=0)
    rows_with_errors = Column(Integer, default=0)
    anomalies_detected = Column(Integer, default=0)
    quality_report = Column(JSON, nullable=True)
    dataset_version = Column(Integer, default=1)
    status = Column(String(20), default="completed")
    started_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    def __repr__(self):
        return f"<ImportLog(id={self.id}, filename='{self.filename}', status='{self.status}')>"


# ============================================
# KPI DEFINITION MODEL
# ============================================

class KPIDefinition(Base):
    """
    Configurable metric catalogue.  System-level KPIs (``is_system=True``)
    ship with the platform; user-created KPIs can extend the catalogue.
    """
    __tablename__ = "kpi_definitions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(100), nullable=False, unique=True)
    display_name = Column(String(200), nullable=True)
    description = Column(Text, nullable=True)
    category = Column(String(50), nullable=True)  # delivery / quality / cost / custom
    formula_type = Column(String(50), nullable=False)  # built_in / expression / aggregation
    formula = Column(Text, nullable=True)
    aggregation_rule = Column(String(50), nullable=True)  # avg / sum / count / min / max / rate
    target_field = Column(String(100), nullable=True)
    unit = Column(String(20), default="%")
    decimal_places = Column(Integer, default=2)
    threshold_warning = Column(Float, nullable=True)
    threshold_critical = Column(Float, nullable=True)
    is_system = Column(Boolean, default=False)
    is_enabled = Column(Boolean, default=True)
    created_by = Column(UUID(as_uuid=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)

    def __repr__(self):
        return f"<KPIDefinition(id={self.id}, name='{self.name}')>"


# ============================================
# ALERT MODEL
# ============================================

class Alert(Base):
    """
    Platform alert raised when a KPI breaches a threshold, a prediction
    model flags a risk, or a data-quality issue is detected.
    """
    __tablename__ = "alerts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("workspaces.id"), nullable=True)
    supplier_id = Column(UUID(as_uuid=True), ForeignKey("suppliers.id"), nullable=True)
    kpi_name = Column(String(100), nullable=True)
    alert_type = Column(String(50), nullable=True)  # threshold_breach / prediction_risk / data_quality
    severity = Column(String(20), nullable=True)  # info / warning / critical
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=True)
    current_value = Column(Float, nullable=True)
    threshold_value = Column(Float, nullable=True)
    is_read = Column(Boolean, default=False)
    is_dismissed = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)

    # Relationships
    corrective_actions = relationship("CorrectiveAction", back_populates="alert")

    def __repr__(self):
        return f"<Alert(id={self.id}, title='{self.title}', severity='{self.severity}')>"

    def to_dict(self):
        """Serialise the alert to a plain dictionary."""
        return {
            "id": str(self.id),
            "workspace_id": str(self.workspace_id) if self.workspace_id else None,
            "supplier_id": str(self.supplier_id) if self.supplier_id else None,
            "kpi_name": self.kpi_name,
            "alert_type": self.alert_type,
            "severity": self.severity,
            "title": self.title,
            "message": self.message,
            "current_value": self.current_value,
            "threshold_value": self.threshold_value,
            "is_read": self.is_read,
            "is_dismissed": self.is_dismissed,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


# ============================================
# CORRECTIVE ACTION MODEL
# ============================================

class CorrectiveAction(Base):
    """
    CAPA (Corrective And Preventive Action) record linked to a defect
    incident and / or an alert.  Full lifecycle tracked via the companion
    ``CorrectiveActionHistory`` model.
    """
    __tablename__ = "corrective_actions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("workspaces.id"), nullable=True)
    supplier_id = Column(UUID(as_uuid=True), ForeignKey("suppliers.id"), nullable=False)
    defect_incident_id = Column(UUID(as_uuid=True), ForeignKey("defect_incidents.id"), nullable=True)
    alert_id = Column(UUID(as_uuid=True), ForeignKey("alerts.id"), nullable=True)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    action_type = Column(SQLEnum(ActionType), nullable=True)
    assigned_to = Column(String(255), nullable=True)
    assigned_email = Column(String(255), nullable=True)
    status = Column(SQLEnum(ActionStatus), default=ActionStatus.open)
    priority = Column(String(20), default="medium")
    due_date = Column(Date, nullable=True)
    created_by = Column(UUID(as_uuid=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    assigned_at = Column(DateTime(timezone=True), nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    closed_at = Column(DateTime(timezone=True), nullable=True)
    closed_by = Column(UUID(as_uuid=True), nullable=True)
    closure_notes = Column(Text, nullable=True)

    # Relationships
    supplier = relationship("Supplier", backref="corrective_actions")
    defect_incident = relationship("DefectIncident", back_populates="corrective_actions")
    alert = relationship("Alert", back_populates="corrective_actions")
    history = relationship("CorrectiveActionHistory", back_populates="action", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<CorrectiveAction(id={self.id}, title='{self.title}', status={self.status})>"

    def to_dict(self):
        """Serialise the corrective action to a plain dictionary."""
        return {
            "id": str(self.id),
            "workspace_id": str(self.workspace_id) if self.workspace_id else None,
            "supplier_id": str(self.supplier_id) if self.supplier_id else None,
            "defect_incident_id": str(self.defect_incident_id) if self.defect_incident_id else None,
            "alert_id": str(self.alert_id) if self.alert_id else None,
            "title": self.title,
            "description": self.description,
            "action_type": self.action_type.value if self.action_type else None,
            "assigned_to": self.assigned_to,
            "assigned_email": self.assigned_email,
            "status": self.status.value if self.status else None,
            "priority": self.priority,
            "due_date": self.due_date.isoformat() if self.due_date else None,
            "created_by": str(self.created_by) if self.created_by else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "assigned_at": self.assigned_at.isoformat() if self.assigned_at else None,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "reviewed_at": self.reviewed_at.isoformat() if self.reviewed_at else None,
            "closed_at": self.closed_at.isoformat() if self.closed_at else None,
            "closed_by": str(self.closed_by) if self.closed_by else None,
            "closure_notes": self.closure_notes,
        }


# ============================================
# CORRECTIVE ACTION HISTORY MODEL
# ============================================

class CorrectiveActionHistory(Base):
    """
    Immutable audit-log entry for every field change on a
    ``CorrectiveAction``.
    """
    __tablename__ = "corrective_action_history"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    action_id = Column(UUID(as_uuid=True), ForeignKey("corrective_actions.id"), nullable=False)
    changed_by = Column(UUID(as_uuid=True), nullable=True)
    field_changed = Column(String(100), nullable=True)
    old_value = Column(Text, nullable=True)
    new_value = Column(Text, nullable=True)
    comment = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)

    # Relationships
    action = relationship("CorrectiveAction", back_populates="history")

    def __repr__(self):
        return f"<CorrectiveActionHistory(id={self.id}, action_id={self.action_id}, field='{self.field_changed}')>"


# ============================================
# PFMEA RECORD MODEL
# ============================================

class PFMEARecord(Base):
    """
    Process Failure Mode and Effects Analysis record.
    ``rpn`` (Risk Priority Number) is computed in Python as
    ``severity_score * occurrence_score * detection_score``.
    """
    __tablename__ = "pfmea_records"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    component_id = Column(UUID(as_uuid=True), ForeignKey("components.id"), nullable=True)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("workspaces.id"), nullable=True)
    process_step = Column(String(255), nullable=True)
    failure_mode = Column(String(255), nullable=True)
    failure_effect = Column(Text, nullable=True)
    severity_score = Column(Integer, nullable=True)   # 1-10
    occurrence_score = Column(Integer, nullable=True)  # 1-10
    detection_score = Column(Integer, nullable=True)   # 1-10
    rpn = Column(Integer, nullable=True)  # computed in Python as S * O * D
    current_controls = Column(Text, nullable=True)
    recommended_action = Column(Text, nullable=True)
    auto_updated = Column(Boolean, default=False)
    last_auto_update = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    component = relationship("Component", back_populates="pfmea_records")

    def __repr__(self):
        return f"<PFMEARecord(id={self.id}, failure_mode='{self.failure_mode}', rpn={self.rpn})>"
