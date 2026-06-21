'use client';

/**
 * ImportUploadPanel
 * POST /api/import/upload — multipart form, field name: 'file'
 * Success: { success: true, message, import_id, summary: { filename, total_rows, suppliers, date_range } }
 * Error:   { detail: string } | { detail: { message, errors: [] } }
 */

import React, { useState, useCallback, useRef } from 'react';
import axios from 'axios';
import {
  Upload,
  FileSpreadsheet,
  CheckCircle,
  XCircle,
  Loader2,
  RotateCcw,
  ArrowUpFromLine,
  Trash2,
  FileText,
  Users,
  Hash,
  CalendarDays,
} from 'lucide-react';

const API = process.env.NEXT_PUBLIC_SUPPLIER_API_URL ?? 'http://127.0.0.1:8000';

// ─── Types ────────────────────────────────────────────────────────────────────

interface ImportSummary {
  filename: string;
  total_rows: number;
  suppliers: number;
  date_range?: string;
}

interface ImportSuccess {
  success: true;
  message: string;
  import_id: string | number;
  summary: ImportSummary;
}

type UploadState = 'idle' | 'uploading' | 'success' | 'error';

interface ImportUploadPanelProps {
  onImportComplete?: (result: ImportSuccess) => void;
}

// ─── Component ────────────────────────────────────────────────────────────────

export default function ImportUploadPanel({ onImportComplete }: ImportUploadPanelProps) {
  const [file, setFile] = useState<File | null>(null);
  const [state, setState] = useState<UploadState>('idle');
  const [progress, setProgress] = useState(0);
  const [result, setResult] = useState<ImportSuccess | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [errorDetails, setErrorDetails] = useState<string[]>([]);
  const [isDragging, setIsDragging] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  // ── File selection ──────────────────────────────────────────────────────────

  const handleFileSelect = useCallback((selected: File) => {
    const ext = selected.name.split('.').pop()?.toLowerCase();
    if (ext !== 'csv') {
      setErrorMsg('Seuls les fichiers .csv sont acceptés.');
      setErrorDetails([]);
      setState('error');
      return;
    }
    setFile(selected);
    setState('idle');
    setErrorMsg(null);
    setErrorDetails([]);
    setResult(null);
    setProgress(0);
  }, []);

  const handleDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault();
      setIsDragging(false);
      const dropped = e.dataTransfer.files[0];
      if (dropped) handleFileSelect(dropped);
    },
    [handleFileSelect],
  );

  const handleDragOver = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(true);
  }, []);

  const handleDragLeave = useCallback(() => setIsDragging(false), []);

  // ── Upload ──────────────────────────────────────────────────────────────────

  const handleUpload = useCallback(async () => {
    if (!file) return;
    setState('uploading');
    setProgress(0);
    setErrorMsg(null);
    setErrorDetails([]);

    const formData = new FormData();
    formData.append('file', file);

    try {
      const res = await axios.post<ImportSuccess>(
        `${API}/api/import/upload`,
        formData,
        {
          headers: { 'Content-Type': 'multipart/form-data' },
          onUploadProgress: (evt) => {
            if (evt.total) {
              setProgress(Math.round((evt.loaded / evt.total) * 100));
            }
          },
        },
      );
      setResult(res.data);
      setState('success');
      onImportComplete?.(res.data);
    } catch (err: any) {
      const detail = err?.response?.data?.detail;
      if (typeof detail === 'string') {
        setErrorMsg(detail);
        setErrorDetails([]);
      } else if (typeof detail === 'object' && detail !== null) {
        setErrorMsg(detail.message ?? "Erreur lors de l'import.");
        setErrorDetails(Array.isArray(detail.errors) ? detail.errors : []);
      } else {
        setErrorMsg(err.message ?? "Erreur lors de l'import.");
        setErrorDetails([]);
      }
      setState('error');
    }
  }, [file, onImportComplete]);

  // ── Reset ───────────────────────────────────────────────────────────────────

  const handleReset = useCallback(() => {
    setFile(null);
    setState('idle');
    setProgress(0);
    setResult(null);
    setErrorMsg(null);
    setErrorDetails([]);
    if (fileInputRef.current) fileInputRef.current.value = '';
  }, []);

  // ── Render ──────────────────────────────────────────────────────────────────

  return (
    <div className="space-y-5">

      {/* ── Drag-drop zone (shown when not uploading / not final state) ── */}
      {state !== 'success' && (
        <div
          onDrop={handleDrop}
          onDragOver={handleDragOver}
          onDragLeave={handleDragLeave}
          onClick={() => fileInputRef.current?.click()}
          className={`
            relative border-2 border-dashed rounded-xl p-10 text-center cursor-pointer
            transition-all duration-200
            ${isDragging
              ? 'border-blue-500 bg-blue-500/5'
              : file
              ? 'border-emerald-600/60 bg-emerald-500/5'
              : 'border-gray-300 bg-white/40 hover:border-gray-500 hover:bg-gray-100/30'
            }
          `}
        >
          <input
            ref={fileInputRef}
            type="file"
            accept=".csv"
            className="hidden"
            onChange={(e) => {
              if (e.target.files?.[0]) handleFileSelect(e.target.files[0]);
            }}
          />

          {file ? (
            <div className="flex flex-col items-center gap-3">
              <FileSpreadsheet className="w-12 h-12 text-emerald-400" />
              <div>
                <p className="font-medium text-gray-900">{file.name}</p>
                <p className="text-sm text-gray-500 mt-0.5">
                  {(file.size / 1024).toFixed(1)} Ko
                </p>
              </div>
              <button
                type="button"
                onClick={(e) => { e.stopPropagation(); handleReset(); }}
                className="flex items-center gap-1 text-xs text-red-400 hover:text-red-300 transition-colors"
              >
                <Trash2 className="w-3 h-3" />
                Supprimer
              </button>
            </div>
          ) : (
            <div className="flex flex-col items-center gap-3">
              <ArrowUpFromLine className="w-12 h-12 text-gray-600" />
              <div>
                <p className="font-medium text-gray-600">
                  Glissez votre fichier CSV ici
                </p>
                <p className="text-sm text-gray-500 mt-1">ou cliquez pour parcourir</p>
              </div>
              <button
                type="button"
                onClick={(e) => { e.stopPropagation(); fileInputRef.current?.click(); }}
                className="mt-1 px-4 py-2 rounded-lg bg-gray-100 border border-gray-300 text-sm text-gray-600
                           hover:bg-gray-200 hover:text-gray-900 transition-colors"
              >
                Choisir un fichier CSV
              </button>
              <p className="text-xs text-gray-600">Uniquement les fichiers .csv</p>
            </div>
          )}
        </div>
      )}

      {/* ── Upload progress bar ─────────────────────────────────────────────── */}
      {state === 'uploading' && (
        <div className="space-y-3">
          <div className="flex items-center justify-between text-sm">
            <span className="flex items-center gap-2 text-blue-300">
              <Loader2 className="w-4 h-4 animate-spin" />
              Envoi en cours…
            </span>
            <span className="font-mono text-gray-500">{progress}%</span>
          </div>
          <div className="w-full h-2 bg-gray-100 rounded-full overflow-hidden">
            <div
              className="h-full bg-blue-500 transition-all duration-200 rounded-full"
              style={{ width: `${progress}%` }}
            />
          </div>
          <p className="text-xs text-gray-500 text-center">{file?.name}</p>
        </div>
      )}

      {/* ── Upload button ───────────────────────────────────────────────────── */}
      {state !== 'uploading' && state !== 'success' && (
        <button
          type="button"
          onClick={handleUpload}
          disabled={!file || state === 'uploading'}
          className={`
            w-full py-3 rounded-xl text-sm font-medium transition-all
            flex items-center justify-center gap-2
            ${file
              ? 'bg-blue-600 hover:bg-blue-500 text-gray-900 cursor-pointer'
              : 'bg-gray-100 text-gray-500 cursor-not-allowed'
            }
          `}
        >
          <Upload className="w-4 h-4" />
          Importer le fichier
        </button>
      )}

      {/* ── Success card ────────────────────────────────────────────────────── */}
      {state === 'success' && result && (
        <div className="rounded-xl border border-emerald-700/40 bg-emerald-500/5 overflow-hidden">
          {/* Header */}
          <div className="flex items-center gap-3 p-5 border-b border-emerald-700/30">
            <div className="w-10 h-10 rounded-xl bg-emerald-500/10 flex items-center justify-center">
              <CheckCircle className="w-6 h-6 text-emerald-400" />
            </div>
            <div>
              <p className="font-semibold text-gray-900">Import réussi</p>
              <p className="text-sm text-emerald-300/80">{result.message}</p>
            </div>
          </div>

          {/* Summary grid */}
          <div className="p-5 grid grid-cols-2 sm:grid-cols-4 gap-3">
            <SummaryTile
              icon={<FileText className="w-4 h-4 text-gray-500" />}
              label="Fichier"
              value={result.summary.filename}
              mono={false}
            />
            <SummaryTile
              icon={<Hash className="w-4 h-4 text-blue-400" />}
              label="Lignes"
              value={result.summary.total_rows.toLocaleString('fr-FR')}
            />
            <SummaryTile
              icon={<Users className="w-4 h-4 text-indigo-400" />}
              label="Fournisseurs"
              value={result.summary.suppliers.toLocaleString('fr-FR')}
            />
            {result.summary.date_range && (
              <SummaryTile
                icon={<CalendarDays className="w-4 h-4 text-amber-400" />}
                label="Période"
                value={result.summary.date_range}
                mono={false}
              />
            )}
          </div>

          {/* Actions */}
          <div className="px-5 pb-5 flex justify-end">
            <button
              type="button"
              onClick={handleReset}
              className="flex items-center gap-2 px-4 py-2 rounded-lg bg-gray-100 hover:bg-gray-200
                         border border-gray-300 text-sm text-gray-600 transition-colors"
            >
              <RotateCcw className="w-4 h-4" />
              Nouvel import
            </button>
          </div>
        </div>
      )}

      {/* ── Error alert ─────────────────────────────────────────────────────── */}
      {state === 'error' && errorMsg && (
        <div className="rounded-xl border border-red-700/40 bg-red-500/5 p-5 space-y-3">
          <div className="flex items-start gap-3">
            <XCircle className="w-5 h-5 text-red-400 mt-0.5 shrink-0" />
            <div className="flex-1 min-w-0">
              <p className="font-semibold text-gray-900">Échec de l&apos;import</p>
              <p className="text-sm text-red-300 mt-0.5 break-words">{errorMsg}</p>
            </div>
          </div>

          {errorDetails.length > 0 && (
            <ul className="ml-8 space-y-1 list-disc list-inside">
              {errorDetails.map((e, i) => (
                <li key={i} className="text-xs text-red-400/80">{e}</li>
              ))}
            </ul>
          )}

          <div className="flex justify-end">
            <button
              type="button"
              onClick={handleReset}
              className="flex items-center gap-2 px-4 py-2 rounded-lg bg-gray-100 hover:bg-gray-200
                         border border-gray-300 text-sm text-gray-600 transition-colors"
            >
              <RotateCcw className="w-4 h-4" />
              Réessayer
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

// ─── Summary tile helper ──────────────────────────────────────────────────────

function SummaryTile({
  icon,
  label,
  value,
  mono = true,
}: {
  icon: React.ReactNode;
  label: string;
  value: string | number;
  mono?: boolean;
}) {
  return (
    <div className="bg-gray-100/50 rounded-lg px-3 py-2.5 space-y-1">
      <div className="flex items-center gap-1.5">
        {icon}
        <span className="text-xs text-gray-500">{label}</span>
      </div>
      <p className={`text-sm font-semibold text-gray-900 truncate ${mono ? 'font-mono' : ''}`}>
        {value}
      </p>
    </div>
  );
}
