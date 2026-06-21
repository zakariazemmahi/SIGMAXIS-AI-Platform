'use client';

import React from 'react';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Cell,
  ReferenceLine,
} from 'recharts';
import { TrendingUp } from 'lucide-react';

export interface RiskFactor {
  name: string;
  importance: number;
  direction: 'positive' | 'negative';
}

interface ExplainabilityChartProps {
  factors: RiskFactor[];
}

export default function ExplainabilityChart({
  factors,
}: ExplainabilityChartProps) {
  const sortedFactors = [...factors]
    .sort((a, b) => Math.abs(b.importance) - Math.abs(a.importance))
    .slice(0, 10)
    .map((f) => ({
      ...f,
      value:
        f.direction === 'positive'
          ? Math.abs(f.importance)
          : -Math.abs(f.importance),
    }));

  const CustomTooltip = ({
    active,
    payload,
  }: {
    active?: boolean;
    payload?: Array<{
      payload: RiskFactor & { value: number };
    }>;
  }) => {
    if (!active || !payload?.length) return null;
    const data = payload[0]!.payload;
    return (
      <div className="rounded-xl border border-gray-300 bg-gray-100 px-4 py-3 shadow-xl">
        <p className="text-sm font-medium text-gray-900">{data.name}</p>
        <p
          className={`mt-1 text-xs ${
            data.direction === 'positive' ? 'text-red-400' : 'text-emerald-400'
          }`}
        >
          Impact : {data.direction === 'positive' ? '+' : ''}
          {data.value.toFixed(3)}
        </p>
        <p className="mt-0.5 text-xs text-gray-500">
          {data.direction === 'positive'
            ? '↑ Augmente le risque'
            : '↓ Réduit le risque'}
        </p>
      </div>
    );
  };

  if (!factors.length) {
    return (
      <div className="flex flex-col items-center justify-center rounded-2xl border border-gray-200 bg-white shadow-sm py-12">
        <TrendingUp className="h-8 w-8 text-gray-600" />
        <p className="mt-3 text-sm text-gray-500">
          Aucun facteur de risque disponible
        </p>
      </div>
    );
  }

  return (
    <div className="rounded-2xl border border-gray-200 bg-white shadow-sm p-5">
      <div className="mb-4 flex items-center gap-3">
        <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-purple-500/20 to-pink-500/20">
          <TrendingUp className="h-4 w-4 text-purple-400" />
        </div>
        <div>
          <h3 className="text-sm font-semibold text-gray-900">
            Facteurs d&apos;Explicabilité
          </h3>
          <p className="text-xs text-gray-500">
            Contribution de chaque facteur au score de risque
          </p>
        </div>
      </div>

      {/* Legend */}
      <div className="mb-3 flex items-center gap-4">
        <div className="flex items-center gap-1.5">
          <div className="h-2.5 w-2.5 rounded-full bg-red-500" />
          <span className="text-xs text-gray-500">Augmente le risque</span>
        </div>
        <div className="flex items-center gap-1.5">
          <div className="h-2.5 w-2.5 rounded-full bg-emerald-500" />
          <span className="text-xs text-gray-500">Réduit le risque</span>
        </div>
      </div>

      <ResponsiveContainer width="100%" height={sortedFactors.length * 40 + 40}>
        <BarChart
          data={sortedFactors}
          layout="vertical"
          margin={{ top: 5, right: 30, left: 10, bottom: 5 }}
        >
          <CartesianGrid
            strokeDasharray="3 3"
            stroke="#1f2937"
            horizontal={false}
          />
          <XAxis
            type="number"
            tick={{ fill: '#6b7280', fontSize: 11 }}
            axisLine={{ stroke: '#374151' }}
          />
          <YAxis
            dataKey="name"
            type="category"
            width={140}
            tick={{ fill: '#9ca3af', fontSize: 11 }}
            axisLine={{ stroke: '#374151' }}
          />
          <Tooltip
            content={<CustomTooltip />}
            cursor={{ fill: 'rgba(255,255,255,0.03)' }}
          />
          <ReferenceLine x={0} stroke="#4b5563" />
          <Bar dataKey="value" radius={[4, 4, 4, 4]} barSize={20}>
            {sortedFactors.map((entry, index) => (
              <Cell
                key={`cell-${index}`}
                fill={
                  entry.direction === 'positive'
                    ? '#ef4444'
                    : '#10b981'
                }
                fillOpacity={0.8}
              />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
