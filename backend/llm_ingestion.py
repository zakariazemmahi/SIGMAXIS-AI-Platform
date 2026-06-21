# llm_ingestion.py
"""
LLM-Based CSV Ingestion and Normalization Module

This module provides intelligent CSV column mapping using LOCAL Ollama LLM
and robust data transformation/validation using Python (Pandas).

Key Features:
- Uses LOCAL Ollama (Llama 3) for intelligent column mapping suggestions
- NO external/cloud API calls - fully local inference
- Analyzes arbitrary CSV schemas and suggests column mappings
- Handles multiple date formats automatically
- Normalizes defects to 0-1 range
- Computes delay from dates if missing
- Validates all data constraints
- Returns clean DataFrame with transformation history

The LLM ONLY suggests mappings - all actual data transformations
are performed by deterministic Python code.
"""

import re
import json
import pandas as pd
import numpy as np
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, field, asdict
from enum import Enum
import os
import requests

# Ollama Local LLM Configuration
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "mistral")  # Use mistral or any model installed locally via Ollama


# ============================================
# DATA STRUCTURES
# ============================================

class ColumnRole(str, Enum):
    """Standard column roles for supplier analysis"""
    SUPPLIER = "supplier"
    DATE_PROMISED = "date_promised"
    DATE_DELIVERED = "date_delivered"
    ORDER_DATE = "order_date"
    DELAY = "delay"
    DELAY_DIRECT = "delay_direct"  # Direct delay value (no date computation needed)
    DEFECTS = "defects"
    QUALITY_SCORE = "quality_score"
    DEFECTIVE_COUNT = "defective_count"  # Number of defective items
    TOTAL_COUNT = "total_count"  # Total number of items
    NON_DEFECTIVE_COUNT = "non_defective_count"  # Number of non-defective items
    IGNORE = "ignore"


@dataclass
class ColumnMapping:
    """Represents a suggested mapping for a CSV column"""
    source_column: str           # Original column name in CSV
    target_role: ColumnRole      # Suggested role
    confidence: float            # Confidence score (0-1)
    reasoning: str               # Why this mapping was suggested
    sample_values: List[str]     # Sample values from the column
    detected_type: str           # Detected data type
    transformation_needed: Optional[str] = None  # e.g., "convert_percentage", "parse_date"


@dataclass
class TransformationLog:
    """Records a transformation applied to the data"""
    column: str
    action: str
    details: str
    rows_affected: int
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())


@dataclass
class ValidationWarning:
    """Represents a data quality warning"""
    severity: str  # "error", "warning", "info"
    message: str
    column: Optional[str] = None
    row_count: int = 0
    sample_values: List[str] = field(default_factory=list)


@dataclass
class IngestionResult:
    """Complete result of the ingestion process"""
    success: bool
    dataframe: Optional[pd.DataFrame]
    column_mappings: List[ColumnMapping]
    transformations: List[TransformationLog]
    warnings: List[ValidationWarning]
    detected_case: str  # "delay_only", "defects_only", "mixed"
    summary: Dict[str, Any]
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return {
            "success": self.success,
            "column_mappings": [asdict(m) for m in self.column_mappings],
            "transformations": [asdict(t) for t in self.transformations],
            "warnings": [asdict(w) for w in self.warnings],
            "detected_case": self.detected_case,
            "summary": self.summary
        }


# ============================================
# LLM COLUMN MAPPING ANALYZER
# ============================================

class LLMColumnAnalyzer:
    """
    Analyzes CSV columns and suggests mappings using LOCAL Ollama LLM.
    Falls back to pattern matching if Ollama is unavailable.
    
    NO EXTERNAL API CALLS - uses only local Ollama instance.
    
    The LLM only SUGGESTS mappings - it does NOT transform data.
    All transformations are done by Python code in DataNormalizer.
    """
    
    # Common patterns for column name recognition (fallback)
    SUPPLIER_PATTERNS = [
        r'supplier', r'vendor', r'fournisseur', r'provider', r'source',
        r'company', r'partner', r'manufacturer', r'distributor'
    ]
    
    DATE_PROMISED_PATTERNS = [
        r'date_promised', r'promised', r'expected', r'due', r'target',
        r'scheduled', r'planned', r'delivery_date', r'date_prevue',
        r'date_attendue', r'echeance', r'date_commande'
    ]
    
    DATE_DELIVERED_PATTERNS = [
        r'date_delivered', r'delivered', r'actual', r'received',
        r'arrival', r'completed', r'date_livraison', r'date_reelle',
        r'date_reception'
    ]
    
    ORDER_DATE_PATTERNS = [
        r'order_date', r'order', r'purchase', r'transaction',
        r'date_commande', r'achat'
    ]
    
    DELAY_PATTERNS = [
        r'delay', r'retard', r'late', r'overdue', r'days_late',
        r'jours_retard', r'ecart'
    ]
    
    # Direct delay patterns - when delay is provided as a value, not computed from dates
    DELAY_DIRECT_PATTERNS = [
        r'^delay$', r'^delay_days$', r'^delai$', r'^retard$', r'^late_days$',
        r'^jours_retard$', r'^days_late$', r'^delivery_delay$', r'^retard_livraison$',
        r'^retard_jours$', r'^jour_retard$', r'^nb_jours_retard$'
    ]
    
    DEFECTS_PATTERNS = [
        r'defect', r'defaut', r'fault', r'error', r'issue',
        r'problem', r'reject', r'failure', r'taux_defaut'
    ]
    
    # Defective count patterns - for computing defect rate from counts
    DEFECTIVE_COUNT_PATTERNS = [
        r'defective_items', r'defective_count', r'nb_defectueux', r'items_defectueux',
        r'defective', r'defects_count', r'nombre_defauts', r'qty_defective',
        r'defectueux', r'articles_defectueux', r'units_defective'
    ]
    
    # Total count patterns - for computing defect rate
    TOTAL_COUNT_PATTERNS = [
        r'total_items', r'total_count', r'total', r'nb_total', r'items_total',
        r'quantity', r'qty', r'quantite', r'nombre_total', r'total_units',
        r'units_total', r'batch_size', r'lot_size'
    ]
    
    # Non-defective count patterns - alternative to total count
    NON_DEFECTIVE_COUNT_PATTERNS = [
        r'non_defective', r'good_items', r'conformes', r'items_conformes',
        r'articles_conformes', r'units_good', r'qty_good', r'ok_count'
    ]
    
    QUALITY_PATTERNS = [
        r'quality', r'score', r'rating', r'qualite', r'note',
        r'evaluation', r'grade', r'performance'
    ]
    
    # Date format patterns for detection
    DATE_FORMATS = [
        r'\d{4}-\d{2}-\d{2}',           # 2024-01-15
        r'\d{2}/\d{2}/\d{4}',           # 15/01/2024 or 01/15/2024
        r'\d{2}-\d{2}-\d{4}',           # 15-01-2024
        r'\d{4}/\d{2}/\d{2}',           # 2024/01/15
        r'\d{1,2}\s+\w+\s+\d{4}',       # 15 January 2024
    ]
    
    def __init__(self):
        """Initialize the analyzer - checks if Ollama is available locally"""
        self.ollama_available = self._check_ollama_available()
        self.ollama_model = self._get_best_available_model()
        if self.ollama_available and self.ollama_model:
            print(f"[OK] Local Ollama LLM available at {OLLAMA_BASE_URL} (model: {self.ollama_model})")
        else:
            print(f"[WARN] Ollama not available or no suitable model. Using pattern-based fallback.")
    
    def _get_best_available_model(self) -> Optional[str]:
        """Get the best available model from Ollama (prefer smaller models for low memory)"""
        try:
            response = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=2)
            if response.status_code == 200:
                models = response.json().get("models", [])
                model_names = [m["name"] for m in models]
                # Prefer smaller models first (for memory constraints)
                preferred_order = ["tinyllama", "phi", "gemma:2b", "llama3:8b", "mistral", "llama3", "llama2"]
                for preferred in preferred_order:
                    for name in model_names:
                        if preferred in name.lower():
                            return name
                # Return first available if no preferred found
                return model_names[0] if model_names else None
        except Exception:
            pass
        return OLLAMA_MODEL  # Default
    
    def _check_ollama_available(self) -> bool:
        """Check if Ollama is running locally"""
        try:
            response = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=2)
            return response.status_code == 200
        except Exception:
            return False
    
    def _call_ollama_llm(self, columns_info: List[Dict]) -> Optional[Dict]:
        """
        Call LOCAL Ollama LLM to analyze columns and suggest mappings.
        
        NO EXTERNAL API - uses only local Ollama instance on localhost:11434.
        
        Args:
            columns_info: List of dicts with column name, type, and sample values
            
        Returns:
            LLM response with mapping suggestions or None if failed
        """
        if not self.ollama_available:
            return None
        
        # Build the prompt for column mapping
        prompt = """You are a data analyst expert. Analyze these CSV columns and suggest mappings for a supplier risk analysis system.

IMPORTANT SYNONYMS TO DETECT:
- "fournisseur" = "supplier" (French for supplier)
- "vendor", "provider", "company" = "supplier"
- "date_commande" = "date_promised" or "order_date" (French for order date)
- "date_livraison", "date_reelle" = "date_delivered" (French for delivery date)
- "date_prevue", "date_attendue" = "date_promised" (French for expected date)
- "retard" = "delay" (French for delay)
- "defaut", "taux_defaut" = "defects" (French for defects)
- "qualite" = "quality_score" (French for quality)

The target columns we need are:
- supplier: Company/vendor name (REQUIRED) - synonyms: fournisseur, vendor, provider
- date_promised: Expected delivery date - synonyms: date_commande, date_prevue, due_date, expected
- date_delivered: Actual delivery date - synonyms: date_livraison, date_reelle, received
- order_date: When order was placed - synonyms: date_commande, purchase_date
- delay: Number of days late (positive = late, negative = early) - synonyms: retard, days_late
- delay_direct: DIRECT delay value in days (when delay is already provided, NOT computed from dates)
  - Use this when the column contains integer delay values like "5", "0", "3"
  - Synonyms: delay_days, late_days, retard_jours, jours_retard, nb_jours_retard
  - IMPORTANT: If delay is provided directly, do NOT request date_promised or date_delivered
- defects: Defect rate as decimal 0-1 (e.g., 0.05 = 5% defects) - synonyms: defaut, taux_defaut
- quality_score: Quality score (will be converted: defects = 1 - quality_score/100) - synonyms: qualite
- defective_count: NUMBER of defective items (for computing defect rate)
  - Synonyms: defective_items, nb_defectueux, items_defectueux, defects_count
  - IMPORTANT: If found, look for total_count or non_defective_count to compute defect rate
- total_count: TOTAL number of items in batch (for computing defect rate)
  - Synonyms: total_items, total, quantity, qty, quantite, batch_size
  - Formula will be: defects = defective_count / total_count
- non_defective_count: Number of NON-defective/good items
  - Synonyms: good_items, conformes, items_conformes
  - If total_count not available, use: total = defective_count + non_defective_count
- ignore: Column not needed for analysis

SPECIAL DETECTION RULES:
1. DIRECT DELAY: If you see a column like "delay", "delay_days", "late_days", "retard" with INTEGER values,
   map it to "delay_direct" (NOT "delay"). This means delay is already computed.
   In this case, date columns are OPTIONAL.

2. DEFECTS FROM COUNTS: If you see columns like "defective_items" AND "total_items",
   map them to "defective_count" and "total_count" respectively.
   Add in reasoning: "Defect rate can be computed as: defective_count / total_count"
   Set transformation_needed to "compute_defect_rate"

3. If you see "non_defective" or "good_items" instead of total:
   Map to "non_defective_count" and note: "Total = defective + non_defective"

For each column, provide:
1. target_role: One of the target columns above
2. confidence: 0.0-1.0 confidence score
3. reasoning: Brief explanation (MUST mention if computed field is needed)
4. transformation_needed: null or one of:
   - "parse_date"
   - "convert_percentage_to_decimal"
   - "convert_quality_to_defects"
   - "compute_defect_rate" (when defective_count/total_count detected)
   - "use_direct_delay" (when delay_direct detected)

CSV Columns to analyze:
"""
        for col in columns_info:
            prompt += f"\n- Column: '{col['name']}'\n"
            prompt += f"  Type: {col['type']}\n"
            prompt += f"  Sample values: {col['samples']}\n"
        
        prompt += """

Respond with ONLY valid JSON in this exact format:
{
  "mappings": [
    {
      "source_column": "column_name",
      "target_role": "supplier|date_promised|date_delivered|order_date|delay|delay_direct|defects|quality_score|defective_count|total_count|non_defective_count|ignore",
      "confidence": 0.95,
      "reasoning": "Brief explanation",
      "transformation_needed": null
    }
  ],
  "detected_case": "delay_only|defects_only|mixed|unknown",
  "computed_fields": {
    "delay_source": "direct|computed|none",
    "defects_source": "direct|from_counts|from_quality|none",
    "formula_suggestion": "Optional formula like: defects = defective_count / total_count"
  }
}"""
        
        try:
            # Use dynamically selected model or fallback
            model_to_use = self.ollama_model or OLLAMA_MODEL
            
            # Call LOCAL Ollama API (no external calls)
            response = requests.post(
                f"{OLLAMA_BASE_URL}/api/generate",
                json={
                    "model": model_to_use,
                    "prompt": prompt,
                    "stream": False,
                    "options": {
                        "temperature": 0.1,  # Low temperature for deterministic results
                        "num_predict": 2000
                    }
                },
                timeout=120  # Local LLM may take time
            )
            
            if response.status_code != 200:
                error_msg = response.text
                print(f"[WARN] Ollama returned status {response.status_code}: {error_msg[:100]}")
                return None
            
            # Parse the response
            result = response.json()
            response_text = result.get("response", "").strip()
            
            print(f"[INFO] Raw LLM response length: {len(response_text)} chars")
            
            # Remove markdown code blocks if present
            response_text = re.sub(r'^```(?:json)?\s*', '', response_text)
            response_text = re.sub(r'\s*```\s*$', '', response_text)
            
            # Find JSON object in response (LLM might add extra text before/after)
            json_match = re.search(r'\{[^{}]*"mappings"[^{}]*\[[\s\S]*?\]\s*,?\s*"detected_case"[^{}]*\}', response_text)
            if not json_match:
                # Try simpler pattern
                json_match = re.search(r'\{[\s\S]*"mappings"[\s\S]*\}', response_text)
            
            if json_match:
                response_text = json_match.group(0)
                # Clean up common JSON issues from small LLMs
                response_text = re.sub(r',\s*}', '}', response_text)  # Remove trailing commas
                response_text = re.sub(r',\s*]', ']', response_text)  # Remove trailing commas in arrays
            
            parsed = json.loads(response_text)
            print(f"[OK] Successfully parsed LLM JSON response")
            return parsed
            
        except json.JSONDecodeError as e:
            print(f"[WARN] Failed to parse LLM response as JSON: {e}")
            return None
        except requests.exceptions.Timeout:
            print("[WARN] Ollama request timed out")
            return None
        except Exception as e:
            print(f"[WARN] Ollama API call failed: {e}")
            return None
    
    def analyze_csv(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Analyze a DataFrame and return column mapping suggestions.
        
        Uses LOCAL Ollama LLM for intelligent analysis, with fallback
        to pattern matching if Ollama is unavailable.
        
        Args:
            df: Input DataFrame to analyze
            
        Returns:
            Dictionary with mapping suggestions and analysis metadata
        """
        # Prepare column info for analysis
        columns_info = []
        column_analysis = []
        
        for col in df.columns:
            sample_values = df[col].dropna().head(10).astype(str).tolist()
            detected_type = self._detect_column_type(df[col])
            
            columns_info.append({
                "name": col,
                "type": detected_type,
                "samples": sample_values[:5]
            })
            
            column_analysis.append({
                "column": col,
                "detected_type": detected_type,
                "sample_values": sample_values[:5],
                "null_count": int(df[col].isna().sum()),
                "unique_count": int(df[col].nunique())
            })
        
        # Try LOCAL Ollama LLM-based analysis first
        llm_result = self._call_ollama_llm(columns_info)
        
        if llm_result and "mappings" in llm_result:
            print("[OK] Using LOCAL Ollama LLM for column mapping analysis")
            
            # Convert LLM response to our format
            mappings = []
            for llm_mapping in llm_result["mappings"]:
                try:
                    role = ColumnRole(llm_mapping["target_role"])
                except ValueError:
                    role = ColumnRole.IGNORE
                    
                # Find matching column info
                col_info = next((c for c in column_analysis if c["column"] == llm_mapping["source_column"]), None)
                
                mappings.append(ColumnMapping(
                    source_column=llm_mapping["source_column"],
                    target_role=role,
                    confidence=float(llm_mapping.get("confidence", 0.8)),
                    reasoning=f"[LLM] {llm_mapping.get('reasoning', 'Suggested by AI')}",
                    sample_values=col_info["sample_values"] if col_info else [],
                    detected_type=col_info["detected_type"] if col_info else "string",
                    transformation_needed=llm_mapping.get("transformation_needed")
                ))
            
            detected_case = llm_result.get("detected_case", self._detect_case(mappings))
            
        else:
            # Fallback to pattern matching
            print("[WARN] Using pattern-based fallback for column mapping")
            mappings = []
            
            for col in df.columns:
                sample_values = df[col].dropna().head(10).astype(str).tolist()
                detected_type = self._detect_column_type(df[col])
                mapping = self._suggest_mapping(col, sample_values, detected_type)
                mappings.append(mapping)
            
            detected_case = self._detect_case(mappings)
        
        # Check for potential issues
        issues = self._check_mapping_issues(mappings, detected_case)
        
        return {
            "mappings": [asdict(m) for m in mappings],
            "column_analysis": column_analysis,
            "detected_case": detected_case,
            "issues": issues,
            "recommendation": self._get_recommendation(detected_case, issues),
            "llm_used": llm_result is not None
        }
    
    def _detect_column_type(self, series: pd.Series) -> str:
        """Detect the data type of a column"""
        # Try numeric
        numeric_series = pd.to_numeric(series, errors='coerce')
        if numeric_series.notna().sum() / len(series) > 0.8:
            if (numeric_series.dropna() % 1 == 0).all():
                return "integer"
            return "float"
        
        # Try date
        for fmt in ['%Y-%m-%d', '%d/%m/%Y', '%m/%d/%Y', '%Y/%m/%d']:
            try:
                pd.to_datetime(series.dropna().head(20), format=fmt, errors='raise')
                return "date"
            except:
                continue
        
        # Try more flexible date parsing
        try:
            pd.to_datetime(series.dropna().head(20), errors='raise')
            return "date"
        except:
            pass
        
        return "string"
    
    def _suggest_mapping(self, column_name: str, sample_values: List[str], 
                         detected_type: str) -> ColumnMapping:
        """
        Suggest a mapping for a single column.
        Uses pattern matching on column name and content analysis.
        Extended to support direct delay values and defect counts.
        """
        col_lower = column_name.lower().strip()
        
        best_match = None
        best_confidence = 0.0
        best_reasoning = ""
        transformation = None
        
        # PRIORITY 1: Check for DIRECT DELAY patterns first (higher priority than generic delay)
        for pattern in self.DELAY_DIRECT_PATTERNS:
            if re.search(pattern, col_lower):
                if detected_type in ["integer", "float"]:
                    return ColumnMapping(
                        source_column=column_name,
                        target_role=ColumnRole.DELAY_DIRECT,
                        confidence=0.95,
                        reasoning=f"Direct delay value detected (pattern: '{pattern}'). No date computation needed.",
                        sample_values=sample_values[:5],
                        detected_type=detected_type,
                        transformation_needed="use_direct_delay"
                    )
        
        # PRIORITY 2: Check for DEFECTIVE COUNT patterns
        for pattern in self.DEFECTIVE_COUNT_PATTERNS:
            if re.search(pattern, col_lower):
                if detected_type in ["integer", "float"]:
                    return ColumnMapping(
                        source_column=column_name,
                        target_role=ColumnRole.DEFECTIVE_COUNT,
                        confidence=0.95,
                        reasoning=f"Defective item count detected. Use with total_count to compute defect rate.",
                        sample_values=sample_values[:5],
                        detected_type=detected_type,
                        transformation_needed="compute_defect_rate"
                    )
        
        # PRIORITY 3: Check for TOTAL COUNT patterns
        for pattern in self.TOTAL_COUNT_PATTERNS:
            if re.search(pattern, col_lower):
                if detected_type in ["integer", "float"]:
                    return ColumnMapping(
                        source_column=column_name,
                        target_role=ColumnRole.TOTAL_COUNT,
                        confidence=0.90,
                        reasoning=f"Total item count detected. Use with defective_count for defect rate.",
                        sample_values=sample_values[:5],
                        detected_type=detected_type,
                        transformation_needed="compute_defect_rate"
                    )
        
        # PRIORITY 4: Check for NON-DEFECTIVE COUNT patterns
        for pattern in self.NON_DEFECTIVE_COUNT_PATTERNS:
            if re.search(pattern, col_lower):
                if detected_type in ["integer", "float"]:
                    return ColumnMapping(
                        source_column=column_name,
                        target_role=ColumnRole.NON_DEFECTIVE_COUNT,
                        confidence=0.90,
                        reasoning=f"Non-defective item count detected. Total = defective + non_defective.",
                        sample_values=sample_values[:5],
                        detected_type=detected_type,
                        transformation_needed="compute_defect_rate"
                    )
        
        # Check standard pattern categories
        patterns_to_check = [
            (self.SUPPLIER_PATTERNS, ColumnRole.SUPPLIER, "string"),
            (self.DATE_PROMISED_PATTERNS, ColumnRole.DATE_PROMISED, "date"),
            (self.DATE_DELIVERED_PATTERNS, ColumnRole.DATE_DELIVERED, "date"),
            (self.ORDER_DATE_PATTERNS, ColumnRole.ORDER_DATE, "date"),
            (self.DELAY_PATTERNS, ColumnRole.DELAY, ["integer", "float"]),
            (self.DEFECTS_PATTERNS, ColumnRole.DEFECTS, ["integer", "float"]),
            (self.QUALITY_PATTERNS, ColumnRole.QUALITY_SCORE, ["integer", "float"]),
        ]
        
        for patterns, role, expected_types in patterns_to_check:
            if isinstance(expected_types, str):
                expected_types = [expected_types]
            
            # Check column name against patterns
            for pattern in patterns:
                if re.search(pattern, col_lower):
                    # Calculate confidence based on type match
                    type_match = detected_type in expected_types
                    confidence = 0.9 if type_match else 0.6
                    
                    if confidence > best_confidence:
                        best_confidence = confidence
                        best_match = role
                        best_reasoning = f"Column name matches pattern '{pattern}'"
                        
                        # Determine if transformation is needed
                        if role == ColumnRole.DEFECTS:
                            if self._looks_like_percentage(sample_values):
                                transformation = "convert_percentage_to_decimal"
                        elif role == ColumnRole.QUALITY_SCORE:
                            transformation = "convert_quality_to_defects"
                        elif role in [ColumnRole.DATE_PROMISED, ColumnRole.DATE_DELIVERED, ColumnRole.ORDER_DATE]:
                            if detected_type != "date":
                                transformation = "parse_date"
                    break
        
        # If no pattern matched, try to infer from content
        if best_match is None:
            best_match, best_confidence, best_reasoning, transformation = \
                self._infer_from_content(sample_values, detected_type)
        
        return ColumnMapping(
            source_column=column_name,
            target_role=best_match or ColumnRole.IGNORE,
            confidence=best_confidence,
            reasoning=best_reasoning,
            sample_values=sample_values[:5],
            detected_type=detected_type,
            transformation_needed=transformation
        )
    
    def _looks_like_percentage(self, values: List[str]) -> bool:
        """Check if values look like percentages (0-100 range)"""
        try:
            numeric = [float(v.replace('%', '').strip()) for v in values if v.strip()]
            return all(0 <= n <= 100 for n in numeric) and max(numeric) > 1
        except:
            return False
    
    def _infer_from_content(self, sample_values: List[str], detected_type: str) -> Tuple:
        """Infer column role from content when name doesn't match patterns"""
        
        # If it's a string with few unique values, might be supplier
        if detected_type == "string":
            return (ColumnRole.SUPPLIER, 0.4, "String column - possibly supplier names", None)
        
        # If it's a date, we need more context
        if detected_type == "date":
            return (ColumnRole.IGNORE, 0.3, "Date column - needs manual mapping", "parse_date")
        
        # If numeric, check the range
        try:
            numeric_values = [float(v) for v in sample_values if v.strip()]
            if all(0 <= n <= 1 for n in numeric_values):
                return (ColumnRole.DEFECTS, 0.5, "Values in 0-1 range - possibly defect rate", None)
            elif all(0 <= n <= 100 for n in numeric_values):
                return (ColumnRole.QUALITY_SCORE, 0.4, "Values in 0-100 range - possibly quality score", 
                        "convert_quality_to_defects")
            elif all(n >= 0 for n in numeric_values):
                return (ColumnRole.DELAY, 0.3, "Non-negative values - possibly delay days", None)
        except:
            pass
        
        return (ColumnRole.IGNORE, 0.2, "Could not determine column role", None)
    
    def _detect_case(self, mappings: List[ColumnMapping]) -> str:
        """
        Determine which data case (A, B, C) this data supports.
        Extended to support direct delay and defect counts.
        """
        roles = {m.target_role for m in mappings if m.confidence > 0.5}
        
        # Check for delay data - either from dates, computed delay, or direct delay
        has_dates = (ColumnRole.DATE_PROMISED in roles and ColumnRole.DATE_DELIVERED in roles)
        has_delay = ColumnRole.DELAY in roles or ColumnRole.DELAY_DIRECT in roles
        has_delay_data = has_dates or has_delay
        
        # Check for defects data - either direct, from quality score, or from counts
        has_defects_direct = ColumnRole.DEFECTS in roles or ColumnRole.QUALITY_SCORE in roles
        has_defects_counts = (ColumnRole.DEFECTIVE_COUNT in roles and 
                             (ColumnRole.TOTAL_COUNT in roles or ColumnRole.NON_DEFECTIVE_COUNT in roles))
        has_defects_data = has_defects_direct or has_defects_counts
        
        if has_delay_data and has_defects_data:
            return "mixed"
        elif has_delay_data:
            return "delay_only"
        elif has_defects_data:
            return "defects_only"
        else:
            return "unknown"
    
    def _check_mapping_issues(self, mappings: List[ColumnMapping], detected_case: str) -> List[Dict]:
        """
        Check for potential issues with the mappings.
        Extended to validate direct delay and defect count scenarios.
        """
        issues = []
        roles_found = {m.target_role: m for m in mappings if m.confidence > 0.5}
        
        # Must have supplier
        if ColumnRole.SUPPLIER not in roles_found:
            issues.append({
                "severity": "error",
                "message": "No supplier column identified. Please map a column to 'supplier'."
            })
        
        # Case-specific checks for delay_only
        if detected_case == "delay_only":
            has_dates = (ColumnRole.DATE_PROMISED in roles_found and 
                        ColumnRole.DATE_DELIVERED in roles_found)
            has_delay = ColumnRole.DELAY in roles_found
            has_delay_direct = ColumnRole.DELAY_DIRECT in roles_found
            
            if not has_dates and not has_delay and not has_delay_direct:
                issues.append({
                    "severity": "error",
                    "message": "Delay case requires either date columns (date_promised + date_delivered), a delay column, or direct delay values."
                })
            
            # Info message when using direct delay
            if has_delay_direct and not has_dates:
                issues.append({
                    "severity": "info",
                    "message": "Direct delay values detected. Date columns are not required."
                })
        
        # Case-specific checks for defects_only
        elif detected_case == "defects_only":
            has_defects = ColumnRole.DEFECTS in roles_found
            has_quality = ColumnRole.QUALITY_SCORE in roles_found
            has_defective_count = ColumnRole.DEFECTIVE_COUNT in roles_found
            has_total = ColumnRole.TOTAL_COUNT in roles_found
            has_non_defective = ColumnRole.NON_DEFECTIVE_COUNT in roles_found
            
            can_compute_defects = has_defective_count and (has_total or has_non_defective)
            
            if not has_defects and not has_quality and not can_compute_defects:
                issues.append({
                    "severity": "error",
                    "message": "Defects case requires: defects column, quality_score column, OR defective_count with total_count/non_defective_count."
                })
            
            # Info message when computing from counts
            if can_compute_defects and not has_defects:
                formula = "defective_count / total_count" if has_total else "defective_count / (defective_count + non_defective_count)"
                issues.append({
                    "severity": "info",
                    "message": f"Defect rate will be computed as: {formula}"
                })
            
            # Warning if defective count found but no denominator
            if has_defective_count and not has_total and not has_non_defective:
                issues.append({
                    "severity": "warning",
                    "message": "Defective count detected but no total_count or non_defective_count. Cannot compute defect rate."
                })
        
        # Check for low confidence mappings
        low_confidence = [m for m in mappings if 0.3 < m.confidence < 0.6]
        if low_confidence:
            issues.append({
                "severity": "warning",
                "message": f"{len(low_confidence)} column(s) have uncertain mappings. Please review."
            })
        
        return issues
        
        return issues
    
    def _get_recommendation(self, detected_case: str, issues: List[Dict]) -> str:
        """Generate a recommendation message"""
        if any(i["severity"] == "error" for i in issues):
            return "Please resolve the mapping errors before proceeding."
        
        case_names = {
            "delay_only": "Case A (Delay Only)",
            "defects_only": "Case B (Defects Only)",
            "mixed": "Case C (Mixed - Delay + Defects)"
        }
        
        case_name = case_names.get(detected_case, "Unknown")
        
        if issues:
            return f"Data appears to match {case_name}. Please review warnings before proceeding."
        
        return f"Data matches {case_name}. Ready to process."


# ============================================
# DATA NORMALIZER (Python Transformations)
# ============================================

class DataNormalizer:
    """
    Performs all data transformations using Python/Pandas.
    The LLM only suggests mappings - this class executes transformations.
    
    Responsibilities:
    - Parse and normalize dates
    - Compute delay from date differences
    - Normalize defects to 0-1 range
    - Convert quality scores to defect rates
    - Validate all data constraints
    - Log all transformations
    """
    
    # Supported date formats to try
    DATE_FORMATS = [
        '%Y-%m-%d',      # 2024-01-15
        '%d/%m/%Y',      # 15/01/2024
        '%m/%d/%Y',      # 01/15/2024
        '%Y/%m/%d',      # 2024/01/15
        '%d-%m-%Y',      # 15-01-2024
        '%d.%m.%Y',      # 15.01.2024
        '%Y%m%d',        # 20240115
        '%B %d, %Y',     # January 15, 2024
        '%d %B %Y',      # 15 January 2024
    ]
    
    def __init__(self):
        self.transformations: List[TransformationLog] = []
        self.warnings: List[ValidationWarning] = []
    
    def normalize(self, df: pd.DataFrame, mappings: List[Dict[str, Any]], 
                  target_case: str) -> IngestionResult:
        """
        Apply all transformations based on the approved mappings.
        
        Extended to support:
        - Direct delay values (no date computation)
        - Defect rate computation from counts
        
        Args:
            df: Input DataFrame
            mappings: List of approved column mappings
            target_case: Target case type ("delay_only", "defects_only", "mixed")
            
        Returns:
            IngestionResult with normalized DataFrame and metadata
        """
        self.transformations = []
        self.warnings = []
        
        result_df = pd.DataFrame()
        
        try:
            # Step 1: Apply column mappings
            result_df = self._apply_mappings(df, mappings)
            
            # Step 2: Parse and normalize dates (if present)
            result_df = self._normalize_dates(result_df)
            
            # Step 3: Handle delay - direct values OR computed from dates
            result_df = self._compute_delay(result_df, target_case, mappings)
            
            # Step 4: Handle defects - direct values, from quality, OR from counts
            result_df = self._normalize_defects(result_df, mappings, target_case)
            
            # Step 5: Clean supplier names
            result_df = self._clean_suppliers(result_df)
            
            # Step 6: Validate final data
            is_valid = self._validate_data(result_df, target_case)
            
            # Step 7: Sort by supplier and date
            result_df = self._sort_data(result_df)
            
            # Generate summary
            summary = self._generate_summary(result_df, target_case)
            
            return IngestionResult(
                success=is_valid,
                dataframe=result_df,
                column_mappings=[ColumnMapping(**m) for m in mappings],
                transformations=self.transformations,
                warnings=self.warnings,
                detected_case=target_case,
                summary=summary
            )
            
        except Exception as e:
            self.warnings.append(ValidationWarning(
                severity="error",
                message=f"Normalization failed: {str(e)}"
            ))
            return IngestionResult(
                success=False,
                dataframe=None,
                column_mappings=[ColumnMapping(**m) for m in mappings],
                transformations=self.transformations,
                warnings=self.warnings,
                detected_case=target_case,
                summary={"error": str(e)}
            )
    
    def _apply_mappings(self, df: pd.DataFrame, mappings: List[Dict]) -> pd.DataFrame:
        """Apply column mappings to create standardized DataFrame while retaining all other columns"""
        result = pd.DataFrame()
        mapped_sources = set()
        
        for mapping in mappings:
            source_col = mapping["source_column"]
            target_role = mapping["target_role"]
            
            # Handle different formats of target_role
            if isinstance(target_role, ColumnRole):
                target_role_value = target_role.value
            elif isinstance(target_role, str):
                target_role_value = target_role
            else:
                target_role_value = str(target_role)
            
            if source_col not in df.columns:
                self.warnings.append(ValidationWarning(
                    severity="warning",
                    message=f"Source column '{source_col}' not found in data",
                    column=source_col
                ))
                continue
                
            mapped_sources.add(source_col)
            
            # Skip mapping to 'ignore' but KEEP the original column
            if target_role_value == "ignore" or target_role == ColumnRole.IGNORE:
                result[source_col] = df[source_col].copy()
                continue
            
            # Map to standard column name
            result[target_role_value] = df[source_col].copy()
            
            self.transformations.append(TransformationLog(
                column=target_role_value,
                action="column_mapping",
                details=f"Mapped '{source_col}' to '{target_role_value}'",
                rows_affected=len(df)
            ))
            
        # Copy over any unmapped columns to retain custom user data
        for col in df.columns:
            if col not in mapped_sources and col not in result.columns:
                result[col] = df[col].copy()
        
        return result
    
    def _normalize_dates(self, df: pd.DataFrame) -> pd.DataFrame:
        """Parse and normalize date columns"""
        date_columns = ['date_promised', 'date_delivered', 'order_date']
        
        for col in date_columns:
            if col not in df.columns:
                continue
            
            original_count = df[col].notna().sum()
            parsed_dates = None
            
            # Try each date format
            for fmt in self.DATE_FORMATS:
                try:
                    parsed_dates = pd.to_datetime(df[col], format=fmt, errors='coerce')
                    valid_count = parsed_dates.notna().sum()
                    if valid_count >= original_count * 0.8:  # 80% success rate
                        break
                except:
                    continue
            
            # If no format worked, try pandas automatic parsing
            if parsed_dates is None or parsed_dates.notna().sum() < original_count * 0.5:
                parsed_dates = pd.to_datetime(df[col], errors='coerce', infer_datetime_format=True)
            
            # Remove timezone info if present
            if parsed_dates is not None:
                parsed_dates = parsed_dates.dt.tz_localize(None)
            
            df[col] = parsed_dates
            
            # Log invalid dates
            invalid_count = df[col].isna().sum()
            if invalid_count > 0:
                self.warnings.append(ValidationWarning(
                    severity="warning",
                    message=f"{invalid_count} invalid dates in '{col}'",
                    column=col,
                    row_count=invalid_count
                ))
            
            self.transformations.append(TransformationLog(
                column=col,
                action="date_parsing",
                details=f"Parsed dates, {original_count - invalid_count}/{original_count} valid",
                rows_affected=original_count - invalid_count
            ))
        
        return df
    
    def _compute_delay(self, df: pd.DataFrame, target_case: str, 
                        mappings: List[Dict] = None) -> pd.DataFrame:
        """
        Compute or use delay values.
        
        PRIORITY ORDER (deterministic):
        1. Use delay_direct if present (direct delay value from CSV)
        2. Use existing delay column if present
        3. Compute from date_promised and date_delivered
        4. Set to 0 for defects_only case
        
        All delay values are validated to be non-negative integers.
        """
        mappings = mappings or []
        
        # Check if we have direct delay from mappings
        has_delay_direct = 'delay_direct' in df.columns
        has_delay = 'delay' in df.columns
        has_dates = 'date_promised' in df.columns and 'date_delivered' in df.columns
        
        # CASE 1: Direct delay value provided (highest priority)
        if has_delay_direct:
            df['delay'] = pd.to_numeric(df['delay_direct'], errors='coerce').fillna(0)
            # Ensure non-negative integers
            df['delay'] = df['delay'].apply(lambda x: int(max(0, x)))
            
            # Validate: delay must be non-negative
            invalid_count = (df['delay'] < 0).sum()
            if invalid_count > 0:
                self.warnings.append(ValidationWarning(
                    severity="warning",
                    message=f"{invalid_count} negative delay values were set to 0",
                    column='delay',
                    row_count=invalid_count
                ))
            
            self.transformations.append(TransformationLog(
                column='delay',
                action="direct_delay_used",
                details="Used direct delay values from CSV (no date computation needed)",
                rows_affected=len(df)
            ))
            
            # Remove the intermediate column
            df = df.drop(columns=['delay_direct'], errors='ignore')
            
            # Create placeholder dates for compatibility if not present
            if 'date_promised' not in df.columns:
                df['date_promised'] = pd.Timestamp.now()
                df['date_delivered'] = pd.Timestamp.now()
                self.transformations.append(TransformationLog(
                    column='date_promised',
                    action="date_placeholder",
                    details="Created placeholder dates (delay was provided directly)",
                    rows_affected=len(df)
                ))
            
            return df
        
        # CASE 2: Existing delay column
        if has_delay:
            df['delay'] = pd.to_numeric(df['delay'], errors='coerce').fillna(0)
            df['delay'] = df['delay'].apply(lambda x: int(max(0, x)))
            self.transformations.append(TransformationLog(
                column='delay',
                action="delay_validation",
                details="Validated existing delay column, ensured non-negative integers",
                rows_affected=len(df)
            ))
            return df
        
        # CASE 3: Compute from dates
        if has_dates:
            df['delay'] = (df['date_delivered'] - df['date_promised']).dt.days
            df['delay'] = df['delay'].apply(lambda x: int(max(0, x)) if pd.notna(x) else 0)
            
            self.transformations.append(TransformationLog(
                column='delay',
                action="delay_computation",
                details="Computed delay as (date_delivered - date_promised) in days, minimum 0",
                rows_affected=len(df)
            ))
            return df
        
        # CASE 4: Defects-only case - set delay to 0
        if target_case == "defects_only":
            df['delay'] = 0
            self.transformations.append(TransformationLog(
                column='delay',
                action="delay_default",
                details="Set delay to 0 for defects-only case",
                rows_affected=len(df)
            ))
        
        # Create dummy dates if needed for compatibility
        if 'date_promised' not in df.columns:
            if 'order_date' in df.columns:
                df['date_promised'] = df['order_date']
                df['date_delivered'] = df['order_date']
            else:
                # Create dummy dates
                df['date_promised'] = pd.Timestamp.now()
                df['date_delivered'] = pd.Timestamp.now()
            
            self.transformations.append(TransformationLog(
                column='date_promised',
                action="date_default",
                details="Created default date columns for compatibility",
                rows_affected=len(df)
            ))
        
        return df
    
    def _normalize_defects(self, df: pd.DataFrame, mappings: List[Dict], 
                           target_case: str) -> pd.DataFrame:
        """
        Normalize defects to 0-1 range.
        
        PRIORITY ORDER (deterministic):
        1. Compute from defective_count + total_count (if both present)
        2. Compute from defective_count + non_defective_count (if both present)
        3. Convert from quality_score (if present)
        4. Normalize existing defects column
        5. Set to 0 for delay-only case
        
        All computations are performed by DETERMINISTIC Python code.
        The LLM only suggests which columns to use - never performs calculations.
        """
        # Check what columns we have
        has_defective_count = 'defective_count' in df.columns
        has_total_count = 'total_count' in df.columns
        has_non_defective_count = 'non_defective_count' in df.columns
        has_quality = 'quality_score' in df.columns
        has_defects = 'defects' in df.columns
        
        # CASE 1: Compute from defective_count + total_count
        if has_defective_count and has_total_count:
            df = self._compute_defects_from_counts(df, 'defective_count', 'total_count', 'total')
            # Remove intermediate columns
            df = df.drop(columns=['defective_count', 'total_count'], errors='ignore')
        
        # CASE 2: Compute from defective_count + non_defective_count
        elif has_defective_count and has_non_defective_count:
            df = self._compute_defects_from_counts(df, 'defective_count', 'non_defective_count', 'non_defective')
            # Remove intermediate columns
            df = df.drop(columns=['defective_count', 'non_defective_count'], errors='ignore')
        
        # CASE 3: Convert from quality_score
        elif has_quality and not has_defects:
            # Convert quality score (0-100) to defects (0-1)
            quality = pd.to_numeric(df['quality_score'], errors='coerce').fillna(100)
            
            # Determine if it's 0-100 or 0-1 scale
            if quality.max() > 1:
                # 0-100 scale: defects = (100 - quality) / 100
                df['defects'] = (100 - quality.clip(0, 100)) / 100
                details = "Converted quality_score (0-100) to defects (0-1)"
            else:
                # Already 0-1 scale: defects = 1 - quality
                df['defects'] = (1 - quality.clip(0, 1))
                details = "Converted quality_score (0-1) to defects"
            
            self.transformations.append(TransformationLog(
                column='defects',
                action="quality_to_defects",
                details=details,
                rows_affected=len(df)
            ))
        
        # CASE 4: Normalize existing defects
        elif has_defects:
            # Normalize existing defects
            defects = pd.to_numeric(df['defects'], errors='coerce').fillna(0)
            
            # Check if values are percentages (0-100) or rates (0-1)
            if defects.max() > 1:
                # Percentage: convert to rate
                df['defects'] = defects / 100
                details = "Converted defects from percentage to rate (0-1)"
            else:
                df['defects'] = defects.clip(0, 1)
                details = "Validated defects in 0-1 range"
            
            self.transformations.append(TransformationLog(
                column='defects',
                action="defects_normalization",
                details=details,
                rows_affected=len(df)
            ))
        
        # CASE 5: Delay-only case - set defects to 0
        elif target_case == "delay_only":
            df['defects'] = 0.0
            self.transformations.append(TransformationLog(
                column='defects',
                action="defects_default",
                details="Set defects to 0 for delay-only case",
                rows_affected=len(df)
            ))
        
        # Ensure defects column exists
        if 'defects' not in df.columns:
            df['defects'] = 0.0
        
        # Final validation: ensure defects in [0, 1]
        invalid_defects = ((df['defects'] < 0) | (df['defects'] > 1)).sum()
        if invalid_defects > 0:
            df['defects'] = df['defects'].clip(0, 1)
            self.warnings.append(ValidationWarning(
                severity="warning",
                message=f"{invalid_defects} defect values were outside [0,1] and clipped",
                column='defects',
                row_count=invalid_defects
            ))
        
        return df
    
    def _compute_defects_from_counts(self, df: pd.DataFrame, 
                                      defective_col: str, 
                                      denominator_col: str,
                                      denominator_type: str) -> pd.DataFrame:
        """
        DETERMINISTIC computation of defect rate from counts.
        
        This is pure Python/Pandas code - NO LLM involvement.
        
        Formula (when denominator_type == 'total'):
            defects = defective_count / total_count
        
        Formula (when denominator_type == 'non_defective'):
            defects = defective_count / (defective_count + non_defective_count)
        
        Args:
            df: Input DataFrame
            defective_col: Column name for defective item count
            denominator_col: Column name for total or non-defective count
            denominator_type: 'total' or 'non_defective'
            
        Returns:
            DataFrame with computed 'defects' column (normalized 0-1)
        """
        # Convert to numeric, handling errors
        defective = pd.to_numeric(df[defective_col], errors='coerce').fillna(0)
        denominator = pd.to_numeric(df[denominator_col], errors='coerce').fillna(0)
        
        # Ensure non-negative values
        defective = defective.clip(lower=0)
        denominator = denominator.clip(lower=0)
        
        if denominator_type == 'total':
            # Formula: defects = defective_count / total_count
            total = denominator
            formula_desc = "defective_count / total_count"
        else:
            # Formula: defects = defective_count / (defective_count + non_defective_count)
            total = defective + denominator
            formula_desc = "defective_count / (defective_count + non_defective_count)"
        
        # Compute defect rate, handling division by zero
        with np.errstate(divide='ignore', invalid='ignore'):
            defects = np.where(total > 0, defective / total, 0.0)
        
        # Normalize to [0, 1] range
        df['defects'] = pd.Series(defects, index=df.index).clip(0, 1)
        
        # Log statistics
        valid_rows = (total > 0).sum()
        zero_total_rows = (total == 0).sum()
        
        if zero_total_rows > 0:
            self.warnings.append(ValidationWarning(
                severity="warning",
                message=f"{zero_total_rows} rows had zero total items, defect rate set to 0",
                column='defects',
                row_count=zero_total_rows
            ))
        
        self.transformations.append(TransformationLog(
            column='defects',
            action="defects_computed_from_counts",
            details=f"Computed defect rate using formula: {formula_desc}. "
                    f"Processed {valid_rows} valid rows. "
                    f"Result normalized to [0, 1] range.",
            rows_affected=len(df)
        ))
        
        return df
    
    def _clean_suppliers(self, df: pd.DataFrame) -> pd.DataFrame:
        """Clean and validate supplier names"""
        if 'supplier' not in df.columns:
            self.warnings.append(ValidationWarning(
                severity="error",
                message="No supplier column found",
                column='supplier'
            ))
            return df
        
        # Clean supplier names
        original_unique = df['supplier'].nunique()
        df['supplier'] = df['supplier'].astype(str).str.strip()
        
        # Remove empty suppliers
        empty_count = (df['supplier'] == '').sum() + df['supplier'].isna().sum()
        if empty_count > 0:
            self.warnings.append(ValidationWarning(
                severity="warning",
                message=f"{empty_count} rows with empty supplier names",
                column='supplier',
                row_count=empty_count
            ))
        
        # Log unique suppliers
        self.transformations.append(TransformationLog(
            column='supplier',
            action="supplier_cleaning",
            details=f"Cleaned supplier names, {df['supplier'].nunique()} unique suppliers",
            rows_affected=len(df)
        ))
        
        return df
    
    def _validate_data(self, df: pd.DataFrame, target_case: str) -> bool:
        """Validate the final data meets all constraints"""
        is_valid = True
        
        # Must have supplier
        if 'supplier' not in df.columns:
            self.warnings.append(ValidationWarning(
                severity="error",
                message="Missing required 'supplier' column"
            ))
            is_valid = False
        
        # Must have delay >= 0
        if 'delay' in df.columns:
            invalid_delay = (df['delay'] < 0).sum()
            if invalid_delay > 0:
                self.warnings.append(ValidationWarning(
                    severity="error",
                    message=f"{invalid_delay} rows with negative delay",
                    column='delay',
                    row_count=invalid_delay
                ))
                is_valid = False
        
        # Must have defects in [0, 1]
        if 'defects' in df.columns:
            invalid_defects = ((df['defects'] < 0) | (df['defects'] > 1)).sum()
            if invalid_defects > 0:
                self.warnings.append(ValidationWarning(
                    severity="error",
                    message=f"{invalid_defects} rows with defects outside [0,1]",
                    column='defects',
                    row_count=invalid_defects
                ))
                is_valid = False
        
        # Check minimum data
        if len(df) == 0:
            self.warnings.append(ValidationWarning(
                severity="error",
                message="No data rows after processing"
            ))
            is_valid = False
        
        return is_valid
    
    def _sort_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """Sort data by supplier and date"""
        sort_cols = ['supplier']
        if 'date_promised' in df.columns:
            sort_cols.append('date_promised')
        elif 'order_date' in df.columns:
            sort_cols.append('order_date')
        
        df = df.sort_values(sort_cols).reset_index(drop=True)
        return df
    
    def _generate_summary(self, df: pd.DataFrame, target_case: str) -> Dict[str, Any]:
        """Generate a summary of the processed data"""
        summary = {
            "total_rows": len(df),
            "unique_suppliers": df['supplier'].nunique() if 'supplier' in df.columns else 0,
            "suppliers": df['supplier'].unique().tolist() if 'supplier' in df.columns else [],
            "case_type": target_case,
            "columns": list(df.columns)
        }
        
        if 'delay' in df.columns:
            summary["delay_stats"] = {
                "mean": round(df['delay'].mean(), 2),
                "max": int(df['delay'].max()),
                "pct_delayed": round((df['delay'] > 0).mean() * 100, 2)
            }
        
        if 'defects' in df.columns:
            summary["defects_stats"] = {
                "mean": round(df['defects'].mean() * 100, 2),
                "max": round(df['defects'].max() * 100, 2),
                "pct_defective": round((df['defects'] > 0).mean() * 100, 2)
            }
        
        if 'date_promised' in df.columns:
            date_range = df['date_promised'].dropna()
            if len(date_range) > 0:
                summary["date_range"] = {
                    "start": date_range.min().strftime('%Y-%m-%d'),
                    "end": date_range.max().strftime('%Y-%m-%d')
                }
        
        return summary


# ============================================
# MAIN INGESTION FUNCTION
# ============================================

def analyze_csv_for_mapping(df: pd.DataFrame) -> Dict[str, Any]:
    """
    Analyze a CSV and return LLM-style mapping suggestions.
    
    This is the entry point for the first step of ingestion:
    analyzing the data and suggesting column mappings.
    
    Args:
        df: DataFrame loaded from uploaded CSV
        
    Returns:
        Dictionary with mapping suggestions and analysis
    """
    analyzer = LLMColumnAnalyzer()
    return analyzer.analyze_csv(df)


def apply_mappings_and_normalize(df: pd.DataFrame, approved_mappings: List[Dict], 
                                  target_case: str) -> IngestionResult:
    """
    Apply approved mappings and normalize the data.
    
    This is the second step: after user approves/edits mappings,
    apply them and perform all data transformations.
    
    Args:
        df: Original DataFrame
        approved_mappings: User-approved column mappings
        target_case: Target case type
        
    Returns:
        IngestionResult with normalized data and metadata
    """
    normalizer = DataNormalizer()
    return normalizer.normalize(df, approved_mappings, target_case)


def process_csv_with_llm_mapping(df: pd.DataFrame, user_mappings: Optional[List[Dict]] = None,
                                  target_case: Optional[str] = None) -> IngestionResult:
    """
    Complete CSV processing pipeline with optional LLM mapping.
    
    If user_mappings is provided, uses those directly.
    Otherwise, analyzes the CSV and applies suggested mappings.
    
    Args:
        df: Input DataFrame
        user_mappings: Optional pre-defined mappings
        target_case: Optional target case override
        
    Returns:
        IngestionResult with processed data
    """
    if user_mappings is None:
        # Step 1: Analyze and get suggestions
        analysis = analyze_csv_for_mapping(df)
        mappings = analysis["mappings"]
        detected_case = analysis["detected_case"]
    else:
        mappings = user_mappings
        detected_case = target_case or "mixed"
    
    # Step 2: Apply mappings and normalize
    if target_case:
        detected_case = target_case
    
    return apply_mappings_and_normalize(df, mappings, detected_case)
