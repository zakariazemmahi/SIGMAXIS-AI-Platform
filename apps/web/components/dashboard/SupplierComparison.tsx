'use client';

/**
 * SupplierComparison
 *
 * GET /api/kpis/suppliers  → response.data.data.suppliers  (dropdown options)
 * GET /api/kpis/compare?ids=uuid1,uuid2 → response.data.data
 *   { suppliers:[{supplier_id,supplier_name,delivery:{otd_rate,average_delay},
 *                quality:{ppm,defect_rate},composite:{supplier_score,abc_class}}],
 *     comparison_matrix:{otd_rate:{values,best,worst},ppm:{...},supplier_score:{...}},
 *     count }
 */

import React, { useEffect, useState, useCallback } from 'react';
import axios from 'axios';
import {
  Loader2,
  AlertTriangle,
  GitCompareArrows,
  ChevronDown,
  BarChart2,
  Award,
} from 'lucide-react';

const API = process.env.NEXT_PUBLIC_SUPPLIER_API_URL ?? 'http://127.0.0.1:8000';

// ─── Types ────────────────────────────────────────────────────────────────────

interface SupplierOption {
  supplier_id: string;
  supplier_name: string;
}

interface ComparedSupplier {
  supplier_id: string;
  supplier_name: string;
  delivery: {
    otd_rate: number;
    average_delay: number;
  };
  quality: {
    ppm: number;
    defect_rate: number;
  };
  composite: {
    supplier_score: number;
    abc_class: string;
  };
}

interface MatrixEntry {
  values: Record<string, number>;
  best: number;
  worst: number;
  average?: number;
}

interface ComparisonResult {
  suppliers: ComparedSupplier[];
  comparison_matrix: {
    otd_rate?: MatrixEntry;
    ppm?: MatrixEntry;
    supplier_score?: MatrixEntry;
  };
  count: number;
}

// ─── Metric rows config ───────────────────────────────────────────────────────

interface MetricRow {
  key: keyof ComparisonResult['comparison_matrix'];
  label: string;
  unit: string;
  getValue: (s: ComparedSupplier) => number;
  higherIsBetter: boolean;
  format: (v: number) => string;
}

const METRICS: MetricRow[] = [
  {
    key: 'otd_rate',
    label: 'OTD',
    unit: '%',
    getValue: (s) => s.delivery?.otd_rate ?? 0,
    higherIsBetter: true,
    format: (v) => `${v.toFixed(1)} %`,
  },
  {
    key: 'otd_rate', // reuse matrix key — we compute from delivery directly
    label: 'Retard Moyen',
    unit: 'j',
    getValue: (s) => s.delivery?.average_delay ?? 0,
    higherIsBetter: false,
    format: (v) => `${v.toFixed(1)} j`,
  },
  {
    key: 'ppm',
    label: 'PPM',
    unit: '',
    getValue: (s) => s.quality?.ppm ?? 0,
    higherIsBetter: false,
    format: (v) => v.toLocaleString('fr-FR', { maximumFractionDigits: 0 }),
  },
  {
    key: 'ppm', // reuse for defect_rate since matrix has ppm
    label: 'Taux Défaut',
    unit: '%',
    getValue: (s) => s.quality?.defect_rate ?? 0,
    higherIsBetter: false,
    format: (v) => `${v.toFixed(2)} %`,
  },
  {
    key: 'supplier_score',
    label: 'Score Global',
    unit: '',
    getValue: (s) => s.composite?.supplier_score ?? 0,
    higherIsBetter: true,
    format: (v) => v.toFixed(1),
  },
];

// ─── Skeleton loader ──────────────────────────────────────────────────────────

function TableSkeleton() {
  return (
    <div className="animate-pulse rounded-xl border border-gray-200 bg-white shadow-sm overflow-hidden">
      <div className="p-4 border-b border-gray-200">
        <div className="h-4 w-40 rounded bg-gray-200" />
      </div>
      <div className="divide-y divide-gray-800/50">
        {[...Array(5)].map((_, i) => (
          <div key={i} className="flex gap-4 px-4 py-3">
            <div className="h-4 w-28 rounded bg-gray-200/60" />
            <div className="h-4 w-20 rounded bg-gray-200/40" />
            <div className="h-4 w-20 rounded bg-gray-200/40" />
          </div>
        ))}
      </div>
    </div>
  );
}

// ─── Select dropdown ──────────────────────────────────────────────────────────

function SupplierSelect({
  id,
  label,
  value,
  options,
  excludeId,
  onChange,
  disabled,
}: {
  id: string;
  label: string;
  value: string;
  options: SupplierOption[];
  excludeId?: string;
  onChange: (v: string) => void;
  disabled?: boolean;
}) {
  const available = options.filter((s) => s.supplier_id !== excludeId);
  return (
    <div className="space-y-1.5">
      <label htmlFor={id} className="text-xs font-medium text-gray-500 block">
        {label}
      </label>
      <div className="relative">
        <select
          id={id}
          value={value}
          disabled={disabled}
          onChange={(e) => onChange(e.target.value)}
          className="w-full appearance-none pl-3 pr-8 py-2.5 rounded-xl bg-gray-100 border border-gray-300
                     text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-blue-500/40
                     disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
        >
          <option value="">— Sélectionner un fournisseur —</option>
          {available.map((s) => (
            <option key={s.supplier_id} value={s.supplier_id}>
              {s.supplier_name}
            </option>
          ))}
        </select>
        <ChevronDown className="absolute right-2.5 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-500 pointer-events-none" />
      </div>
    </div>
  );
}

// ─── Main component ───────────────────────────────────────────────────────────

export default function SupplierComparison() {
  // ── Supplier list (for dropdowns) ──
  const [supplierOptions, setSupplierOptions] = useState<SupplierOption[]>([]);
  const [loadingOptions, setLoadingOptions] = useState(true);

  // ── Selected IDs ──
  const [idA, setIdA] = useState('');
  const [idB, setIdB] = useState('');

  // ── Comparison result ──
  const [compResult, setCompResult] = useState<ComparisonResult | null>(null);
  const [loadingComp, setLoadingComp] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // ── Fetch supplier list ──────────────────────────────────────────────────────
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        setLoadingOptions(true);
        const res = await axios.get(`${API}/api/kpis/suppliers`);
        if (!cancelled) {
          // API: { status, data: { suppliers: [...], count } }
          const list: SupplierOption[] = res.data?.data?.suppliers ?? [];
          setSupplierOptions(list);
        }
      } catch {
        if (!cancelled) setError('Impossible de charger la liste des fournisseurs.');
      } finally {
        if (!cancelled) setLoadingOptions(false);
      }
    })();
    return () => { cancelled = true; };
  }, []);

  // ── Compare ──────────────────────────────────────────────────────────────────
  const handleCompare = useCallback(async () => {
    if (!idA || !idB) return;
    setLoadingComp(true);
    setError(null);
    setCompResult(null);
    try {
      const res = await axios.get(`${API}/api/kpis/compare`, {
        params: { ids: `${idA},${idB}` },
      });
      // API: { status, data: { suppliers, comparison_matrix, count } }
      const data: ComparisonResult = res.data?.data;
      setCompResult(data);
    } catch (err: any) {
      setError(
        err?.response?.data?.detail ??
        err?.message ??
        'Impossible de charger la comparaison.',
      );
    } finally {
      setLoadingComp(false);
    }
  }, [idA, idB]);

  // ─── Highlight helpers ───────────────────────────────────────────────────────

  function cellClass(metric: MetricRow, value: number, suppliers: ComparedSupplier[]): string {
    if (suppliers.length < 2) return 'text-gray-200';
    const vals = suppliers.map((s) => metric.getValue(s));
    const best = metric.higherIsBetter ? Math.max(...vals) : Math.min(...vals);
    const worst = metric.higherIsBetter ? Math.min(...vals) : Math.max(...vals);
    if (value === best) return 'text-emerald-400 font-bold';
    if (value === worst) return 'text-red-400 font-bold';
    return 'text-gray-200';
  }

  // ─── Render ──────────────────────────────────────────────────────────────────

  return (
    <div className="space-y-6">
      {/* Title */}
      <div className="flex items-center gap-2">
        <GitCompareArrows className="w-5 h-5 text-blue-400" />
        <h2 className="text-lg font-bold text-gray-900">Comparaison Fournisseurs</h2>
      </div>

      {/* Selector card */}
      <div className="rounded-2xl border border-gray-200 bg-white shadow-sm p-5 space-y-4">
        {loadingOptions ? (
          <div className="flex items-center gap-2 text-sm text-gray-500">
            <Loader2 className="w-4 h-4 animate-spin text-blue-400" />
            Chargement des fournisseurs…
          </div>
        ) : (
          <>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <SupplierSelect
                id="supplier-a"
                label="Fournisseur A"
                value={idA}
                options={supplierOptions}
                excludeId={idB}
                onChange={setIdA}
              />
              <SupplierSelect
                id="supplier-b"
                label="Fournisseur B"
                value={idB}
                options={supplierOptions}
                excludeId={idA}
                onChange={setIdB}
              />
            </div>

            <button
              type="button"
              onClick={handleCompare}
              disabled={!idA || !idB || loadingComp}
              className={`
                w-full sm:w-auto px-6 py-2.5 rounded-xl text-sm font-medium
                flex items-center justify-center gap-2 transition-all
                ${idA && idB && !loadingComp
                  ? 'bg-blue-600 hover:bg-blue-500 text-gray-900 cursor-pointer'
                  : 'bg-gray-100 text-gray-500 cursor-not-allowed'
                }
              `}
            >
              {loadingComp ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <BarChart2 className="w-4 h-4" />
              )}
              Comparer
            </button>
          </>
        )}
      </div>

      {/* Error */}
      {error && (
        <div className="flex items-center gap-2 p-4 rounded-xl border border-red-700/40 bg-red-500/5 text-red-400 text-sm">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          {error}
        </div>
      )}

      {/* Loading comparison */}
      {loadingComp && <TableSkeleton />}

      {/* Empty state */}
      {!loadingComp && !compResult && !error && (
        <div className="flex flex-col items-center justify-center py-16 gap-3 text-gray-600">
          <GitCompareArrows className="w-10 h-10 text-gray-700" />
          <p className="text-sm">Sélectionnez 2 fournisseurs pour comparer</p>
        </div>
      )}

      {/* Comparison table */}
      {!loadingComp && compResult && (
        <>
          {/* Supplier header badges */}
          <div className="grid grid-cols-2 gap-3">
            {compResult.suppliers.map((s) => (
              <div
                key={s.supplier_id}
                className="rounded-xl border border-gray-200 bg-white shadow-sm p-4 space-y-1"
              >
                <div className="flex items-center gap-2">
                  <Award className="w-4 h-4 text-blue-400 shrink-0" />
                  <p className="text-sm font-semibold text-gray-900 truncate">
                    {s.supplier_name}
                  </p>
                </div>
                <div className="flex gap-2 flex-wrap">
                  <span className="text-xs px-2 py-0.5 rounded bg-indigo-500/10 border border-indigo-600/30 text-indigo-300">
                    Classe {s.composite?.abc_class ?? '—'}
                  </span>
                  <span className="text-xs px-2 py-0.5 rounded bg-gray-100 border border-gray-300 text-gray-500">
                    Score {s.composite?.supplier_score?.toFixed(1) ?? '—'}
                  </span>
                </div>
              </div>
            ))}
          </div>

          {/* Metrics table */}
          <div className="rounded-2xl border border-gray-200 bg-white shadow-sm overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-gray-200 bg-white/60">
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Métrique
                    </th>
                    {compResult.suppliers.map((s) => (
                      <th
                        key={s.supplier_id}
                        className="px-4 py-3 text-center text-xs font-medium text-gray-600 uppercase tracking-wider"
                      >
                        {s.supplier_name}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-800/50">
                  {METRICS.map((metric, idx) => (
                    <tr
                      key={`${metric.label}-${idx}`}
                      className="hover:bg-gray-100/30 transition-colors"
                    >
                      <td className="px-4 py-3 text-gray-500 whitespace-nowrap">
                        {metric.label}
                        {metric.unit && (
                          <span className="ml-1 text-gray-600 text-xs">({metric.unit})</span>
                        )}
                      </td>
                      {compResult.suppliers.map((s) => {
                        const val = metric.getValue(s);
                        return (
                          <td
                            key={s.supplier_id}
                            className="px-4 py-3 text-center tabular-nums"
                          >
                            <span className={cellClass(metric, val, compResult.suppliers)}>
                              {metric.format(val)}
                            </span>
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Legend */}
            <div className="flex items-center gap-4 px-4 py-3 border-t border-gray-200 bg-white/40">
              <div className="flex items-center gap-1.5 text-xs text-gray-500">
                <span className="w-2 h-2 rounded-full bg-emerald-400 inline-block" />
                Meilleur
              </div>
              <div className="flex items-center gap-1.5 text-xs text-gray-500">
                <span className="w-2 h-2 rounded-full bg-red-400 inline-block" />
                Moins bon
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
