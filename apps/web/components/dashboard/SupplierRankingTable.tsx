'use client';

/**
 * SIGMAXIS Platform — SupplierRankingTable
 *
 * Fetches GET /api/kpis/suppliers → response.data.data.suppliers
 * Each supplier: { supplier_id, supplier_name, rank,
 *   delivery: { otd_rate, average_delay, late_rate },
 *   quality:  { ppm, defect_rate },
 *   composite: { supplier_score, abc_class, risk_score, trend }
 * }
 */

import React, { useEffect, useState, useMemo, useCallback } from 'react';
import {
  Loader2,
  AlertTriangle,
  Search,
  ChevronUp,
  ChevronDown,
  TrendingUp,
  TrendingDown,
  Minus,
  Eye,
  ListOrdered,
} from 'lucide-react';
import axios from 'axios';

const API = process.env.NEXT_PUBLIC_SUPPLIER_API_URL ?? 'http://127.0.0.1:8000';

// ── Types ────────────────────────────────────────────────

interface SupplierDelivery {
  otd_rate: number;
  average_delay: number;
  late_rate: number;
}

interface SupplierQuality {
  ppm: number;
  defect_rate: number;
}

interface SupplierComposite {
  supplier_score: number;
  abc_class: string;
  risk_score: number;
  trend: string;
}

interface Supplier {
  supplier_id: string;
  supplier_name: string;
  rank: number;
  delivery: SupplierDelivery;
  quality: SupplierQuality;
  composite: SupplierComposite;
}

type SortField = 'supplier_name' | 'composite.supplier_score' | 'delivery.otd_rate' | 'quality.ppm' | 'composite.abc_class' | 'rank';
type SortDir = 'asc' | 'desc';

// ── Helpers ──────────────────────────────────────────────

function scoreColor(score: number): string {
  if (score >= 90) return 'text-emerald-400';
  if (score >= 70) return 'text-blue-400';
  if (score >= 50) return 'text-amber-400';
  return 'text-red-400';
}

function scoreBg(score: number): string {
  if (score >= 90) return 'bg-emerald-500/10';
  if (score >= 70) return 'bg-blue-500/10';
  if (score >= 50) return 'bg-amber-500/10';
  return 'bg-red-500/10';
}

function abcBadge(cls: string) {
  const styles: Record<string, string> = {
    A: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30',
    B: 'bg-amber-500/15 text-amber-400 border-amber-500/30',
    C: 'bg-red-500/15 text-red-400 border-red-500/30',
  };
  return (
    <span
      className={`inline-flex items-center justify-center px-2.5 py-0.5 rounded-md border text-xs font-bold ${styles[cls] ?? styles['C']}`}
    >
      {cls}
    </span>
  );
}

function trendIcon(trend: string) {
  if (trend === 'improving')
    return (
      <span className="flex items-center gap-0.5 text-emerald-400 text-xs font-medium">
        <TrendingUp size={14} />↑
      </span>
    );
  if (trend === 'degrading')
    return (
      <span className="flex items-center gap-0.5 text-red-400 text-xs font-medium">
        <TrendingDown size={14} />↓
      </span>
    );
  return (
    <span className="flex items-center gap-0.5 text-gray-500 text-xs font-medium">
      <Minus size={14} />→
    </span>
  );
}

function rankBadge(rank: number) {
  if (rank === 1)
    return (
      <span className="inline-flex items-center justify-center w-7 h-7 rounded-lg bg-yellow-500/20 text-yellow-400 text-sm font-bold border border-yellow-500/30">
        🥇
      </span>
    );
  if (rank === 2)
    return (
      <span className="inline-flex items-center justify-center w-7 h-7 rounded-lg bg-gray-400/20 text-gray-600 text-sm font-bold border border-gray-400/30">
        🥈
      </span>
    );
  if (rank === 3)
    return (
      <span className="inline-flex items-center justify-center w-7 h-7 rounded-lg bg-amber-700/20 text-amber-500 text-sm font-bold border border-amber-700/30">
        🥉
      </span>
    );
  return (
    <span className="inline-flex items-center justify-center w-7 h-7 rounded-lg bg-gray-100 text-gray-500 text-xs font-medium">
      {rank}
    </span>
  );
}

// ── Skeleton ─────────────────────────────────────────────

function SkeletonRow() {
  return (
    <tr className="border-b border-gray-200/50 animate-pulse">
      {Array.from({ length: 8 }).map((_, i) => (
        <td key={i} className="px-4 py-3">
          <div className="h-4 bg-gray-200 rounded w-3/4" />
        </td>
      ))}
    </tr>
  );
}

// ── Props ────────────────────────────────────────────────

interface SupplierRankingTableProps {
  onSelectSupplier?: (supplierId: string) => void;
}

// ── Main Component ───────────────────────────────────────

export default function SupplierRankingTable({
  onSelectSupplier,
}: SupplierRankingTableProps) {
  const [suppliers, setSuppliers] = useState<Supplier[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState('');
  const [sortField, setSortField] = useState<SortField>('rank');
  const [sortDir, setSortDir] = useState<SortDir>('asc');

  useEffect(() => {
    let cancelled = false;
    async function fetchSuppliers() {
      try {
        setLoading(true);
        setError(null);
        // Response: { status, data: { suppliers: [...], count } }
        const res = await axios.get(`${API}/api/kpis/suppliers`);
        if (!cancelled) setSuppliers(res.data.data.suppliers ?? []);
      } catch (err: any) {
        if (!cancelled) {
          setError(
            err?.response?.data?.detail ??
              'Impossible de charger le classement.',
          );
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    fetchSuppliers();
    return () => {
      cancelled = true;
    };
  }, []);

  const handleSort = useCallback(
    (field: SortField) => {
      if (sortField === field) {
        setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'));
      } else {
        setSortField(field);
        setSortDir(field === 'supplier_name' ? 'asc' : 'asc');
      }
    },
    [sortField],
  );

  const getValue = (s: Supplier, field: SortField): string | number => {
    switch (field) {
      case 'supplier_name': return s.supplier_name;
      case 'composite.supplier_score': return s.composite.supplier_score;
      case 'delivery.otd_rate': return s.delivery.otd_rate;
      case 'quality.ppm': return s.quality.ppm;
      case 'composite.abc_class': return s.composite.abc_class;
      case 'rank': return s.rank;
      default: return 0;
    }
  };

  const filtered = useMemo(() => {
    let items = [...suppliers];

    if (search.trim()) {
      const q = search.toLowerCase();
      items = items.filter((s) =>
        s.supplier_name.toLowerCase().includes(q),
      );
    }

    items.sort((a, b) => {
      const va = getValue(a, sortField);
      const vb = getValue(b, sortField);
      let cmp = 0;
      if (typeof va === 'string' && typeof vb === 'string') {
        cmp = va.localeCompare(vb, 'fr');
      } else {
        cmp = (va as number) - (vb as number);
      }
      return sortDir === 'asc' ? cmp : -cmp;
    });

    return items;
  }, [suppliers, search, sortField, sortDir]);

  function SortHeader({
    label,
    field,
  }: {
    label: string;
    field: SortField;
  }) {
    const active = sortField === field;
    return (
      <button
        onClick={() => handleSort(field)}
        className="flex items-center gap-1 text-xs font-medium uppercase tracking-wider text-gray-500 hover:text-gray-900 transition-colors"
      >
        {label}
        {active &&
          (sortDir === 'asc' ? (
            <ChevronUp size={12} />
          ) : (
            <ChevronDown size={12} />
          ))}
      </button>
    );
  }

  // Error
  if (error) {
    return (
      <div className="flex items-center justify-center py-16 text-red-400">
        <AlertTriangle className="h-5 w-5 mr-2" />
        <span className="text-sm">{error}</span>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Header + search */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3">
        <h2 className="text-lg font-semibold text-gray-900 flex items-center gap-2">
          <ListOrdered className="h-5 w-5 text-blue-400" />
          Classement Fournisseurs
        </h2>
        <div className="relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-gray-500" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Rechercher un fournisseur…"
            className="pl-9 pr-4 py-2 rounded-xl bg-gray-100/60 border border-gray-300 text-sm text-gray-200 placeholder-gray-500 focus:outline-none focus:ring-2 focus:ring-blue-500/40 focus:border-blue-500/40 transition-all w-64"
          />
        </div>
      </div>

      {/* Table */}
      <div className="rounded-2xl border border-gray-200 bg-white shadow-sm backdrop-blur-sm overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr className="border-b border-gray-200">
                <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">
                  Rang
                </th>
                <th className="px-4 py-3 text-left">
                  <SortHeader label="Nom" field="supplier_name" />
                </th>
                <th className="px-4 py-3 text-left">
                  <SortHeader label="Score" field="composite.supplier_score" />
                </th>
                <th className="px-4 py-3 text-left">
                  <SortHeader label="OTD%" field="delivery.otd_rate" />
                </th>
                <th className="px-4 py-3 text-left">
                  <SortHeader label="PPM" field="quality.ppm" />
                </th>
                <th className="px-4 py-3 text-left">
                  <SortHeader label="ABC" field="composite.abc_class" />
                </th>
                <th className="px-4 py-3 text-center text-xs font-medium uppercase tracking-wider text-gray-500">
                  Tendance
                </th>
                <th className="px-4 py-3 text-center text-xs font-medium uppercase tracking-wider text-gray-500">
                  Actions
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-800/50">
              {loading &&
                Array.from({ length: 5 }).map((_, i) => (
                  <SkeletonRow key={i} />
                ))}
              {!loading && filtered.length === 0 && (
                <tr>
                  <td
                    colSpan={8}
                    className="px-4 py-8 text-center text-gray-500 text-sm"
                  >
                    Aucun fournisseur trouvé.
                  </td>
                </tr>
              )}
              {!loading &&
                filtered.map((supplier) => (
                  <tr
                    key={supplier.supplier_id}
                    className="hover:bg-gray-100/30 transition-colors cursor-pointer"
                    onClick={() => onSelectSupplier?.(supplier.supplier_id)}
                  >
                    <td className="px-4 py-3">{rankBadge(supplier.rank)}</td>
                    <td className="px-4 py-3">
                      <span className="text-sm font-medium text-gray-900">
                        {supplier.supplier_name}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`inline-flex items-center px-2 py-0.5 rounded-md text-sm font-bold tabular-nums ${scoreColor(supplier.composite.supplier_score)} ${scoreBg(supplier.composite.supplier_score)}`}
                      >
                        {supplier.composite.supplier_score.toFixed(1)}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <span className="text-sm tabular-nums text-gray-600">
                        {supplier.delivery.otd_rate.toFixed(1)}%
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <span className="text-sm tabular-nums text-gray-600">
                        {supplier.quality.ppm.toLocaleString('fr-FR')}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      {abcBadge(supplier.composite.abc_class)}
                    </td>
                    <td className="px-4 py-3 text-center">
                      {trendIcon(supplier.composite.trend)}
                    </td>
                    <td className="px-4 py-3 text-center">
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          onSelectSupplier?.(supplier.supplier_id);
                        }}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-blue-500/10 text-blue-400 border border-blue-500/20 text-xs font-medium hover:bg-blue-500/20 transition-colors"
                      >
                        <Eye size={12} />
                        Voir
                      </button>
                    </td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>

        {/* Footer */}
        <div className="border-t border-gray-200 px-4 py-3 text-xs text-gray-500">
          {!loading && (
            <>
              {filtered.length} fournisseur{filtered.length !== 1 ? 's' : ''}{' '}
              affiché{filtered.length !== 1 ? 's' : ''}
              {search && ` sur ${suppliers.length}`}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
