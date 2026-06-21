'use client';

/**
 * SIGMAXIS Platform — GlobalKPIPanel
 *
 * Fetches GET /api/kpis/global → response.data.data
 * Displays 6 KPI cards + top performers + suppliers at risk count.
 */

import React, { useEffect, useState } from 'react';
import {
  Loader2,
  TrendingUp,
  TrendingDown,
  Minus,
  Clock,
  AlertTriangle,
  Users,
  Truck,
  Bug,
  Award,
  ShieldAlert,
  Star,
} from 'lucide-react';
import axios from 'axios';

const API = process.env.NEXT_PUBLIC_SUPPLIER_API_URL ?? 'http://127.0.0.1:8000';

// ── Types ────────────────────────────────────────────────

interface GlobalDelivery {
  otd_rate: number;
  average_delay: number;
  max_delay: number;
  late_rate: number;
  delivery_volume: number;
  total_deliveries: number;
}

interface GlobalQuality {
  ppm: number;
  defect_rate: number;
  critical_defect_rate: number;
  recurrence_rate: number;
  total_defect_incidents: number;
}

interface ABCSummary {
  A: number;
  B: number;
  C: number;
  total: number;
}

interface TopPerformer {
  supplier_id: string;
  supplier_name: string;
  score: number;
  abc_class: string;
}

interface SupplierAtRisk {
  supplier_id: string;
  supplier_name: string;
  score: number;
  risk_score: number;
  trend: string;
}

interface GlobalKPIData {
  global_delivery: GlobalDelivery;
  global_quality: GlobalQuality;
  abc_summary: ABCSummary;
  total_suppliers: number;
  top_performers: TopPerformer[];
  bottom_performers: TopPerformer[];
  suppliers_at_risk: SupplierAtRisk[];
}

// ── Helpers ──────────────────────────────────────────────

function otdColor(rate: number): string {
  if (rate >= 95) return 'text-emerald-400';
  if (rate >= 85) return 'text-amber-400';
  return 'text-red-400';
}

function otdBorder(rate: number): string {
  if (rate >= 95) return 'border-emerald-500/30';
  if (rate >= 85) return 'border-amber-500/30';
  return 'border-red-500/30';
}

function ppmColor(ppm: number): string {
  if (ppm <= 1000) return 'text-emerald-400';
  if (ppm <= 5000) return 'text-amber-400';
  return 'text-red-400';
}

function ppmBorder(ppm: number): string {
  if (ppm <= 1000) return 'border-emerald-500/30';
  if (ppm <= 5000) return 'border-amber-500/30';
  return 'border-red-500/30';
}

function trendBadge(trend: string) {
  if (trend === 'improving')
    return <TrendingUp size={14} className="text-emerald-400" />;
  if (trend === 'degrading')
    return <TrendingDown size={14} className="text-red-400" />;
  return <Minus size={14} className="text-gray-500" />;
}

function abcBadge(cls: string) {
  const styles: Record<string, string> = {
    A: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30',
    B: 'bg-amber-500/15 text-amber-400 border-amber-500/30',
    C: 'bg-red-500/15 text-red-400 border-red-500/30',
  };
  return (
    <span
      className={`inline-flex items-center justify-center w-6 h-6 rounded border text-xs font-bold ${styles[cls] ?? styles['C']}`}
    >
      {cls}
    </span>
  );
}

// ── Skeleton ─────────────────────────────────────────────

function SkeletonCard() {
  return (
    <div className="rounded-2xl border border-gray-200 bg-white shadow-sm p-5 animate-pulse">
      <div className="h-3 w-20 bg-gray-200 rounded mb-3" />
      <div className="h-8 w-28 bg-gray-200 rounded" />
    </div>
  );
}

// ── KPI Card ─────────────────────────────────────────────

interface KPICardProps {
  icon: React.ReactNode;
  label: string;
  value: string | number;
  valueClass?: string;
  borderClass?: string;
  sub?: React.ReactNode;
}

function KPICard({
  icon,
  label,
  value,
  valueClass = 'text-gray-900',
  borderClass = 'border-gray-200',
  sub,
}: KPICardProps) {
  return (
    <div
      className={`relative overflow-hidden rounded-2xl border bg-white shadow-sm backdrop-blur-sm p-5 transition-all duration-300 hover:scale-[1.02] hover:shadow-lg ${borderClass}`}
    >
      <div className="absolute inset-0 bg-gradient-to-br from-white/[0.03] to-transparent pointer-events-none" />
      <div className="relative flex items-start justify-between">
        <div className="flex flex-col gap-1">
          <span className="text-gray-500 text-xs font-medium uppercase tracking-wider">
            {label}
          </span>
          <span className={`text-2xl font-bold tabular-nums ${valueClass}`}>
            {value}
          </span>
          {sub && <div className="mt-1">{sub}</div>}
        </div>
        <div className="p-2 rounded-xl bg-gray-100/50">{icon}</div>
      </div>
    </div>
  );
}

// ── Main Component ───────────────────────────────────────

export default function GlobalKPIPanel() {
  const [data, setData] = useState<GlobalKPIData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;

    async function fetchKPIs() {
      try {
        setLoading(true);
        setError(null);
        // Response shape: { status: "success", data: GlobalKPIData }
        const res = await axios.get(`${API}/api/kpis/global`);
        if (!cancelled) setData(res.data.data);
      } catch (err: any) {
        if (!cancelled) {
          setError(
            err?.response?.data?.detail ??
              'Impossible de charger les indicateurs.',
          );
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    fetchKPIs();
    return () => {
      cancelled = true;
    };
  }, []);

  // Loading skeleton
  if (loading) {
    return (
      <div className="space-y-4">
        <div className="flex items-center gap-2">
          <Loader2 className="h-5 w-5 animate-spin text-blue-400" />
          <span className="text-gray-500 text-sm">
            Chargement des indicateurs…
          </span>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
          {Array.from({ length: 6 }).map((_, i) => (
            <SkeletonCard key={i} />
          ))}
        </div>
      </div>
    );
  }

  // Error state
  if (error || !data) {
    return (
      <div className="flex items-center justify-center py-16 text-red-400">
        <AlertTriangle className="h-5 w-5 mr-2" />
        <span className="text-sm">{error ?? 'Erreur inconnue'}</span>
      </div>
    );
  }

  const { global_delivery, global_quality, top_performers, suppliers_at_risk } =
    data;

  // Score Global: avg of top_performers scores if available, else '—'
  const scoreGlobal =
    top_performers && top_performers.length > 0
      ? (
          top_performers.reduce((acc, p) => acc + p.score, 0) /
          top_performers.length
        ).toFixed(1)
      : '—';

  const topThree = top_performers?.slice(0, 3) ?? [];
  const atRiskCount = suppliers_at_risk?.length ?? 0;

  return (
    <div className="space-y-6">
      <h2 className="text-lg font-semibold text-gray-900 flex items-center gap-2">
        <Award className="h-5 w-5 text-blue-400" />
        Vue d&apos;ensemble
      </h2>

      {/* 6 KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
        {/* 1. OTD Rate */}
        <KPICard
          icon={<Clock className="h-5 w-5 text-blue-400" />}
          label="Taux OTD"
          value={`${global_delivery.otd_rate.toFixed(1)}%`}
          valueClass={otdColor(global_delivery.otd_rate)}
          borderClass={otdBorder(global_delivery.otd_rate)}
        />

        {/* 2. PPM */}
        <KPICard
          icon={<Bug className="h-5 w-5 text-amber-400" />}
          label="PPM"
          value={global_quality.ppm.toLocaleString('fr-FR')}
          valueClass={ppmColor(global_quality.ppm)}
          borderClass={ppmBorder(global_quality.ppm)}
        />

        {/* 3. Total Fournisseurs */}
        <KPICard
          icon={<Users className="h-5 w-5 text-blue-400" />}
          label="Total Fournisseurs"
          value={data.total_suppliers}
          valueClass="text-blue-400"
          borderClass="border-blue-500/20"
        />

        {/* 4. Total Livraisons */}
        <KPICard
          icon={<Truck className="h-5 w-5 text-blue-400" />}
          label="Total Livraisons"
          value={global_delivery.total_deliveries.toLocaleString('fr-FR')}
          valueClass="text-blue-400"
          borderClass="border-blue-500/20"
        />

        {/* 5. Total Incidents */}
        <KPICard
          icon={<Bug className="h-5 w-5 text-red-400" />}
          label="Total Incidents"
          value={global_quality.total_defect_incidents.toLocaleString('fr-FR')}
          valueClass="text-red-400"
          borderClass="border-red-500/20"
        />

        {/* 6. Score Global */}
        <KPICard
          icon={<Award className="h-5 w-5 text-purple-400" />}
          label="Score Global"
          value={scoreGlobal}
          valueClass="text-gray-900"
          borderClass="border-purple-500/20"
        />
      </div>

      {/* Bottom row: Top Performers + Suppliers at Risk */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {/* Top Performers */}
        <div className="rounded-2xl border border-gray-200 bg-white shadow-sm backdrop-blur-sm p-5">
          <h3 className="text-sm font-medium text-gray-500 mb-4 flex items-center gap-2">
            <Star className="h-4 w-4 text-emerald-400" />
            Meilleurs Fournisseurs
          </h3>
          {topThree.length === 0 ? (
            <p className="text-xs text-gray-600 italic">Aucune donnée</p>
          ) : (
            <div className="space-y-2">
              {topThree.map((p, idx) => (
                <div
                  key={p.supplier_id}
                  className="flex items-center justify-between px-3 py-2.5 rounded-xl bg-gray-100/50 border border-gray-300/50"
                >
                  <div className="flex items-center gap-3 min-w-0">
                    <span className="text-xs text-gray-500 font-mono w-4">
                      #{idx + 1}
                    </span>
                    <span className="text-sm text-gray-900 truncate">
                      {p.supplier_name}
                    </span>
                  </div>
                  <div className="flex items-center gap-2 flex-shrink-0">
                    <span className="text-sm font-bold text-emerald-400 tabular-nums">
                      {p.score.toFixed(1)}
                    </span>
                    {abcBadge(p.abc_class)}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Suppliers at Risk */}
        <div className="rounded-2xl border border-red-500/20 bg-red-500/5 backdrop-blur-sm p-5">
          <h3 className="text-sm font-medium text-gray-500 mb-4 flex items-center gap-2">
            <ShieldAlert className="h-4 w-4 text-red-400" />
            Fournisseurs à Risque
            <span className="ml-auto inline-flex items-center justify-center w-6 h-6 rounded-full bg-red-500/20 text-red-400 text-xs font-bold border border-red-500/30">
              {atRiskCount}
            </span>
          </h3>
          {atRiskCount === 0 ? (
            <p className="text-xs text-gray-600 italic">
              Aucun fournisseur à risque identifié
            </p>
          ) : (
            <div className="space-y-2">
              {suppliers_at_risk.slice(0, 5).map((s) => (
                <div
                  key={s.supplier_id}
                  className="flex items-center justify-between px-3 py-2.5 rounded-xl bg-gray-100/50 border border-gray-300/50"
                >
                  <div className="flex items-center gap-2 min-w-0">
                    <span
                      className="w-2 h-2 rounded-full flex-shrink-0 bg-red-400"
                    />
                    <span className="text-sm text-gray-200 truncate">
                      {s.supplier_name}
                    </span>
                  </div>
                  <div className="flex items-center gap-2 flex-shrink-0">
                    {trendBadge(s.trend)}
                    <span className="text-xs font-bold text-red-400 tabular-nums">
                      Risque: {s.risk_score.toFixed(1)}
                    </span>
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
