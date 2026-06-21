'use client';

/**
 * SIGMAXIS Platform — RiskDistributionChart
 *
 * Fetches GET /api/kpis/global → response.data.data
 *
 * Uses:
 *   - abc_summary.A  → Faible  (Low risk)
 *   - abc_summary.B  → Moyen   (Medium risk)
 *   - abc_summary.C  → Élevé   (High risk)
 *   - suppliers_at_risk (array) → Critique (Critical) + top-5 list
 *
 * PieChart: Faible(émeraude) | Moyen(bleu) | Élevé(ambre) | Critique(rouge)
 * List: top 5 suppliers_at_risk with risk_score badge
 */

import React, { useEffect, useState, useMemo } from 'react';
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
  ShieldAlert,
  ShieldCheck,
  Shield,
  ShieldX,
  TrendingUp,
  TrendingDown,
  Minus,
} from 'lucide-react';
import axios from 'axios';

const API = process.env.NEXT_PUBLIC_SUPPLIER_API_URL ?? 'http://127.0.0.1:8000';

// ── Types ────────────────────────────────────────────────

interface ABCSummary {
  A: number;
  B: number;
  C: number;
  total: number;
}

interface SupplierAtRisk {
  supplier_id: string;
  supplier_name: string;
  score: number;
  risk_score: number;
  trend: string;
}

interface GlobalKPIData {
  abc_summary: ABCSummary;
  suppliers_at_risk: SupplierAtRisk[];
  total_suppliers: number;
  // other fields not needed here
}

// ── Risk Config ──────────────────────────────────────────

const RISK_CONFIG = {
  low: {
    label: 'Faible',
    color: '#34d399',
    bgColor: 'bg-emerald-500/10',
    borderColor: 'border-emerald-500/30',
    textColor: 'text-emerald-400',
    icon: ShieldCheck,
  },
  medium: {
    label: 'Moyen',
    color: '#60a5fa',
    bgColor: 'bg-blue-500/10',
    borderColor: 'border-blue-500/30',
    textColor: 'text-blue-400',
    icon: Shield,
  },
  high: {
    label: 'Élevé',
    color: '#f59e0b',
    bgColor: 'bg-amber-500/10',
    borderColor: 'border-amber-500/30',
    textColor: 'text-amber-400',
    icon: ShieldAlert,
  },
  critical: {
    label: 'Critique',
    color: '#ef4444',
    bgColor: 'bg-red-500/10',
    borderColor: 'border-red-500/30',
    textColor: 'text-red-400',
    icon: ShieldX,
  },
} as const;

type RiskLevel = keyof typeof RISK_CONFIG;

// ── Helpers ──────────────────────────────────────────────

function trendIcon(trend: string) {
  if (trend === 'improving')
    return <TrendingUp size={14} className="text-emerald-400" />;
  if (trend === 'degrading')
    return <TrendingDown size={14} className="text-red-400" />;
  return <Minus size={14} className="text-gray-500" />;
}

function riskScoreBadge(score: number) {
  let cls = 'text-emerald-400 border-emerald-500/30 bg-emerald-500/10';
  if (score >= 70) cls = 'text-red-400 border-red-500/30 bg-red-500/10';
  else if (score >= 40) cls = 'text-amber-400 border-amber-500/30 bg-amber-500/10';
  return (
    <span
      className={`text-xs font-bold tabular-nums px-2 py-0.5 rounded border ${cls}`}
    >
      {score.toFixed(1)}
    </span>
  );
}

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

// ── Custom Label ─────────────────────────────────────────

function renderCustomLabel({
  cx, cy, midAngle, innerRadius, outerRadius, percent,
}: any) {
  if (percent < 0.05) return null;
  const RADIAN = Math.PI / 180;
  const radius = innerRadius + (outerRadius - innerRadius) * 0.5;
  const x = cx + radius * Math.cos(-midAngle * RADIAN);
  const y = cy + radius * Math.sin(-midAngle * RADIAN);
  return (
    <text
      x={x}
      y={y}
      fill="white"
      textAnchor="middle"
      dominantBaseline="central"
      fontSize={12}
      fontWeight="bold"
    >
      {`${(percent * 100).toFixed(0)}%`}
    </text>
  );
}

// ── Main Component ───────────────────────────────────────

export default function RiskDistributionChart() {
  const [data, setData] = useState<GlobalKPIData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    async function fetchGlobal() {
      try {
        setLoading(true);
        setError(null);
        // Response: { status, data: GlobalKPIData }
        const res = await axios.get(`${API}/api/kpis/global`);
        if (!cancelled) setData(res.data.data);
      } catch (err: any) {
        if (!cancelled) {
          setError(
            err?.response?.data?.detail ??
              'Impossible de charger les données de risque.',
          );
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    fetchGlobal();
    return () => {
      cancelled = true;
    };
  }, []);

  // Build bucket counts from abc_summary + suppliers_at_risk
  const buckets = useMemo(() => {
    if (!data) return [] as { level: RiskLevel; count: number }[];

    const { abc_summary, suppliers_at_risk } = data;
    return [
      { level: 'low' as RiskLevel, count: abc_summary?.A ?? 0 },
      { level: 'medium' as RiskLevel, count: abc_summary?.B ?? 0 },
      { level: 'high' as RiskLevel, count: abc_summary?.C ?? 0 },
      { level: 'critical' as RiskLevel, count: suppliers_at_risk?.length ?? 0 },
    ];
  }, [data]);

  const totalBucket = useMemo(
    () => buckets.reduce((acc, b) => acc + b.count, 0) || 1,
    [buckets],
  );

  const pieData = useMemo(
    () =>
      buckets
        .filter((b) => b.count > 0)
        .map((b) => ({
          name: RISK_CONFIG[b.level].label,
          value: b.count,
          percentage: ((b.count / totalBucket) * 100).toFixed(1),
          color: RISK_CONFIG[b.level].color,
        })),
    [buckets, totalBucket],
  );

  const top5AtRisk = useMemo(
    () =>
      [...(data?.suppliers_at_risk ?? [])]
        .sort((a, b) => b.risk_score - a.risk_score)
        .slice(0, 5),
    [data],
  );

  // Loading
  if (loading) {
    return (
      <div className="flex items-center justify-center py-16">
        <Loader2 className="h-8 w-8 animate-spin text-blue-400" />
        <span className="ml-3 text-gray-500 text-sm">Analyse des risques…</span>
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

  return (
    <div className="space-y-4">
      <div className="mb-4">
        <h2 className="text-lg font-semibold text-gray-900 flex items-center gap-2">
          <ShieldAlert className="h-5 w-5 text-blue-400" />
          Criticité
        </h2>
        <p className="text-gray-500 text-sm mt-1">Affiche le niveau de risque associé aux fournisseurs et facilite l'identification des points nécessitant une attention particulière.</p>
      </div>

      {/* Summary cards */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        {buckets.map((bucket) => {
          const cfg = RISK_CONFIG[bucket.level];
          const Icon = cfg.icon;
          const pct = ((bucket.count / totalBucket) * 100).toFixed(1);
          return (
            <div
              key={bucket.level}
              className={`rounded-2xl border ${cfg.borderColor} ${cfg.bgColor} p-4 transition-all duration-300 hover:scale-[1.02]`}
            >
              <div className="flex items-center justify-between mb-2">
                <Icon className={`h-4 w-4 ${cfg.textColor}`} />
                <span
                  className={`text-xl font-bold tabular-nums ${cfg.textColor}`}
                >
                  {bucket.count}
                </span>
              </div>
              <div className={`text-xs font-medium ${cfg.textColor}`}>
                {cfg.label}
              </div>
              <div className="text-[10px] text-gray-500 mt-0.5">{pct}%</div>
            </div>
          );
        })}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {/* Pie Chart */}
        <div className="rounded-2xl border border-gray-200 bg-white shadow-sm backdrop-blur-sm p-5">
          <h3 className="text-sm font-medium text-gray-500 mb-4">
            Répartition par niveau de risque
          </h3>
          {pieData.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-12 text-gray-600">
              <ShieldCheck className="h-10 w-10 mb-3" />
              <p className="text-sm">Aucune donnée de risque</p>
            </div>
          ) : (
            <ResponsiveContainer width="100%" height={300}>
              <PieChart>
                <Pie
                  data={pieData}
                  cx="50%"
                  cy="50%"
                  innerRadius={55}
                  outerRadius={100}
                  paddingAngle={3}
                  dataKey="value"
                  stroke="none"
                  labelLine={false}
                  label={renderCustomLabel}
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
          )}
        </div>

        {/* Top 5 suppliers at risk */}
        <div className="rounded-2xl border border-gray-200 bg-white shadow-sm backdrop-blur-sm p-5">
          <h3 className="text-sm font-medium text-gray-500 mb-4">
            Fournisseurs à risque critique
          </h3>
          {top5AtRisk.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-12 text-gray-600">
              <ShieldCheck className="h-10 w-10 mb-3" />
              <p className="text-sm">Aucun fournisseur à risque élevé</p>
            </div>
          ) : (
            <div className="space-y-2">
              {top5AtRisk.map((s) => (
                <div
                  key={s.supplier_id}
                  className="flex items-center justify-between px-3 py-2.5 rounded-xl border border-red-500/20 bg-red-500/5 transition-colors hover:opacity-90"
                >
                  <div className="flex items-center gap-2 min-w-0">
                    <span
                      className="w-2 h-2 rounded-full flex-shrink-0 bg-red-400"
                    />
                    <span className="text-sm text-gray-900 truncate">
                      {s.supplier_name}
                    </span>
                  </div>
                  <div className="flex items-center gap-2 flex-shrink-0">
                    {trendIcon(s.trend)}
                    {riskScoreBadge(s.risk_score)}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
