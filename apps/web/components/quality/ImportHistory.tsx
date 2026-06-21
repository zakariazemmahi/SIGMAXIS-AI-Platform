'use client';

import React, { useCallback, useEffect, useState } from 'react';
import axios from 'axios';
import {
  AlertCircle,
  CalendarDays,
  CheckCircle2,
  FileUp,
  Inbox,
  Loader2,
  RefreshCw,
  RowsIcon,
  XCircle,
} from 'lucide-react';

const API = process.env.NEXT_PUBLIC_SUPPLIER_API_URL ?? 'http://127.0.0.1:8000';

// ─── Types ────────────────────────────────────────────────────────────────────

type ImportStatus = 'completed' | 'failed' | 'in_progress' | 'partial';

interface ImportLog {
  id: string;
  filename: string;
  status: string;
  row_count: number | null;
  started_at: string;
  anomalies_detected: number;
}

// ─── Config ───────────────────────────────────────────────────────────────────

const STATUS_CONFIG: Record<
  ImportStatus,
  { label: string; badge: string; icon: React.ElementType }
> = {
  completed: {
    label: 'Succès',
    badge: 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30',
    icon: CheckCircle2,
  },
  failed: {
    label: 'Erreur',
    badge: 'bg-red-500/20 text-red-400 border border-red-500/30',
    icon: XCircle,
  },
  partial: {
    label: 'Partiel',
    badge: 'bg-amber-500/20 text-amber-400 border border-amber-500/30',
    icon: AlertCircle,
  },
  in_progress: {
    label: 'En cours',
    badge: 'bg-blue-500/20 text-blue-400 border border-blue-500/30',
    icon: RefreshCw,
  },
};

// ─── Helpers ──────────────────────────────────────────────────────────────────

function formatDate(iso: string): string {
  return new Date(iso).toLocaleString('fr-FR', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

// ─── Skeleton row ─────────────────────────────────────────────────────────────

function SkeletonRow() {
  return (
    <tr className="animate-pulse border-b border-gray-200">
      {Array.from({ length: 5 }).map((_, i) => (
        <td key={i} className="px-4 py-3">
          <div className="h-3 w-full rounded bg-gray-100" />
        </td>
      ))}
    </tr>
  );
}

// ─── Main Component ───────────────────────────────────────────────────────────

export default function ImportHistory() {
  const [logs, setLogs] = useState<ImportLog[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // ── Fetch ──────────────────────────────────────────────────────────────────

  const fetchLogs = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await axios.get(`${API}/api/import/logs`);
      setLogs(res.data?.logs ?? []);
    } catch {
      setError('Impossible de charger l\'historique des imports.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void fetchLogs();
  }, [fetchLogs]);

  // ── Render ─────────────────────────────────────────────────────────────────

  return (
    <div className="flex flex-col gap-4">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <FileUp className="h-5 w-5 text-blue-400" />
          <h2 className="text-lg font-semibold text-gray-900">Historique des imports</h2>
          {!loading && (
            <span className="rounded-full bg-gray-100 px-2 py-0.5 text-xs text-gray-500">
              {logs.length} entrée{logs.length !== 1 ? 's' : ''}
            </span>
          )}
        </div>

        <button
          onClick={() => void fetchLogs()}
          disabled={loading}
          className="flex items-center gap-1.5 rounded-md bg-gray-100 px-3 py-1.5 text-sm text-gray-600 hover:bg-gray-200 hover:text-gray-900 transition-colors disabled:opacity-50"
        >
          {loading ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <RefreshCw className="h-4 w-4" />
          )}
          Actualiser
        </button>
      </div>

      {/* Error */}
      {error && (
        <div className="flex items-center gap-2 rounded-lg border border-red-500/30 bg-red-500/10 px-4 py-3 text-sm text-red-400">
          <AlertCircle className="h-4 w-4 shrink-0" />
          {error}
        </div>
      )}

      {/* Table */}
      <div className="overflow-hidden rounded-xl border border-gray-200 bg-white">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-gray-200 bg-gray-50/60">
                <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">
                  Fichier
                </th>
                <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">
                  <span className="flex items-center gap-1.5">
                    <CalendarDays className="h-3.5 w-3.5" />
                    Date
                  </span>
                </th>
                <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">
                  <span className="flex items-center gap-1.5">
                    <RowsIcon className="h-3.5 w-3.5" />
                    Lignes importées
                  </span>
                </th>
                <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">
                  Statut
                </th>
                <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">
                  Alertes
                </th>
              </tr>
            </thead>

            <tbody className="divide-y divide-gray-800">
              {loading ? (
                Array.from({ length: 5 }).map((_, i) => <SkeletonRow key={i} />)
              ) : logs.length === 0 ? (
                <tr>
                  <td colSpan={5} className="py-16 text-center">
                    <div className="flex flex-col items-center gap-3 text-gray-500">
                      <Inbox className="h-10 w-10 opacity-40" />
                      <p className="text-sm">Aucun import enregistré</p>
                    </div>
                  </td>
                </tr>
              ) : (
                logs.map((log) => {
                  let mappedStatus = log.status as ImportStatus;
                  if (log.status === 'completed' && log.anomalies_detected && log.anomalies_detected > 0) {
                    mappedStatus = 'partial';
                  }
                  
                  const cfg = STATUS_CONFIG[mappedStatus] ?? STATUS_CONFIG.failed;
                  const StatusIcon = cfg.icon;

                  return (
                    <tr
                      key={log.id}
                      className="hover:bg-gray-100/30 transition-colors"
                    >
                      {/* Filename */}
                      <td className="px-4 py-3 font-medium text-gray-900 max-w-[200px] truncate">
                        {log.filename}
                      </td>

                      {/* Date */}
                      <td className="px-4 py-3 text-gray-500 whitespace-nowrap">
                        {log.started_at ? formatDate(log.started_at) : '—'}
                      </td>

                      {/* Row count */}
                      <td className="px-4 py-3 text-gray-600">
                        {log.row_count !== null && log.row_count !== undefined
                          ? log.row_count.toLocaleString('fr-FR')
                          : <span className="text-gray-600">—</span>}
                      </td>

                      {/* Status badge */}
                      <td className="px-4 py-3">
                        <span
                          className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium ${cfg.badge}`}
                        >
                          <StatusIcon className={`h-3.5 w-3.5 ${mappedStatus === 'in_progress' ? 'animate-spin' : ''}`} />
                          {cfg.label}
                        </span>
                      </td>

                      {/* Alertes message */}
                      <td className="px-4 py-3 max-w-[240px]">
                        {log.anomalies_detected > 0 ? (
                          <span className="text-xs text-amber-600 font-medium">
                            {log.anomalies_detected} alerte(s)
                          </span>
                        ) : (
                          <span className="text-gray-400">—</span>
                        )}
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
