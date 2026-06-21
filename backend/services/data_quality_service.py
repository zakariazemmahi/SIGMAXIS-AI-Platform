# data_quality_service.py
"""
SIGMAXIS Platform — Data Quality Gate Service

Automated validation layer that runs on every CSV import to:
- Validate data types, date ranges, and required fields
- Detect statistical anomalies (outliers, impossible values)
- Check referential integrity (supplier exists, component known)
- Generate a structured quality score and report
- Flag data sufficiency warnings for ML prediction

Quality grades:
  A (90-100): Excellent — all data clean, ready for predictions
  B (70-89):  Good — minor issues, usable with cautions
  C (50-69):  Fair — significant issues, review recommended
  D (0-49):   Poor — critical data problems, import may be unreliable
"""

import uuid
import io
import math
from datetime import datetime, date, timedelta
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
    from backend.services.ingestion_service import (
        detect_separator, map_columns, parse_date,
        map_cause_category, map_severity,
        _safe_int, _safe_float,
    )
except ImportError:
    from models import Supplier
    from models_v2 import (
        DeliveryRecord, DefectIncident, ImportLog,
        CauseCategory, SeverityLevel,
    )
    from services.ingestion_service import (
        detect_separator, map_columns, parse_date,
        map_cause_category, map_severity,
        _safe_int, _safe_float,
    )


# ============================================
# QUALITY CHECK RULES
# ============================================

REQUIRED_DELIVERY_COLUMNS = ["supplier", "planned_date"]
RECOMMENDED_DELIVERY_COLUMNS = ["actual_date", "qty_planned", "qty_delivered"]
OPTIONAL_COLUMNS = [
    "defect_type", "defect_code", "severity", "qty_defective",
    "qty_inspected", "cause_category", "cause_text", "component",
    "design_version", "order_reference", "detection_method",
]

# Thresholds
MAX_DELAY_DAYS = 365        # Suspicious if delivery is > 1 year late
MAX_QTY = 100_000           # Suspicious quantity threshold
MIN_DATE = date(2000, 1, 1) # Earliest acceptable date
MAX_DATE_OFFSET_YEARS = 5   # Maximum years into the future

MIN_ROWS_FOR_ML = 30        # Minimum data points for ML predictions
MIN_ROWS_PER_SUPPLIER = 10  # Minimum deliveries per supplier for reliable KPIs
MIN_MONTHS_SPAN = 3         # Minimum months of data for trend analysis


# ============================================
# DATA QUALITY GATE
# ============================================

def run_quality_gate(
    file_content: bytes,
    filename: str,
    db: Optional[Session] = None,
    workspace_id: Optional[uuid.UUID] = None,
) -> Dict[str, Any]:
    """
    Run the full data quality gate on a CSV file.
    This is a pre-import validation — it does NOT modify the database.

    Returns a comprehensive quality report with:
    - overall_score: 0-100
    - grade: A/B/C/D
    - checks: list of individual check results
    - anomalies: list of detected issues
    - data_sufficiency: ML readiness assessment
    - column_coverage: which fields are present
    - summary_stats: basic statistics per column
    """
    report = {
        "filename": filename,
        "timestamp": datetime.utcnow().isoformat(),
        "overall_score": 100,
        "grade": "A",
        "checks": [],
        "anomalies": [],
        "warnings": [],
        "data_sufficiency": {},
        "column_coverage": {},
        "summary_stats": {},
    }

    # --- Decode and parse ---
    try:
        try:
            text = file_content.decode("utf-8")
        except UnicodeDecodeError:
            text = file_content.decode("latin-1")

        separator = detect_separator(text)
        report["separator_detected"] = separator

        df = pd.read_csv(io.StringIO(text), sep=separator, dtype=str)
        df = df.dropna(how="all")

        if df.empty:
            report["overall_score"] = 0
            report["grade"] = "D"
            report["checks"].append(_check("file_not_empty", False, "File contains no data rows", penalty=100))
            return report

        report["row_count"] = len(df)
        report["column_count"] = len(df.columns)

    except Exception as e:
        report["overall_score"] = 0
        report["grade"] = "D"
        report["checks"].append(_check("file_parseable", False, f"Cannot parse CSV: {str(e)}", penalty=100))
        return report

    # --- Map columns ---
    df_mapped, unmapped = map_columns(df)
    report["original_columns"] = list(df.columns)
    report["mapped_columns"] = list(df_mapped.columns)
    report["unmapped_columns"] = unmapped

    # --- Run checks ---
    penalties = 0

    # CHECK 1: Required columns present
    check_required = _check_required_columns(df_mapped)
    report["checks"].append(check_required)
    penalties += check_required.get("penalty", 0)

    # CHECK 2: Column coverage
    coverage = _check_column_coverage(df_mapped)
    report["checks"].append(coverage["check"])
    report["column_coverage"] = coverage["coverage"]
    penalties += coverage["check"].get("penalty", 0)

    # CHECK 3: Missing values analysis
    missing = _check_missing_values(df_mapped)
    report["checks"].append(missing["check"])
    penalties += missing["check"].get("penalty", 0)

    # CHECK 4: Date validation
    date_check = _check_dates(df_mapped)
    report["checks"].append(date_check["check"])
    report["anomalies"].extend(date_check.get("anomalies", []))
    penalties += date_check["check"].get("penalty", 0)

    # CHECK 5: Numeric range validation
    range_check = _check_numeric_ranges(df_mapped)
    report["checks"].append(range_check["check"])
    report["anomalies"].extend(range_check.get("anomalies", []))
    penalties += range_check["check"].get("penalty", 0)

    # CHECK 6: Duplicate detection
    dup_check = _check_duplicates(df_mapped)
    report["checks"].append(dup_check["check"])
    report["anomalies"].extend(dup_check.get("anomalies", []))
    penalties += dup_check["check"].get("penalty", 0)

    # CHECK 7: Supplier consistency
    supplier_check = _check_suppliers(df_mapped, db)
    report["checks"].append(supplier_check["check"])
    report["warnings"].extend(supplier_check.get("warnings", []))
    penalties += supplier_check["check"].get("penalty", 0)

    # CHECK 8: Data sufficiency for ML
    sufficiency = _check_data_sufficiency(df_mapped)
    report["checks"].append(sufficiency["check"])
    report["data_sufficiency"] = sufficiency["assessment"]
    penalties += sufficiency["check"].get("penalty", 0)

    # CHECK 9: Statistical outlier detection
    outlier_check = _check_outliers(df_mapped)
    report["checks"].append(outlier_check["check"])
    report["anomalies"].extend(outlier_check.get("anomalies", []))
    penalties += outlier_check["check"].get("penalty", 0)

    # CHECK 10: Cause context completeness (for late/defect rows)
    cause_check = _check_cause_context(df_mapped)
    report["checks"].append(cause_check["check"])
    report["warnings"].extend(cause_check.get("warnings", []))
    penalties += cause_check["check"].get("penalty", 0)

    # --- Summary statistics ---
    report["summary_stats"] = _compute_summary_stats(df_mapped)

    # --- Final score ---
    score = max(0, 100 - penalties)
    report["overall_score"] = score
    report["grade"] = _score_to_grade(score)

    return report


# ============================================
# INDIVIDUAL CHECKS
# ============================================

def _check(name: str, passed: bool, message: str, penalty: int = 0, details: Any = None) -> Dict:
    """Create a check result dict."""
    return {
        "name": name,
        "passed": passed,
        "message": message,
        "penalty": penalty if not passed else 0,
        "details": details,
    }


def _check_required_columns(df: pd.DataFrame) -> Dict:
    """Check that required columns are present."""
    missing = [col for col in REQUIRED_DELIVERY_COLUMNS if col not in df.columns]
    if missing:
        return _check(
            "required_columns",
            False,
            f"Missing required columns: {', '.join(missing)}",
            penalty=40,
            details={"missing": missing},
        )
    return _check("required_columns", True, "All required columns present")


def _check_column_coverage(df: pd.DataFrame) -> Dict:
    """Evaluate how many recommended and optional columns are present."""
    present_recommended = [c for c in RECOMMENDED_DELIVERY_COLUMNS if c in df.columns]
    present_optional = [c for c in OPTIONAL_COLUMNS if c in df.columns]

    rec_ratio = len(present_recommended) / max(1, len(RECOMMENDED_DELIVERY_COLUMNS))
    opt_ratio = len(present_optional) / max(1, len(OPTIONAL_COLUMNS))

    # Penalty for low recommended coverage
    penalty = 0
    if rec_ratio < 0.5:
        penalty = 10
    elif rec_ratio < 1.0:
        penalty = 3

    coverage = {
        "required": {c: (c in df.columns) for c in REQUIRED_DELIVERY_COLUMNS},
        "recommended": {c: (c in df.columns) for c in RECOMMENDED_DELIVERY_COLUMNS},
        "optional": {c: (c in df.columns) for c in OPTIONAL_COLUMNS},
        "recommended_ratio": round(rec_ratio * 100, 1),
        "optional_ratio": round(opt_ratio * 100, 1),
    }

    msg = f"Recommended: {len(present_recommended)}/{len(RECOMMENDED_DELIVERY_COLUMNS)}, Optional: {len(present_optional)}/{len(OPTIONAL_COLUMNS)}"
    return {
        "check": _check("column_coverage", penalty == 0, msg, penalty=penalty),
        "coverage": coverage,
    }


def _check_missing_values(df: pd.DataFrame) -> Dict:
    """Analyze missing values per column."""
    total = len(df)
    missing_pct = {}
    high_missing = []

    for col in df.columns:
        nulls = df[col].isna().sum() + (df[col] == "").sum() + (df[col] == "nan").sum()
        pct = (nulls / total) * 100 if total > 0 else 0
        missing_pct[col] = round(pct, 1)
        if pct > 50 and col in REQUIRED_DELIVERY_COLUMNS:
            high_missing.append(f"{col}: {pct:.0f}%")

    penalty = min(20, len(high_missing) * 10)
    msg = f"Missing values analyzed across {len(df.columns)} columns"
    if high_missing:
        msg = f"High missing rate in required columns: {', '.join(high_missing)}"

    return {
        "check": _check("missing_values", not high_missing, msg, penalty=penalty, details=missing_pct),
    }


def _check_dates(df: pd.DataFrame) -> Dict:
    """Validate date columns for format and range."""
    anomalies = []
    invalid_count = 0
    total_dates = 0
    max_future = date.today() + timedelta(days=365 * MAX_DATE_OFFSET_YEARS)

    for col in ["planned_date", "actual_date"]:
        if col not in df.columns:
            continue
        for idx, val in df[col].items():
            if pd.isna(val) or str(val).strip() == "" or str(val).strip() == "nan":
                continue
            total_dates += 1
            parsed = parse_date(val)
            if parsed is None:
                invalid_count += 1
                if invalid_count <= 10:  # Limit anomaly reports
                    anomalies.append({
                        "row": int(idx) + 2,
                        "field": col,
                        "issue": "invalid_date_format",
                        "value": str(val),
                        "severity": "error",
                    })
            elif parsed < MIN_DATE:
                anomalies.append({
                    "row": int(idx) + 2,
                    "field": col,
                    "issue": "date_too_old",
                    "value": str(val),
                    "severity": "warning",
                })
            elif parsed > max_future:
                anomalies.append({
                    "row": int(idx) + 2,
                    "field": col,
                    "issue": "date_too_future",
                    "value": str(val),
                    "severity": "warning",
                })

    invalid_pct = (invalid_count / max(1, total_dates)) * 100
    penalty = 0
    if invalid_pct > 20:
        penalty = 25
    elif invalid_pct > 5:
        penalty = 10
    elif invalid_pct > 0:
        penalty = 3

    msg = f"{total_dates} date values checked, {invalid_count} invalid ({invalid_pct:.1f}%)"
    return {
        "check": _check("date_validation", invalid_count == 0, msg, penalty=penalty),
        "anomalies": anomalies,
    }


def _check_numeric_ranges(df: pd.DataFrame) -> Dict:
    """Validate numeric columns for sensible ranges."""
    anomalies = []
    issues = 0

    numeric_checks = {
        "qty_planned": (0, MAX_QTY, "Quantity planned out of range"),
        "qty_delivered": (0, MAX_QTY, "Quantity delivered out of range"),
        "qty_defective": (0, MAX_QTY, "Defective count out of range"),
        "qty_inspected": (0, MAX_QTY, "Inspected count out of range"),
        "defect_rate": (0, 1.0, "Defect rate should be between 0 and 1"),
    }

    for col, (min_val, max_val, msg) in numeric_checks.items():
        if col not in df.columns:
            continue
        for idx, val in df[col].items():
            num = _safe_float(val)
            if num is None:
                continue
            if num < min_val or num > max_val:
                issues += 1
                if issues <= 15:
                    anomalies.append({
                        "row": int(idx) + 2,
                        "field": col,
                        "issue": "out_of_range",
                        "value": num,
                        "expected_range": f"[{min_val}, {max_val}]",
                        "severity": "warning",
                    })

    # Check qty_defective <= qty_inspected
    if "qty_defective" in df.columns and "qty_inspected" in df.columns:
        for idx in df.index:
            qd = _safe_int(df.at[idx, "qty_defective"])
            qi = _safe_int(df.at[idx, "qty_inspected"])
            if qd is not None and qi is not None and qd > qi:
                issues += 1
                if issues <= 20:
                    anomalies.append({
                        "row": int(idx) + 2,
                        "field": "qty_defective",
                        "issue": "defective_exceeds_inspected",
                        "value": f"defective={qd} > inspected={qi}",
                        "severity": "error",
                    })

    penalty = min(15, issues * 2)
    return {
        "check": _check("numeric_ranges", issues == 0, f"{issues} numeric range issues found", penalty=penalty),
        "anomalies": anomalies,
    }


def _check_duplicates(df: pd.DataFrame) -> Dict:
    """Detect duplicate rows based on key columns."""
    anomalies = []

    key_cols = [c for c in ["supplier", "planned_date", "order_reference"] if c in df.columns]
    if len(key_cols) < 2:
        return {
            "check": _check("duplicates", True, "Insufficient key columns for duplicate check"),
            "anomalies": [],
        }

    duplicates = df.duplicated(subset=key_cols, keep="first")
    dup_count = duplicates.sum()

    if dup_count > 0:
        dup_rows = df[duplicates].index.tolist()
        for row_idx in dup_rows[:10]:
            anomalies.append({
                "row": int(row_idx) + 2,
                "field": "composite_key",
                "issue": "duplicate_row",
                "value": {col: str(df.at[row_idx, col]) for col in key_cols},
                "severity": "warning",
            })

    dup_pct = (dup_count / max(1, len(df))) * 100
    penalty = 0
    if dup_pct > 30:
        penalty = 15
    elif dup_pct > 10:
        penalty = 8
    elif dup_pct > 0:
        penalty = 2

    return {
        "check": _check("duplicates", dup_count == 0, f"{dup_count} duplicate rows ({dup_pct:.1f}%)", penalty=penalty),
        "anomalies": anomalies,
    }


def _check_suppliers(df: pd.DataFrame, db: Optional[Session] = None) -> Dict:
    """Check supplier names and consistency."""
    warnings = []

    if "supplier" not in df.columns:
        return {"check": _check("suppliers", True, "No supplier column"), "warnings": []}

    suppliers = df["supplier"].dropna().unique()
    supplier_count = len(suppliers)

    # Check for very similar names (typos)
    for i, s1 in enumerate(suppliers):
        for s2 in suppliers[i + 1:]:
            if _levenshtein_ratio(str(s1).lower(), str(s2).lower()) > 0.85:
                warnings.append({
                    "issue": "similar_supplier_names",
                    "values": [str(s1), str(s2)],
                    "message": f"Possible duplicate supplier: '{s1}' ↔ '{s2}'",
                    "severity": "warning",
                })

    # Check if suppliers exist in DB
    new_suppliers = []
    if db:
        for s in suppliers:
            existing = db.query(Supplier).filter(Supplier.name == str(s)).first()
            if not existing:
                new_suppliers.append(str(s))

    if new_suppliers:
        warnings.append({
            "issue": "new_suppliers",
            "values": new_suppliers,
            "message": f"{len(new_suppliers)} new supplier(s) will be created: {', '.join(new_suppliers)}",
            "severity": "info",
        })

    penalty = min(5, len([w for w in warnings if w["severity"] == "warning"]) * 2)
    msg = f"{supplier_count} unique suppliers found"
    if new_suppliers:
        msg += f" ({len(new_suppliers)} new)"

    return {
        "check": _check("suppliers", penalty == 0, msg, penalty=penalty),
        "warnings": warnings,
    }


def _check_data_sufficiency(df: pd.DataFrame) -> Dict:
    """Assess whether there's enough data for ML predictions."""
    total_rows = len(df)

    assessment = {
        "total_rows": total_rows,
        "ml_ready": total_rows >= MIN_ROWS_FOR_ML,
        "min_rows_needed": MIN_ROWS_FOR_ML,
        "per_supplier": {},
        "date_span_months": 0,
        "trend_ready": False,
    }

    # Per-supplier counts
    if "supplier" in df.columns:
        supplier_counts = df["supplier"].value_counts()
        for supplier, count in supplier_counts.items():
            assessment["per_supplier"][str(supplier)] = {
                "row_count": int(count),
                "sufficient": int(count) >= MIN_ROWS_PER_SUPPLIER,
            }

    # Date span
    if "planned_date" in df.columns:
        dates = df["planned_date"].apply(parse_date).dropna()
        if len(dates) > 0:
            min_date = min(dates)
            max_date = max(dates)
            span_months = (max_date.year - min_date.year) * 12 + (max_date.month - min_date.month)
            assessment["date_span_months"] = span_months
            assessment["trend_ready"] = span_months >= MIN_MONTHS_SPAN
            assessment["date_range"] = {
                "start": min_date.isoformat(),
                "end": max_date.isoformat(),
            }

    penalty = 0
    issues = []
    if not assessment["ml_ready"]:
        penalty += 5
        issues.append(f"Need {MIN_ROWS_FOR_ML} rows for ML, have {total_rows}")
    if not assessment["trend_ready"]:
        penalty += 3
        issues.append(f"Need {MIN_MONTHS_SPAN} months for trends, have {assessment['date_span_months']}")

    msg = f"{total_rows} rows, {assessment['date_span_months']} months span"
    if issues:
        msg += f" — {'; '.join(issues)}"

    return {
        "check": _check("data_sufficiency", not issues, msg, penalty=penalty),
        "assessment": assessment,
    }


def _check_outliers(df: pd.DataFrame) -> Dict:
    """Detect statistical outliers using IQR method."""
    anomalies = []
    outlier_count = 0

    # Check delay_days computed from dates
    if "planned_date" in df.columns and "actual_date" in df.columns:
        delays = []
        delay_rows = []
        for idx in df.index:
            p = parse_date(df.at[idx, "planned_date"])
            a = parse_date(df.at[idx, "actual_date"])
            if p and a:
                delay = (a - p).days
                delays.append(delay)
                delay_rows.append(idx)

        if len(delays) > 10:
            delays_arr = np.array(delays)
            q1, q3 = np.percentile(delays_arr, [25, 75])
            iqr = q3 - q1
            lower = q1 - 3 * iqr  # Use 3*IQR for extreme outliers only
            upper = q3 + 3 * iqr

            for i, (delay, row_idx) in enumerate(zip(delays, delay_rows)):
                if delay < lower or delay > upper:
                    outlier_count += 1
                    if outlier_count <= 10:
                        anomalies.append({
                            "row": int(row_idx) + 2,
                            "field": "delay_days",
                            "issue": "statistical_outlier",
                            "value": delay,
                            "expected_range": f"[{lower:.0f}, {upper:.0f}]",
                            "severity": "info",
                        })

    # Check quantity outliers
    for col in ["qty_planned", "qty_delivered"]:
        if col not in df.columns:
            continue
        values = df[col].apply(lambda x: _safe_float(x)).dropna()
        if len(values) > 10:
            q1, q3 = np.percentile(values, [25, 75])
            iqr = q3 - q1
            upper = q3 + 3 * iqr
            for idx, val in values.items():
                if val > upper and upper > 0:
                    outlier_count += 1
                    if outlier_count <= 15:
                        anomalies.append({
                            "row": int(idx) + 2,
                            "field": col,
                            "issue": "statistical_outlier",
                            "value": float(val),
                            "expected_max": float(upper),
                            "severity": "info",
                        })

    penalty = min(5, outlier_count)
    return {
        "check": _check("outliers", outlier_count == 0, f"{outlier_count} statistical outliers detected", penalty=penalty),
        "anomalies": anomalies,
    }


def _check_cause_context(df: pd.DataFrame) -> Dict:
    """Check that late deliveries and defects have cause context filled."""
    warnings = []

    # For rows with defect data, check cause_category is filled
    if "defect_type" in df.columns and "cause_category" in df.columns:
        defect_rows = df[df["defect_type"].notna() & (df["defect_type"] != "") & (df["defect_type"] != "nan")]
        if len(defect_rows) > 0:
            missing_cause = defect_rows[
                defect_rows["cause_category"].isna() |
                (defect_rows["cause_category"] == "") |
                (defect_rows["cause_category"] == "nan")
            ]
            if len(missing_cause) > 0:
                pct = (len(missing_cause) / len(defect_rows)) * 100
                warnings.append({
                    "issue": "missing_cause_for_defects",
                    "count": len(missing_cause),
                    "percentage": round(pct, 1),
                    "message": f"{len(missing_cause)} defect rows ({pct:.0f}%) without cause_category",
                    "severity": "warning",
                })

    # For rows with late status, check cause context
    if "planned_date" in df.columns and "actual_date" in df.columns and "cause_category" in df.columns:
        late_count = 0
        late_no_cause = 0
        for idx in df.index:
            p = parse_date(df.at[idx, "planned_date"])
            a = parse_date(df.at[idx, "actual_date"])
            if p and a and (a - p).days > 0:
                late_count += 1
                cause = df.at[idx, "cause_category"]
                if pd.isna(cause) or str(cause).strip() in ("", "nan"):
                    late_no_cause += 1

        if late_count > 0 and late_no_cause > 0:
            pct = (late_no_cause / late_count) * 100
            warnings.append({
                "issue": "missing_cause_for_late_deliveries",
                "count": late_no_cause,
                "total_late": late_count,
                "percentage": round(pct, 1),
                "message": f"{late_no_cause}/{late_count} late deliveries ({pct:.0f}%) without cause_category",
                "severity": "warning",
            })

    penalty = min(5, len([w for w in warnings if w["severity"] == "warning"]))
    msg = "Cause context completeness checked"
    if warnings:
        msg = "; ".join(w["message"] for w in warnings)

    return {
        "check": _check("cause_context", not warnings, msg, penalty=penalty),
        "warnings": warnings,
    }


# ============================================
# SUMMARY STATISTICS
# ============================================

def _compute_summary_stats(df: pd.DataFrame) -> Dict:
    """Compute basic statistics for the dataset."""
    stats = {}

    if "supplier" in df.columns:
        supplier_counts = df["supplier"].value_counts()
        stats["suppliers"] = {
            "unique_count": len(supplier_counts),
            "distribution": {str(k): int(v) for k, v in supplier_counts.head(20).items()},
        }

    if "planned_date" in df.columns:
        dates = df["planned_date"].apply(parse_date).dropna()
        if len(dates) > 0:
            stats["date_range"] = {
                "earliest": min(dates).isoformat(),
                "latest": max(dates).isoformat(),
                "unique_months": len(set(d.strftime("%Y-%m") for d in dates)),
            }

    # Delivery performance preview
    if "planned_date" in df.columns and "actual_date" in df.columns:
        delays = []
        for idx in df.index:
            p = parse_date(df.at[idx, "planned_date"])
            a = parse_date(df.at[idx, "actual_date"])
            if p and a:
                delays.append((a - p).days)
        if delays:
            on_time = sum(1 for d in delays if d <= 0)
            stats["delivery_preview"] = {
                "total_with_actual": len(delays),
                "on_time_count": on_time,
                "late_count": len(delays) - on_time,
                "otd_rate": round((on_time / len(delays)) * 100, 1),
                "avg_delay": round(sum(delays) / len(delays), 1),
                "max_delay": max(delays),
            }

    # Defect preview
    if "defect_type" in df.columns or "qty_defective" in df.columns:
        defect_count = 0
        if "qty_defective" in df.columns:
            for val in df["qty_defective"]:
                n = _safe_int(val)
                if n and n > 0:
                    defect_count += 1
        elif "defect_type" in df.columns:
            defect_count = df["defect_type"].notna().sum()
        stats["defect_preview"] = {
            "rows_with_defects": defect_count,
            "defect_rate": round((defect_count / max(1, len(df))) * 100, 1),
        }

    if "severity" in df.columns:
        sev_counts = df["severity"].value_counts()
        stats["severity_distribution"] = {str(k): int(v) for k, v in sev_counts.items() if str(k) != "nan"}

    if "cause_category" in df.columns:
        cause_counts = df["cause_category"].value_counts()
        stats["cause_distribution"] = {str(k): int(v) for k, v in cause_counts.head(10).items() if str(k) != "nan"}

    return stats


# ============================================
# HELPERS
# ============================================

def _score_to_grade(score: int) -> str:
    """Convert numeric score to letter grade."""
    if score >= 90:
        return "A"
    elif score >= 70:
        return "B"
    elif score >= 50:
        return "C"
    else:
        return "D"


def _levenshtein_ratio(s1: str, s2: str) -> float:
    """Compute Levenshtein similarity ratio between two strings."""
    if s1 == s2:
        return 1.0
    len1, len2 = len(s1), len(s2)
    if len1 == 0 or len2 == 0:
        return 0.0

    # Simple implementation for short strings
    matrix = [[0] * (len2 + 1) for _ in range(len1 + 1)]
    for i in range(len1 + 1):
        matrix[i][0] = i
    for j in range(len2 + 1):
        matrix[0][j] = j

    for i in range(1, len1 + 1):
        for j in range(1, len2 + 1):
            cost = 0 if s1[i - 1] == s2[j - 1] else 1
            matrix[i][j] = min(
                matrix[i - 1][j] + 1,
                matrix[i][j - 1] + 1,
                matrix[i - 1][j - 1] + cost,
            )

    distance = matrix[len1][len2]
    max_len = max(len1, len2)
    return 1.0 - (distance / max_len)
