'use client';

/**
 * SIGMAXIS Platform — TrendChart
 *
 * Fetches GET /api/kpis/suppliers/{supplierId}/trends
 * Response: { status, data: { supplier_id, months, trends: [...] } }
 * Each trend item: { period, composite_score, delivery: { otd_rate }, quality: { ppm } }
 *
 * Props:
 *   supplierId – ID of the supplier
 *   metric     – 'otd' | 'ppm' | 'score'
 *   title      – optional chart title
 */

import React, { useEffect, useState, useMemo } from 'react';
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
  CartesianGrid,
} from 'recharts';
import { Loader2, AlertTriangle, Activity } from 'lucide-react';
import axios from 'axios';

const API = process.env.NEXT_PUBLIC_SUPPLIER_API_URL ?? 'http://127.0.0.1:8000';

// ── Types ────────────────────────────────────────────────

type Metric = 'otd' | 'ppm' | 'score';

/** Raw trend entry from the API */
interface RawTrendPoint {
  period: string;
  composite_score: number;
  delivery: { otd_rate: number };
  quality: { ppm: number };
}

/** Flattened point used by Recharts */
interface ChartPoint {
  period: string;
  otd_rate: number;
  ppm: number;
  composite_score: number;
}

interface TrendChartProps {
  supplierId: string;
  metric?: Metric;
  title?: string;
}

// ── Metric Config ────────────────────────────────────────

const METRIC_CONFIG: Record<
  Metric,
  {
    label: string;
    color: string;
    gradientId: string;
    dataKey: keyof ChartPoint;
    unit: string;
    domain: [number | string, number | string];
  }
> = {
  otd: {
    label: 'Taux OTD (%)',
    color: '#3b82f6',
    gradientId: 'gradOtd',
    dataKey: 'otd_rate',
    unit: '%',
    domain: [0, 100],
  },
  ppm: {
    label: 'PPM',
    color: '#f59e0b',
    gradientId: 'gradPpm',
    dataKey: 'ppm',
    unit: '',
    domain: [0, 'auto'],
  },
  score: {
    label: 'Score Composite',
    color: '#3b82f6',
    gradientId: 'gradScore',
    dataKey: 'composite_score',
    unit: '',
    domain: [0, 100],
  },
};

// ── Custom Tooltip ───────────────────────────────────────

function CustomTooltip({ active, payload, label }: any) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-xl bg-gray-100/95 backdrop-blur-sm border border-gray-300 px-4 py-3 shadow-xl">
      <p className="text-xs font-medium text-gray-500 mb-2">{label}</p>
      {payload.map((entry: any) => (
        <div key={entry.dataKey} className="flex items-center gap-2 text-sm">
          <span
            className="w-2.5 h-2.5 rounded-full"
            style={{ backgroundColor: entry.color }}
          />
          <span className="text-gray-600">{entry.name}:</span>
          <span className="font-bold text-gray-900 tabular-nums">
            {typeof entry.value === 'number'
              ? entry.value.toLocaleString('fr-FR', {
                  maximumFractionDigits: 1,
                })
              : entry.value}
          </span>
        </div>
      ))}
    </div>
  );
}

// ── Main Component ───────────────────────────────────────

export default function TrendChart({
  supplierId,
  metric = 'score',
  title,
}: TrendChartProps) {
  const [chartData, setChartData] = useState<ChartPoint[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const cfg = METRIC_CONFIG[metric];

  useEffect(() => {
    if (!supplierId) return;
    let cancelled = false;

    async function fetchTrends() {
      try {
        setLoading(true);
        setError(null);
        // Response: { status, data: { supplier_id, months, trends: RawTrendPoint[] } }
        const res = await axios.get(
          `${API}/api/kpis/suppliers/${supplierId}/trends`,
        );
        const trends: RawTrendPoint[] = res.data.data.trends ?? [];

        if (!cancelled) {
          // Flatten nested structure for Recharts
          const flat: ChartPoint[] = trends.map((t) => ({
            period: t.period,
            composite_score: t.composite_score ?? 0,
            otd_rate: t.delivery?.otd_rate ?? 0,
            ppm: t.quality?.ppm ?? 0,
          }));
          setChartData(flat);
        }
      } catch (err: any) {
        if (!cancelled) {
          setError(
            err?.response?.data?.detail ??
              'Impossible de charger les tendances.',
          );
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    fetchTrends();
    return () => {
      cancelled = true;
    };
  }, [supplierId]);

  // Loading
  if (loading) {
    return (
      <div className="flex items-center justify-center py-16">
        <Loader2 className="h-8 w-8 animate-spin text-blue-400" />
        <span className="ml-3 text-gray-500 text-sm">
          Chargement des tendances…
        </span>
      </div>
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

  // Empty
  if (chartData.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center py-16 text-gray-600">
        <Activity className="h-10 w-10 mb-3" />
        <p className="text-sm">Aucune donnée de tendance disponible.</p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <h2 className="text-lg font-semibold text-gray-900 flex items-center gap-2">
        <Activity className="h-5 w-5 text-blue-400" />
        {title ?? 'Tendances Mensuelles'}
      </h2>

      <div className="rounded-2xl border border-gray-200 bg-white shadow-sm backdrop-blur-sm p-5">
        <ResponsiveContainer width="100%" height={360}>
          <AreaChart
            data={chartData}
            margin={{ top: 10, right: 30, left: 0, bottom: 0 }}
          >
            <defs>
              <linearGradient id={cfg.gradientId} x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor={cfg.color} stopOpacity={0.3} />
                <stop offset="95%" stopColor={cfg.color} stopOpacity={0} />
              </linearGradient>
            </defs>

            <CartesianGrid
              strokeDasharray="3 3"
              stroke="#1f2937"
              vertical={false}
            />

            <XAxis
              dataKey="period"
              tick={{ fill: '#6b7280', fontSize: 12 }}
              tickLine={false}
              axisLine={{ stroke: '#374151' }}
            />

            <YAxis
              tick={{ fill: '#6b7280', fontSize: 12 }}
              tickLine={false}
              axisLine={false}
              domain={cfg.domain}
            />

            <Tooltip content={<CustomTooltip />} />
            <Legend
              wrapperStyle={{ paddingTop: '16px' }}
              formatter={(value: string) => (
                <span className="text-xs text-gray-500">{value}</span>
              )}
            />

            <Area
              type="monotone"
              dataKey={cfg.dataKey as string}
              name={cfg.label}
              stroke={cfg.color}
              strokeWidth={2}
              fill={`url(#${cfg.gradientId})`}
              dot={false}
              activeDot={{
                r: 5,
                fill: cfg.color,
                stroke: '#111827',
                strokeWidth: 2,
              }}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
