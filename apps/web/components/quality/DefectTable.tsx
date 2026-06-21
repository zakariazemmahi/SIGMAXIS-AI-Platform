'use client';

import { useEffect, useState } from 'react';
import axios from 'axios';
import {
  ShieldAlert,
  Loader2,
  AlertTriangle,
  ChevronDown,
  RotateCcw,
  CheckCircle2,
  XCircle,
} from 'lucide-react';

const API = process.env.NEXT_PUBLIC_SUPPLIER_API_URL ?? 'http://127.0.0.1:8000';

type Severity = 'all' | 'critical' | 'high' | 'medium' | 'low';

interface Defect {
  id: number;
  supplier_id: string;
  defect_type: string;
  severity: 'critical' | 'high' | 'medium' | 'low';
  qty_defective: number | null;
  qty_inspected: number | null;
  is_recurrence: boolean;
  created_at: string;
}

const SEVERITY_STYLES: Record<string, string> = {
  critical:
    'bg-red-500/20 text-red-400 ring-1 ring-red-500/40',
  high:
    'bg-orange-500/20 text-orange-400 ring-1 ring-orange-500/40',
  medium:
    'bg-amber-500/20 text-amber-400 ring-1 ring-amber-500/40',
  low:
    'bg-green-500/20 text-green-400 ring-1 ring-green-500/40',
};

const SEVERITY_LABELS: Record<string, string> = {
  critical: 'Critique',
  high: 'Élevé',
  medium: 'Moyen',
  low: 'Faible',
};

function computePPM(defective: number | null, inspected: number | null): string {
  if (!inspected || inspected === 0 || defective === null) return '—';
  return ((defective / inspected) * 1_000_000).toFixed(0);
}

function formatDate(iso: string): string {
  try {
    return new Date(iso).toLocaleDateString('fr-FR', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
    });
  } catch {
    return iso;
  }
}

export default function DefectTable() {
  const [defects, setDefects] = useState<Defect[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [severity, setSeverity] = useState<Severity>('all');

  const fetchDefects = async (sev: Severity) => {
    setLoading(true);
    setError(null);
    try {
      const params: Record<string, string> = {};
      if (sev !== 'all') params.severity = sev;

      const res = await axios.get(`${API}/api/quality/defects`, { params });
      const payload = res.data.data ?? res.data;
      setDefects(payload.defects ?? []);
      setTotal(payload.total ?? 0);
    } catch {
      setError('Impossible de charger les défauts qualité.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchDefects(severity);
  }, [severity]);

  return (
    <div className="flex flex-col gap-4">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <ShieldAlert className="h-5 w-5 text-red-400" />
          <h2 className="text-lg font-semibold text-gray-900">
            Défauts Qualité
          </h2>
          {!loading && (
            <span className="rounded-full bg-gray-100 px-2.5 py-0.5 text-xs font-medium text-gray-600 ring-1 ring-gray-700">
              {total} enregistrement{total !== 1 ? 's' : ''}
            </span>
          )}
        </div>

        <div className="flex items-center gap-2">
          {/* Severity filter */}
          <div className="relative">
            <select
              value={severity}
              onChange={(e) => setSeverity(e.target.value as Severity)}
              className="appearance-none rounded-lg bg-gray-100 py-2 pl-3 pr-8 text-sm text-gray-900 ring-1 ring-gray-700 focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="all">Toutes les sévérités</option>
              <option value="critical">Critique</option>
              <option value="high">Élevé</option>
              <option value="medium">Moyen</option>
              <option value="low">Faible</option>
            </select>
            <ChevronDown className="pointer-events-none absolute right-2 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-500" />
          </div>

          <button
            onClick={() => fetchDefects(severity)}
            disabled={loading}
            className="flex items-center gap-1.5 rounded-lg bg-gray-100 px-3 py-2 text-sm text-gray-600 ring-1 ring-gray-700 transition hover:bg-gray-200 disabled:opacity-50"
          >
            <RotateCcw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
            Actualiser
          </button>
        </div>
      </div>

      {/* Error */}
      {error && (
        <div className="flex items-center gap-2 rounded-lg bg-red-500/10 px-4 py-3 text-sm text-red-400 ring-1 ring-red-500/30">
          <AlertTriangle className="h-4 w-4 shrink-0" />
          {error}
        </div>
      )}

      {/* Skeleton */}
      {loading && (
        <div className="space-y-2">
          <div className="h-10 animate-pulse rounded-lg bg-gray-100" />
          {[...Array(6)].map((_, i) => (
            <div key={i} className="h-12 animate-pulse rounded-lg bg-gray-100/60" />
          ))}
        </div>
      )}

      {/* Table */}
      {!loading && defects.length > 0 && (
        <div className="overflow-x-auto rounded-xl ring-1 ring-gray-200">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-gray-200 bg-white">
                <th className="px-4 py-3 text-left font-semibold text-gray-500">Date</th>
                <th className="px-4 py-3 text-left font-semibold text-gray-500">
                  Fournisseur ID
                </th>
                <th className="px-4 py-3 text-left font-semibold text-gray-500">
                  Type de défaut
                </th>
                <th className="px-4 py-3 text-left font-semibold text-gray-500">
                  Sévérité
                </th>
                <th className="px-4 py-3 text-right font-semibold text-gray-500">
                  Défectueux
                </th>
                <th className="px-4 py-3 text-right font-semibold text-gray-500">
                  Inspecté
                </th>
                <th className="px-4 py-3 text-right font-semibold text-gray-500">
                  PPM
                </th>
                <th className="px-4 py-3 text-center font-semibold text-gray-500">
                  Récurrence
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-800 bg-gray-50">
              {defects.map((d) => (
                <tr key={d.id} className="transition hover:bg-white/60">
                  <td className="whitespace-nowrap px-4 py-3 text-gray-600">
                    {formatDate(d.created_at)}
                  </td>
                  <td className="px-4 py-3 font-mono text-xs text-gray-500">
                    {d.supplier_id}
                  </td>
                  <td className="px-4 py-3 text-gray-900">{d.defect_type}</td>
                  <td className="px-4 py-3">
                    <span
                      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                        SEVERITY_STYLES[d.severity] ?? ''
                      }`}
                    >
                      {SEVERITY_LABELS[d.severity] ?? d.severity}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-right font-medium text-gray-900">
                    {(d.qty_defective ?? 0).toLocaleString('fr-FR')}
                  </td>
                  <td className="px-4 py-3 text-right text-gray-600">
                    {(d.qty_inspected ?? 0).toLocaleString('fr-FR')}
                  </td>
                  <td className="px-4 py-3 text-right font-semibold text-blue-400">
                    {computePPM(d.qty_defective, d.qty_inspected)}
                  </td>
                  <td className="px-4 py-3 text-center">
                    {d.is_recurrence ? (
                      <span className="inline-flex items-center gap-1 rounded-full bg-red-500/15 px-2.5 py-0.5 text-xs font-medium text-red-400 ring-1 ring-red-500/30">
                        <CheckCircle2 className="h-3 w-3" />
                        Oui
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 rounded-full bg-gray-200/50 px-2.5 py-0.5 text-xs font-medium text-gray-500 ring-1 ring-gray-600/40">
                        <XCircle className="h-3 w-3" />
                        Non
                      </span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Empty state */}
      {!loading && !error && defects.length === 0 && (
        <div className="flex flex-col items-center justify-center gap-3 rounded-xl bg-white py-12 ring-1 ring-gray-200">
          <ShieldAlert className="h-10 w-10 text-gray-600" />
          <p className="text-sm text-gray-500">Aucun défaut trouvé pour ce filtre.</p>
        </div>
      )}
    </div>
  );
}
