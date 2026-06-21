'use client';

/**
 * SIGMAXIS Platform — ABCCategorization
 *
 * Fetches GET /api/kpis/abc → response.data.data
 * Response: {
 *   classification: {
 *     A: [{ supplier_id, supplier_name, score, risk_score, trend }],
 *     B: [...],
 *     C: [...]
 *   },
 *   summary: { A: number, B: number, C: number, total: number }
 * }
 */

import React, { useEffect, useState } from 'react';
import {
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  Tooltip,
  Legend,
} from 'recharts';
import {
  Loader2,
  AlertTriangle,
  BarChart3,
  Star,
  AlertCircle,
  XCircle,
} from 'lucide-react';
import axios from 'axios';

const API = process.env.NEXT_PUBLIC_SUPPLIER_API_URL ?? 'http://127.0.0.1:8000';

// ── Types ────────────────────────────────────────────────

interface ABCSupplierItem {
  supplier_id: string;
  supplier_name: string;
  score: number;
  risk_score?: number;
  trend?: string;
}

interface ABCSummary {
  A: number;
  B: number;
  C: number;
  total: number;
}

interface ABCApiData {
  classification: {
    A: ABCSupplierItem[];
    B: ABCSupplierItem[];
    C: ABCSupplierItem[];
  };
  summary: ABCSummary;
}

// ── Config ───────────────────────────────────────────────

const CLASS_CONFIG = {
  A: {
    label: 'Classe A',
    subtitle: 'Excellents',
    color: '#34d399',
    bgColor: 'bg-emerald-500/10',
    borderColor: 'border-emerald-500/30',
    textColor: 'text-emerald-400',
    icon: Star,
    description: 'Performance supérieure',
  },
  B: {
    label: 'Classe B',
    subtitle: 'Acceptables',
    color: '#f59e0b',
    bgColor: 'bg-amber-500/10',
    borderColor: 'border-amber-500/30',
    textColor: 'text-amber-400',
    icon: AlertCircle,
    description: 'Performance moyenne',
  },
  C: {
    label: 'Classe C',
    subtitle: 'À risque',
    color: '#ef4444',
    bgColor: 'bg-red-500/10',
    borderColor: 'border-red-500/30',
    textColor: 'text-red-400',
    icon: XCircle,
    description: 'Performance insuffisante',
  },
} as const;

// ── Custom Tooltip ───────────────────────────────────────

function CustomTooltip({ active, payload }: any) {
  if (!active || !payload?.length) return null;
  const { name, value, payload: data } = payload[0];
  return (
    <div className="rounded-xl bg-gray-100/95 backdrop-blur-sm border border-gray-300 px-4 py-3 shadow-xl">
      <p className="text-sm font-medium text-gray-900">{name}</p>
      <p className="text-xs text-gray-500 mt-1">
        {value} fournisseur{value !== 1 ? 's' : ''} ({data.percentage}%)
      </p>
    </div>
  );
}

// ── Skeleton ─────────────────────────────────────────────

function SkeletonCard() {
  return (
    <div className="rounded-2xl border border-gray-200 bg-white shadow-sm p-5 animate-pulse">
      <div className="h-3 w-20 bg-gray-200 rounded mb-3" />
      <div className="h-8 w-16 bg-gray-200 rounded" />
    </div>
  );
}

// ── Main Component ───────────────────────────────────────

export default function ABCCategorization() {
  const [data, setData] = useState<ABCApiData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;

    async function fetchABC() {
      try {
        setLoading(true);
        setError(null);
        // Response: { status, data: { classification: {...}, summary: {...} } }
        const res = await axios.get(`${API}/api/kpis/abc`);
        if (!cancelled) setData(res.data.data);
      } catch (err: any) {
        if (!cancelled) {
          setError(
            err?.response?.data?.detail ??
              'Impossible de charger la catégorisation ABC.',
          );
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    fetchABC();
    return () => {
      cancelled = true;
    };
  }, []);

  // Loading
  if (loading) {
    return (
      <div className="space-y-4">
        <div className="flex items-center gap-2">
          <Loader2 className="h-5 w-5 animate-spin text-blue-400" />
          <span className="text-gray-500 text-sm">
            Chargement de l&apos;analyse ABC…
          </span>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          {[0, 1, 2].map((i) => (
            <SkeletonCard key={i} />
          ))}
        </div>
      </div>
    );
  }

  // Error
  if (error || !data) {
    return (
      <div className="flex items-center justify-center py-16 text-red-400">
        <AlertTriangle className="h-5 w-5 mr-2" />
        <span className="text-sm">{error ?? 'Erreur inconnue'}</span>
      </div>
    );
  }

  const { classification, summary } = data;
  const total = summary.total || 1;

  // Check if truly empty
  const isEmpty =
    classification.A.length === 0 &&
    classification.B.length === 0 &&
    classification.C.length === 0;

  if (isEmpty) {
    return (
      <div className="flex flex-col items-center justify-center py-16 text-gray-600">
        <BarChart3 className="h-10 w-10 mb-3" />
        <p className="text-sm">Aucun fournisseur classifié</p>
      </div>
    );
  }

  // Pie data
  const pieData = (['A', 'B', 'C'] as const).map((cls) => ({
    name: CLASS_CONFIG[cls].label,
    value: classification[cls].length,
    percentage:
      total > 0
        ? ((classification[cls].length / total) * 100).toFixed(1)
        : '0',
    color: CLASS_CONFIG[cls].color,
  }));

  return (
    <div className="space-y-4">
      <h2 className="text-lg font-semibold text-gray-900 flex items-center gap-2">
        <BarChart3 className="h-5 w-5 text-blue-400" />
        Catégorisation ABC
      </h2>

      {/* Summary Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        {(['A', 'B', 'C'] as const).map((cls) => {
          const cfg = CLASS_CONFIG[cls];
          const Icon = cfg.icon;
          const count = classification[cls].length;
          const pct = total > 0 ? ((count / total) * 100).toFixed(1) : '0';

          return (
            <div
              key={cls}
              className={`rounded-2xl border ${cfg.borderColor} ${cfg.bgColor} p-5 transition-all duration-300 hover:scale-[1.02]`}
            >
              <div className="flex items-center justify-between mb-3">
                <div className="flex items-center gap-2">
                  <Icon className={`h-5 w-5 ${cfg.textColor}`} />
                  <span className={`text-sm font-semibold ${cfg.textColor}`}>
                    {cfg.label}
                  </span>
                </div>
                <span
                  className={`text-2xl font-bold tabular-nums ${cfg.textColor}`}
                >
                  {count}
                </span>
              </div>
              <div className="text-xs text-gray-500">
                {pct}% du total · {cfg.description}
              </div>
            </div>
          );
        })}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {/* Pie Chart */}
        <div className="rounded-2xl border border-gray-200 bg-white shadow-sm backdrop-blur-sm p-5">
          <h3 className="text-sm font-medium text-gray-500 mb-4">
            Répartition
          </h3>
          <ResponsiveContainer width="100%" height={280}>
            <PieChart>
              <Pie
                data={pieData}
                cx="50%"
                cy="50%"
                innerRadius={60}
                outerRadius={100}
                paddingAngle={4}
                dataKey="value"
                stroke="none"
              >
                {pieData.map((entry, i) => (
                  <Cell key={i} fill={entry.color} />
                ))}
              </Pie>
              <Tooltip content={<CustomTooltip />} />
              <Legend
                formatter={(value: string) => (
                  <span className="text-xs text-gray-500">{value}</span>
                )}
              />
            </PieChart>
          </ResponsiveContainer>
        </div>

        {/* 3-column supplier list */}
        <div className="rounded-2xl border border-gray-200 bg-white shadow-sm backdrop-blur-sm p-5">
          <h3 className="text-sm font-medium text-gray-500 mb-4">
            Fournisseurs par classe
          </h3>
          <div className="grid grid-cols-3 gap-3 max-h-[280px] overflow-y-auto">
            {(['A', 'B', 'C'] as const).map((cls) => {
              const cfg = CLASS_CONFIG[cls];
              return (
                <div key={cls} className="space-y-1.5">
                  <div
                    className={`text-xs font-bold ${cfg.textColor} uppercase tracking-wider pb-1.5 border-b ${cfg.borderColor}`}
                  >
                    {cfg.subtitle}
                  </div>
                  {classification[cls].length === 0 && (
                    <p className="text-xs text-gray-600 italic">Aucun</p>
                  )}
                  {classification[cls].map((s) => (
                    <div
                      key={s.supplier_id}
                      className="flex items-center justify-between gap-1 group"
                    >
                      <span className="text-xs text-gray-600 truncate group-hover:text-gray-900 transition-colors">
                        {s.supplier_name}
                      </span>
                      <span
                        className={`text-[10px] font-mono tabular-nums ${cfg.textColor} flex-shrink-0`}
                      >
                        {s.score.toFixed(0)}
                      </span>
                    </div>
                  ))}
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
}
