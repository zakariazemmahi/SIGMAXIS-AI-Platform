'use client';

import { useEffect, useState } from 'react';
import axios from 'axios';
import {
  AlertTriangle,
  RefreshCw,
  Loader2,
  ShieldAlert,
  Activity,
  ClipboardList,
} from 'lucide-react';

const API = process.env.NEXT_PUBLIC_SUPPLIER_API_URL ?? 'http://127.0.0.1:8000';

interface PFMEARecord {
  id: number;
  failure_mode: string;
  severity_score: number;
  occurrence_score: number;
  detection_score: number;
  rpn: number;
  component_id: string | null;
}

interface PFMEASummary {
  records: PFMEARecord[];
  high_rpn_count: number;
  avg_rpn: number;
}

function getRpnBadge(rpn: number): { label: string; className: string } {
  if (rpn >= 200) {
    return {
      label: String(rpn),
      className:
        'inline-flex items-center rounded-full bg-red-500/20 px-2.5 py-0.5 text-xs font-semibold text-red-400 ring-1 ring-red-500/40',
    };
  }
  if (rpn >= 100) {
    return {
      label: String(rpn),
      className:
        'inline-flex items-center rounded-full bg-amber-500/20 px-2.5 py-0.5 text-xs font-semibold text-amber-400 ring-1 ring-amber-500/40',
    };
  }
  return {
    label: String(rpn),
    className:
      'inline-flex items-center rounded-full bg-green-500/20 px-2.5 py-0.5 text-xs font-semibold text-green-400 ring-1 ring-green-500/40',
  };
}

function ScoreBadge({ value }: { value: number }) {
  return (
    <span className="inline-flex h-7 w-7 items-center justify-center rounded-md bg-gray-800 text-xs font-bold text-gray-200 ring-1 ring-gray-700">
      {value}
    </span>
  );
}

export default function PFMEAPanel() {
  const [data, setData] = useState<PFMEASummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [updating, setUpdating] = useState(false);
  const [updateResult, setUpdateResult] = useState<string | null>(null);

  const fetchSummary = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await axios.get(`${API}/api/quality/pfmea/summary`);
      const raw = res.data.data ?? res.data;
      // Backend returns: {total_records, high_rpn_count, avg_rpn, max_rpn, high_rpn_items}
      // Frontend expects: {records, high_rpn_count, avg_rpn}
      setData({
        records: raw.records ?? raw.high_rpn_items ?? [],
        high_rpn_count: raw.high_rpn_count ?? 0,
        avg_rpn: raw.avg_rpn ?? 0,
      });
    } catch {
      setError('Impossible de charger les donnees PFMEA.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchSummary();
  }, []);

  const handleAutoUpdate = async () => {
    setUpdating(true);
    setUpdateResult(null);
    try {
      await axios.post(`${API}/api/quality/pfmea/auto-update`);
      setUpdateResult('Mise à jour effectuée avec succès.');
      await fetchSummary();
    } catch {
      setUpdateResult('Échec de la mise à jour automatique.');
    } finally {
      setUpdating(false);
    }
  };

  return (
    <div className="flex flex-col gap-4">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <ClipboardList className="h-5 w-5 text-blue-400" />
          <h2 className="text-lg font-semibold text-white">Analyse PFMEA</h2>
        </div>
        <button
          onClick={handleAutoUpdate}
          disabled={updating || loading}
          className="flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white transition hover:bg-blue-500 disabled:opacity-50"
        >
          {updating ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <RefreshCw className="h-4 w-4" />
          )}
          Mettre à jour auto
        </button>
      </div>

      {updateResult && (
        <div
          className={`rounded-lg px-4 py-2 text-sm font-medium ${
            updateResult.includes('succès')
              ? 'bg-green-500/10 text-green-400 ring-1 ring-green-500/30'
              : 'bg-red-500/10 text-red-400 ring-1 ring-red-500/30'
          }`}
        >
          {updateResult}
        </div>
      )}

      {/* KPI Cards */}
      {loading ? (
        <div className="grid grid-cols-2 gap-3">
          {[0, 1].map((i) => (
            <div
              key={i}
              className="h-20 animate-pulse rounded-xl bg-gray-800"
            />
          ))}
        </div>
      ) : data ? (
        <div className="grid grid-cols-2 gap-3">
          <div className="flex flex-col gap-1 rounded-xl bg-gray-900 p-4 ring-1 ring-gray-800">
            <div className="flex items-center gap-2 text-sm text-gray-400">
              <Activity className="h-4 w-4 text-blue-400" />
              RPN Moyen
            </div>
            <span className="text-2xl font-bold text-white">
              {data.avg_rpn != null ? data.avg_rpn.toFixed(1) : '—'}
            </span>
          </div>
          <div className="flex flex-col gap-1 rounded-xl bg-gray-900 p-4 ring-1 ring-gray-800">
            <div className="flex items-center gap-2 text-sm text-gray-400">
              <ShieldAlert className="h-4 w-4 text-red-400" />
              RPN ≥ 200
            </div>
            <span className="text-2xl font-bold text-red-400">
              {data.high_rpn_count ?? 0}
            </span>
          </div>
        </div>
      ) : null}

      {/* Error */}
      {error && (
        <div className="flex items-center gap-2 rounded-lg bg-red-500/10 px-4 py-3 text-sm text-red-400 ring-1 ring-red-500/30">
          <AlertTriangle className="h-4 w-4 shrink-0" />
          {error}
        </div>
      )}

      {/* Table */}
      {loading ? (
        <div className="space-y-2">
          {[...Array(5)].map((_, i) => (
            <div
              key={i}
              className="h-12 animate-pulse rounded-lg bg-gray-800"
            />
          ))}
        </div>
      ) : data && data.records && data.records.length > 0 ? (
        <div className="overflow-x-auto rounded-xl ring-1 ring-gray-800">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-gray-800 bg-gray-900">
                <th className="px-4 py-3 text-left font-semibold text-gray-400">
                  Mode de défaillance
                </th>
                <th className="px-4 py-3 text-center font-semibold text-gray-400">
                  Sévérité
                </th>
                <th className="px-4 py-3 text-center font-semibold text-gray-400">
                  Occurrence
                </th>
                <th className="px-4 py-3 text-center font-semibold text-gray-400">
                  Détection
                </th>
                <th className="px-4 py-3 text-center font-semibold text-gray-400">
                  RPN
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-800 bg-gray-950">
              {data.records.map((record) => {
                const badge = getRpnBadge(record.rpn);
                return (
                  <tr
                    key={record.id}
                    className="transition hover:bg-gray-900/60"
                  >
                    <td className="px-4 py-3 font-medium text-white">
                      {record.failure_mode}
                      {record.component_id && (
                        <span className="ml-2 text-xs text-gray-500">
                          #{record.component_id}
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-center">
                      <ScoreBadge value={record.severity_score} />
                    </td>
                    <td className="px-4 py-3 text-center">
                      <ScoreBadge value={record.occurrence_score} />
                    </td>
                    <td className="px-4 py-3 text-center">
                      <ScoreBadge value={record.detection_score} />
                    </td>
                    <td className="px-4 py-3 text-center">
                      <span className={badge.className}>{badge.label}</span>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      ) : !loading && !error ? (
        <div className="flex flex-col items-center justify-center gap-3 rounded-xl bg-gray-900 py-12 ring-1 ring-gray-800">
          <ClipboardList className="h-10 w-10 text-gray-600" />
          <p className="text-sm text-gray-500">Aucun enregistrement PFMEA disponible.</p>
        </div>
      ) : null}
    </div>
  );
}
