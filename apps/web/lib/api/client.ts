'use client';

/**
 * SIGMAXIS Platform — API Client
 * 
 * Centralized HTTP client for all backend API calls.
 * Uses axios with consistent error handling and base URL configuration.
 */

import axios, { AxiosInstance, AxiosError } from 'axios';

const API_BASE_URL = process.env.NEXT_PUBLIC_SUPPLIER_API_URL ?? 'http://127.0.0.1:8000';

// Create a configured axios instance
const api: AxiosInstance = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
  headers: {
    'Accept': 'application/json',
  },
});

// ============================================
// IMPORT / INGESTION
// ============================================

export interface ImportStats {
  total_rows: number;
  rows_inserted: number;
  rows_skipped: number;
  rows_with_errors: number;
  anomalies_detected: number;
  suppliers_found: string[];
}

export interface ImportResult {
  status: string;
  import_id: string;
  filename: string;
  mode: string;
  dataset_version: number;
  stats: ImportStats;
  quality_report: any;
}

export interface ImportLog {
  id: string;
  workspace_id: string | null;
  filename: string;
  mode: string;
  row_count: number;
  rows_inserted: number;
  rows_skipped: number;
  rows_with_errors: number;
  anomalies_detected: number;
  dataset_version: number;
  status: string;
  started_at: string | null;
  completed_at: string | null;
  quality_report?: any;
}

/**
 * Upload a CSV file for ingestion.
 */
export async function uploadCSV(
  file: File,
  mode: 'incremental' | 'full_reload' = 'incremental',
  workspaceId?: string,
): Promise<ImportResult> {
  const formData = new FormData();
  formData.append('file', file);
  formData.append('mode', mode);
  if (workspaceId) formData.append('workspace_id', workspaceId);

  const response = await api.post('/api/import/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return response.data;
}

/**
 * List import history.
 */
export async function getImportLogs(
  workspaceId?: string,
  limit: number = 50,
): Promise<{ count: number; logs: ImportLog[] }> {
  const params: any = { limit };
  if (workspaceId) params.workspace_id = workspaceId;
  const response = await api.get('/api/import/logs', { params });
  return response.data;
}

/**
 * Get detailed import log with quality report.
 */
export async function getImportDetail(importId: string): Promise<ImportLog> {
  const response = await api.get(`/api/import/logs/${importId}`);
  return response.data;
}


// ============================================
// DATA QUALITY
// ============================================

export interface QualityCheck {
  name: string;
  passed: boolean;
  message: string;
  penalty: number;
  details?: any;
}

export interface QualityAnomaly {
  row: number;
  field: string;
  issue: string;
  value?: any;
  severity: string;
  message?: string;
  expected_range?: string;
}

export interface DataSufficiency {
  total_rows: number;
  ml_ready: boolean;
  min_rows_needed: number;
  per_supplier: Record<string, { row_count: number; sufficient: boolean }>;
  date_span_months: number;
  trend_ready: boolean;
  date_range?: { start: string; end: string };
}

export interface QualityReport {
  filename: string;
  timestamp: string;
  overall_score: number;
  grade: string;
  row_count: number;
  column_count: number;
  separator_detected: string;
  checks: QualityCheck[];
  anomalies: QualityAnomaly[];
  warnings: any[];
  data_sufficiency: DataSufficiency;
  column_coverage: any;
  summary_stats: any;
  original_columns: string[];
  mapped_columns: string[];
  unmapped_columns: string[];
}

export interface DefectIncident {
  id: string;
  supplier_id: string;
  defect_type: string | null;
  defect_code: string | null;
  severity: string | null;
  qty_defective: number;
  qty_inspected: number | null;
  ppm: number | null;
  cause_category: string | null;
  cause_text: string | null;
  detection_method: string | null;
  period: string | null;
  is_recurrence: boolean;
  created_at: string | null;
}

export interface QualitySummary {
  total_defects: number;
  severity_distribution: Record<string, number>;
  top_causes: Record<string, number>;
  avg_ppm: number;
  periods: { period: string; avg_ppm: number; count: number }[];
}

/**
 * Validate a CSV file WITHOUT importing (pre-import quality gate).
 */
export async function validateCSV(
  file: File,
  workspaceId?: string,
): Promise<QualityReport> {
  const formData = new FormData();
  formData.append('file', file);
  if (workspaceId) formData.append('workspace_id', workspaceId);

  const response = await api.post('/api/quality/validate', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return response.data;
}

/**
 * Get quality report from a completed import.
 */
export async function getQualityReport(importId: string): Promise<any> {
  const response = await api.get(`/api/quality/report/${importId}`);
  return response.data;
}

/**
 * List defect incidents with filters.
 */
export async function getDefects(params: {
  workspace_id?: string;
  supplier_id?: string;
  severity?: string;
  period?: string;
  limit?: number;
  offset?: number;
}): Promise<{ total: number; defects: DefectIncident[] }> {
  const response = await api.get('/api/quality/defects', { params });
  return response.data;
}

/**
 * Get quality summary statistics.
 */
export async function getQualitySummary(
  workspaceId?: string,
): Promise<QualitySummary> {
  const params: any = {};
  if (workspaceId) params.workspace_id = workspaceId;
  const response = await api.get('/api/quality/summary', { params });
  return response.data;
}


// ============================================
// EXPORT DEFAULT INSTANCE
// ============================================

export default api;
