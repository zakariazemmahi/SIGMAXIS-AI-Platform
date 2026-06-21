# ingestion_service.py
"""
SIGMAXIS Platform — CSV Ingestion Service

Handles CSV file ingestion with:
- Auto-detection of separator (comma vs semicolon)
- Flexible column mapping (aliases for common header names)
- Incremental mode (append new rows, skip duplicates)
- Full reload mode (clear workspace data, re-insert all)
- Import traceability via ImportLog records
- Automatic computation of delay_days, status, period, PPM
"""

import uuid
import io
from datetime import datetime, date
from typing import Optional, Tuple, List, Dict, Any

import pandas as pd
import numpy as np
from sqlalchemy.orm import Session

# Try both import paths
try:
    from backend.models import Supplier
    from backend.models_v2 import (
        DeliveryRecord, DefectIncident, ImportLog,
        CauseCategory, SeverityLevel,
    )
except ImportError:
    from models import Supplier
    from models_v2 import (
        DeliveryRecord, DefectIncident, ImportLog,
        CauseCategory, SeverityLevel,
    )


# ============================================
# COLUMN MAPPING ALIASES
# ============================================

# Maps common CSV header names → our standard field names
COLUMN_ALIASES = {
    # Supplier
    "supplier": "supplier",
    "supplier_name": "supplier",
    "fournisseur": "supplier",
    "nom_fournisseur": "supplier",
    "vendor": "supplier",
    "supplier_id": "supplier",

    # Component / Reference
    "component": "component",
    "reference": "component",
    "ref": "component",
    "part": "component",
    "composant": "component",
    "référence": "component",
    "part_number": "component",

    # Planned date
    "date_promised": "planned_date",
    "planned_date": "planned_date",
    "date_prevue": "planned_date",
    "date_prévue": "planned_date",
    "due_date": "planned_date",
    "expected_date": "planned_date",
    "date_commande": "planned_date",

    # Actual date
    "date_delivered": "actual_date",
    "actual_date": "actual_date",
    "date_reelle": "actual_date",
    "date_réelle": "actual_date",
    "delivery_date": "actual_date",
    "date_livraison": "actual_date",
    "received_date": "actual_date",

    # Quantities
    "qty_planned": "qty_planned",
    "quantity_planned": "qty_planned",
    "qte_prevue": "qty_planned",
    "qty_ordered": "qty_planned",
    "quantity": "qty_planned",
    "quantite": "qty_planned",

    "qty_delivered": "qty_delivered",
    "quantity_delivered": "qty_delivered",
    "qte_livree": "qty_delivered",
    "qty_received": "qty_delivered",
    "qte_recue": "qty_delivered",

    # Order reference
    "order_reference": "order_reference",
    "order_ref": "order_reference",
    "po_number": "order_reference",
    "commande": "order_reference",
    "num_commande": "order_reference",

    # Defects (float rate)
    "defects": "defect_rate",
    "defect_rate": "defect_rate",
    "taux_defaut": "defect_rate",

    # Defect details
    "defect_type": "defect_type",
    "type_defaut": "defect_type",
    "defect_code": "defect_code",
    "code_defaut": "defect_code",

    "severity": "severity",
    "severite": "severity",
    "sévérité": "severity",

    "qty_defective": "qty_defective",
    "defective_count": "qty_defective",
    "nb_defectueux": "qty_defective",

    "qty_inspected": "qty_inspected",
    "inspected_count": "qty_inspected",
    "nb_inspectes": "qty_inspected",

    # Cause context
    "cause_category": "cause_category",
    "cause": "cause_category",
    "root_cause": "cause_category",
    "cause_presumee": "cause_category",

    "cause_text": "cause_text",
    "cause_detail": "cause_text",
    "cause_description": "cause_text",
    "commentaire": "cause_text",

    # Status
    "status": "status",
    "statut": "status",

    # Design version
    "design_version": "design_version",
    "version": "design_version",
    "revision": "design_version",
    "rev": "design_version",
    "ecn": "design_version",

    # Detection method (for defects)
    "detection_method": "detection_method",
    "methode_detection": "detection_method",
}

# Valid cause categories for mapping
VALID_CAUSES = {c.value for c in CauseCategory}


# ============================================
# SEPARATOR DETECTION
# ============================================

def detect_separator(content: str) -> str:
    """
    Auto-detect CSV separator by counting occurrences in the first few lines.
    Returns ',' or ';'.
    """
    lines = content.split("\n")[:5]
    sample = "\n".join(lines)
    comma_count = sample.count(",")
    semicolon_count = sample.count(";")
    return ";" if semicolon_count > comma_count else ","


# ============================================
# COLUMN MAPPER
# ============================================

def map_columns(df: pd.DataFrame) -> Tuple[pd.DataFrame, List[str]]:
    """
    Map CSV column headers to standard field names using COLUMN_ALIASES.
    Returns (mapped_df, list_of_unmapped_columns).
    """
    mapped = {}
    unmapped = []

    for col in df.columns:
        normalized = col.strip().lower().replace(" ", "_").replace("-", "_")
        if normalized in COLUMN_ALIASES:
            mapped[col] = COLUMN_ALIASES[normalized]
        else:
            unmapped.append(col)

    df_mapped = df.rename(columns=mapped)
    return df_mapped, unmapped


# ============================================
# DATE PARSER
# ============================================

def parse_date(value) -> Optional[date]:
    """
    Parse a date value from various formats.
    Returns None if unparseable.
    """
    if pd.isna(value) or value is None or str(value).strip() == "":
        return None

    if isinstance(value, (datetime, date)):
        return value if isinstance(value, date) else value.date()

    str_val = str(value).strip()
    formats = [
        "%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y",
        "%Y/%m/%d", "%d-%m-%Y", "%m-%d-%Y",
        "%d.%m.%Y", "%Y.%m.%d",
        "%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M:%S",
    ]
    for fmt in formats:
        try:
            return datetime.strptime(str_val, fmt).date()
        except ValueError:
            continue

    # Last resort: pandas
    try:
        return pd.to_datetime(str_val).date()
    except Exception:
        return None


# ============================================
# CAUSE CATEGORY MAPPER
# ============================================

def map_cause_category(value) -> Optional[CauseCategory]:
    """Map a string value to a CauseCategory enum, supporting French aliases."""
    if pd.isna(value) or value is None:
        return None
    normalized = str(value).strip().lower().replace(" ", "_").replace("-", "_")

    # Direct match
    if normalized in VALID_CAUSES:
        return CauseCategory(normalized)

    # French → English alias mapping
    FRENCH_CAUSE_ALIASES = {
        "capacité": "capacity",
        "capacite": "capacity",
        "matière": "material",
        "matiere": "material",
        "changement_process": "process_change",
        "changement_de_process": "process_change",
        "grève": "strike",
        "greve": "strike",
        "météo": "weather",
        "meteo": "weather",
        "erreur_humaine": "human_error",
        "erreur_operateur": "human_error",
        "fournisseur_rang_2": "supplier_tier2",
        "sous_traitant": "supplier_tier2",
        "emballage": "packaging",
        "conditionnement": "packaging",
        "mesure": "measurement",
        "metrologie": "measurement",
        "outillage": "tooling",
        "outil": "tooling",
        "documentation": "documentation",
        "contamination": "contamination",
        "autre": "other",
    }

    if normalized in FRENCH_CAUSE_ALIASES:
        return CauseCategory(FRENCH_CAUSE_ALIASES[normalized])

    # Partial matching fallback
    for cause in VALID_CAUSES:
        if cause in normalized or normalized in cause:
            return CauseCategory(cause)
    for fr_key, en_val in FRENCH_CAUSE_ALIASES.items():
        if fr_key in normalized or normalized in fr_key:
            return CauseCategory(en_val)

    return CauseCategory.other


# ============================================
# SEVERITY MAPPER
# ============================================

def map_severity(value) -> SeverityLevel:
    """Map a string value to SeverityLevel enum."""
    if pd.isna(value) or value is None:
        return SeverityLevel.minor
    normalized = str(value).strip().lower()
    mapping = {
        "minor": SeverityLevel.minor,
        "mineur": SeverityLevel.minor,
        "low": SeverityLevel.minor,
        "major": SeverityLevel.major,
        "majeur": SeverityLevel.major,
        "medium": SeverityLevel.major,
        "critical": SeverityLevel.critical,
        "critique": SeverityLevel.critical,
        "high": SeverityLevel.critical,
    }
    return mapping.get(normalized, SeverityLevel.minor)


# ============================================
# CORE INGESTION SERVICE
# ============================================

def get_or_create_supplier(db: Session, name: str) -> Supplier:
    """
    Look up a supplier by name. Create a new one if not found.
    Returns the Supplier ORM instance.
    """
    supplier = db.query(Supplier).filter(Supplier.name == name).first()
    if not supplier:
        supplier = Supplier(name=name)
        db.add(supplier)
        db.flush()  # Get the ID without committing
    return supplier


def compute_row_fields(row: Dict[str, Any]) -> Dict[str, Any]:
    """
    Compute derived fields for a single row:
    - delay_days from planned_date and actual_date
    - status from delay_days
    - period from planned_date (YYYY-MM)
    - ppm from qty_defective and qty_inspected
    """
    result = {}

    planned = row.get("planned_date")
    actual = row.get("actual_date")

    # delay_days
    if planned and actual:
        delta = (actual - planned).days
        result["delay_days"] = delta
        # status
        if delta < 0:
            result["status"] = "early"
        elif delta == 0:
            result["status"] = "on_time"
        else:
            result["status"] = "late"
    else:
        result["delay_days"] = None
        result["status"] = "pending"

    # period
    if planned:
        result["period"] = planned.strftime("%Y-%m")
    else:
        result["period"] = None

    # PPM
    qty_def = row.get("qty_defective")
    qty_insp = row.get("qty_inspected")
    if qty_def is not None and qty_insp is not None and qty_insp > 0:
        result["ppm"] = (qty_def / qty_insp) * 1_000_000
    else:
        result["ppm"] = None

    return result


def ingest_csv(
    db: Session,
    file_content: bytes,
    filename: str,
    workspace_id: Optional[uuid.UUID] = None,
    user_id: Optional[uuid.UUID] = None,
    mode: str = "incremental",
) -> Dict[str, Any]:
    """
    Main ingestion function. Reads a CSV file, maps columns,
    creates DeliveryRecord and DefectIncident entries.

    Args:
        db: SQLAlchemy session
        file_content: Raw CSV bytes
        filename: Original filename
        workspace_id: Optional workspace UUID
        user_id: Optional user UUID
        mode: 'incremental' (append) or 'full_reload' (replace)

    Returns:
        Dict with import stats and quality report
    """
    import_id = uuid.uuid4()
    started_at = datetime.utcnow()

    # --- Create ImportLog entry (in_progress) ---
    import_log = ImportLog(
        id=import_id,
        workspace_id=workspace_id,
        user_id=user_id,
        filename=filename,
        mode=mode,
        status="in_progress",
        started_at=started_at,
    )
    db.add(import_log)
    db.flush()

    try:
        # --- Decode and detect separator ---
        try:
            text = file_content.decode("utf-8")
        except UnicodeDecodeError:
            text = file_content.decode("latin-1")

        separator = detect_separator(text)

        # --- Parse CSV ---
        df = pd.read_csv(io.StringIO(text), sep=separator, dtype=str)
        df = df.dropna(how="all")  # Drop fully empty rows

        if df.empty:
            import_log.status = "failed"
            import_log.completed_at = datetime.utcnow()
            import_log.quality_report = {"error": "Empty CSV file"}
            db.commit()
            return {"status": "error", "message": "Empty CSV file", "import_id": str(import_id)}

        # --- Map columns ---
        df, unmapped_cols = map_columns(df)
        import_log.row_count = len(df)

        # --- Determine dataset version ---
        if workspace_id:
            prev_imports = db.query(ImportLog).filter(
                ImportLog.workspace_id == workspace_id,
                ImportLog.status == "completed"
            ).count()
            import_log.dataset_version = prev_imports + 1
        else:
            import_log.dataset_version = 1

        # --- Full reload: clear existing workspace data ---
        if mode == "full_reload" and workspace_id:
            db.query(DefectIncident).filter(
                DefectIncident.workspace_id == workspace_id
            ).delete(synchronize_session=False)
            db.query(DeliveryRecord).filter(
                DeliveryRecord.workspace_id == workspace_id
            ).delete(synchronize_session=False)
            db.flush()

        # --- Process rows ---
        rows_inserted = 0
        rows_skipped = 0
        rows_with_errors = 0
        anomalies = []
        supplier_cache = {}  # name -> Supplier

        has_delivery_data = "planned_date" in df.columns
        has_defect_data = any(
            col in df.columns
            for col in ["defect_rate", "defect_type", "qty_defective", "defect_code"]
        )

        for idx, row_data in df.iterrows():
            row_num = idx + 2  # +2 because header is row 1, and idx is 0-based
            try:
                row = row_data.to_dict()

                # --- Supplier (required) ---
                supplier_name = str(row.get("supplier", "")).strip()
                if not supplier_name or supplier_name == "nan":
                    anomalies.append({
                        "row": row_num,
                        "field": "supplier",
                        "issue": "missing_critical_field",
                        "severity": "error",
                        "message": "Missing supplier name",
                    })
                    rows_with_errors += 1
                    continue

                if supplier_name not in supplier_cache:
                    supplier_cache[supplier_name] = get_or_create_supplier(db, supplier_name)
                supplier = supplier_cache[supplier_name]

                # --- Parse dates ---
                planned_date = parse_date(row.get("planned_date")) if "planned_date" in row else None
                actual_date = parse_date(row.get("actual_date")) if "actual_date" in row else None

                # Validate dates
                if has_delivery_data and not planned_date:
                    anomalies.append({
                        "row": row_num,
                        "field": "planned_date",
                        "issue": "invalid_date_format",
                        "severity": "error",
                        "message": f"Cannot parse planned_date: {row.get('planned_date')}",
                    })
                    rows_with_errors += 1
                    continue

                # Flag incoherent dates (actual < planned = early delivery, just flag)
                if planned_date and actual_date and actual_date < planned_date:
                    anomalies.append({
                        "row": row_num,
                        "field": "actual_date",
                        "issue": "early_delivery",
                        "severity": "info",
                        "message": f"Actual date ({actual_date}) is before planned date ({planned_date})",
                    })

                # --- Parse quantities ---
                qty_planned = _safe_int(row.get("qty_planned"), default=1)
                qty_delivered = _safe_int(row.get("qty_delivered"))

                if qty_planned is not None and qty_planned < 0:
                    anomalies.append({
                        "row": row_num,
                        "field": "qty_planned",
                        "issue": "out_of_range",
                        "severity": "warning",
                        "message": f"Negative quantity planned: {qty_planned}",
                    })

                # --- Parse cause context ---
                cause_cat = map_cause_category(row.get("cause_category"))
                cause_text = str(row.get("cause_text", "")).strip() if row.get("cause_text") else None
                if cause_text == "nan":
                    cause_text = None

                # --- Order reference ---
                order_ref = str(row.get("order_reference", "")).strip() if row.get("order_reference") else None
                if order_ref == "nan":
                    order_ref = None

                # --- Compute derived fields ---
                computed = compute_row_fields({
                    "planned_date": planned_date,
                    "actual_date": actual_date,
                    "qty_defective": _safe_int(row.get("qty_defective")),
                    "qty_inspected": _safe_int(row.get("qty_inspected")),
                })

                # --- Check duplicates in incremental mode ---
                if mode == "incremental" and planned_date:
                    existing = db.query(DeliveryRecord).filter(
                        DeliveryRecord.supplier_id == supplier.id,
                        DeliveryRecord.planned_date == planned_date,
                        DeliveryRecord.order_reference == order_ref,
                    )
                    if workspace_id:
                        existing = existing.filter(DeliveryRecord.workspace_id == workspace_id)
                    if existing.first():
                        rows_skipped += 1
                        continue

                # --- Create DeliveryRecord ---
                delivery_record = None
                if has_delivery_data and planned_date:
                    delivery_record = DeliveryRecord(
                        supplier_id=supplier.id,
                        workspace_id=workspace_id,
                        order_reference=order_ref,
                        planned_date=planned_date,
                        actual_date=actual_date,
                        qty_planned=qty_planned or 1,
                        qty_delivered=qty_delivered,
                        status=computed["status"],
                        delay_days=computed["delay_days"],
                        period=computed["period"],
                        cause_category=cause_cat,
                        cause_text=cause_text,
                        import_batch_id=import_id,
                    )
                    db.add(delivery_record)
                    db.flush()

                # --- Create DefectIncident (if defect data present) ---
                defect_rate = _safe_float(row.get("defect_rate"))
                qty_defective = _safe_int(row.get("qty_defective"))
                qty_inspected = _safe_int(row.get("qty_inspected"))

                # Create defect if: explicit defect data OR defect_rate > 0
                create_defect = False
                if qty_defective is not None and qty_defective > 0:
                    create_defect = True
                elif defect_rate is not None and defect_rate > 0:
                    create_defect = True
                    # Convert defect_rate to qty if inspected count available
                    if qty_inspected and not qty_defective:
                        qty_defective = max(1, int(defect_rate * qty_inspected))
                elif row.get("defect_type") or row.get("defect_code"):
                    create_defect = True
                    qty_defective = qty_defective or 1

                if create_defect:
                    # Validate PPM range
                    ppm = computed.get("ppm")
                    if ppm is not None and ppm < 0:
                        anomalies.append({
                            "row": row_num,
                            "field": "ppm",
                            "issue": "out_of_range",
                            "severity": "warning",
                            "message": f"Negative PPM computed: {ppm}",
                        })
                        ppm = None

                    defect_type = str(row.get("defect_type", "")).strip() if row.get("defect_type") else None
                    if defect_type == "nan":
                        defect_type = None
                    defect_code = str(row.get("defect_code", "")).strip() if row.get("defect_code") else None
                    if defect_code == "nan":
                        defect_code = None

                    detection = str(row.get("detection_method", "")).strip() if row.get("detection_method") else None
                    if detection == "nan":
                        detection = None

                    incident = DefectIncident(
                        supplier_id=supplier.id,
                        workspace_id=workspace_id,
                        delivery_record_id=delivery_record.id if delivery_record else None,
                        defect_type=defect_type,
                        defect_code=defect_code,
                        severity=map_severity(row.get("severity")),
                        qty_defective=qty_defective or 1,
                        qty_inspected=qty_inspected,
                        ppm=ppm,
                        cause_category=cause_cat,
                        cause_text=cause_text,
                        detection_method=detection,
                        period=computed["period"],
                        import_batch_id=import_id,
                    )
                    db.add(incident)

                rows_inserted += 1

            except Exception as e:
                rows_with_errors += 1
                anomalies.append({
                    "row": row_num,
                    "field": "general",
                    "issue": "processing_error",
                    "severity": "error",
                    "message": str(e),
                })

        # --- Update ImportLog ---
        import_log.rows_inserted = rows_inserted
        import_log.rows_skipped = rows_skipped
        import_log.rows_with_errors = rows_with_errors
        import_log.anomalies_detected = len(anomalies)
        import_log.quality_report = {
            "anomalies": anomalies,
            "unmapped_columns": unmapped_cols,
            "separator_detected": separator,
            "has_delivery_data": has_delivery_data,
            "has_defect_data": has_defect_data,
            "suppliers_found": list(supplier_cache.keys()),
            "column_mapping": {col: COLUMN_ALIASES.get(col.strip().lower().replace(" ", "_").replace("-", "_"), col) for col in df.columns},
        }
        import_log.status = "completed"
        import_log.completed_at = datetime.utcnow()

        db.commit()

        return {
            "status": "success",
            "import_id": str(import_id),
            "filename": filename,
            "mode": mode,
            "dataset_version": import_log.dataset_version,
            "stats": {
                "total_rows": len(df),
                "rows_inserted": rows_inserted,
                "rows_skipped": rows_skipped,
                "rows_with_errors": rows_with_errors,
                "anomalies_detected": len(anomalies),
                "suppliers_found": list(supplier_cache.keys()),
            },
            "quality_report": import_log.quality_report,
        }

    except Exception as e:
        import_log.status = "failed"
        import_log.completed_at = datetime.utcnow()
        import_log.quality_report = {"error": str(e)}
        db.commit()
        return {
            "status": "error",
            "import_id": str(import_id),
            "message": str(e),
        }


# ============================================
# IMPORT LOG QUERIES
# ============================================

def get_import_logs(
    db: Session,
    workspace_id: Optional[uuid.UUID] = None,
    limit: int = 50,
) -> List[Dict[str, Any]]:
    """Retrieve import log history."""
    query = db.query(ImportLog).order_by(ImportLog.started_at.desc())
    if workspace_id:
        query = query.filter(ImportLog.workspace_id == workspace_id)
    logs = query.limit(limit).all()

    return [
        {
            "id": str(log.id),
            "workspace_id": str(log.workspace_id) if log.workspace_id else None,
            "filename": log.filename,
            "mode": log.mode,
            "row_count": log.row_count,
            "rows_inserted": log.rows_inserted,
            "rows_skipped": log.rows_skipped,
            "rows_with_errors": log.rows_with_errors,
            "anomalies_detected": log.anomalies_detected,
            "dataset_version": log.dataset_version,
            "status": log.status,
            "started_at": log.started_at.isoformat() if log.started_at else None,
            "completed_at": log.completed_at.isoformat() if log.completed_at else None,
        }
        for log in logs
    ]


def get_import_log_detail(
    db: Session,
    import_id: uuid.UUID,
) -> Optional[Dict[str, Any]]:
    """Get a single import log with full quality report."""
    log = db.query(ImportLog).filter(ImportLog.id == import_id).first()
    if not log:
        return None
    return {
        "id": str(log.id),
        "workspace_id": str(log.workspace_id) if log.workspace_id else None,
        "filename": log.filename,
        "mode": log.mode,
        "row_count": log.row_count,
        "rows_inserted": log.rows_inserted,
        "rows_skipped": log.rows_skipped,
        "rows_with_errors": log.rows_with_errors,
        "anomalies_detected": log.anomalies_detected,
        "dataset_version": log.dataset_version,
        "status": log.status,
        "started_at": log.started_at.isoformat() if log.started_at else None,
        "completed_at": log.completed_at.isoformat() if log.completed_at else None,
        "quality_report": log.quality_report,
    }


# ============================================
# UTILITY HELPERS
# ============================================

def _safe_int(value, default=None) -> Optional[int]:
    """Safely convert a value to int."""
    if pd.isna(value) or value is None or str(value).strip() == "" or str(value).strip() == "nan":
        return default
    try:
        return int(float(str(value).strip()))
    except (ValueError, TypeError):
        return default


def _safe_float(value, default=None) -> Optional[float]:
    """Safely convert a value to float."""
    if pd.isna(value) or value is None or str(value).strip() == "" or str(value).strip() == "nan":
        return default
    try:
        return float(str(value).strip())
    except (ValueError, TypeError):
        return default
