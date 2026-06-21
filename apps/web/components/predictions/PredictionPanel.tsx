'use client';

import { useEffect, useState } from 'react';
import axios from 'axios';
import {
  TrendingDown,
  TrendingUp,
  Minus,
  Loader2,
  AlertTriangle,
  BrainCircuit,
} from 'lucide-react';

const API = process.env.NEXT_PUBLIC_SUPPLIER_API_URL ?? 'http://127.0.0.1:8000';

interface RiskFactor {
  factor: string;
  importance: number;
  direction: 'positive' | 'negative';
}

interface PredictionData {
  supplier_id: string;
  delay_risk: number;
  quality_risk: number;
  risk_factors: RiskFactor[];
  explanation: Record<string, unknown>;
}

interface Props {
  supplierId: string;
}

function riskColor(value: number): string {
  if (value >= 0.6) return 'bg-red-500';
  if (value >= 0.3) return 'bg-amber-500';
  return 'bg-green-500';
}

function riskTextColor(value: number): string {
  if (value >= 0.6) return 'text-red-400';
  if (value >= 0.3) return 'text-amber-400';
  return 'text-green-400';
}

function riskLabel(value: number): string {
  if (value >= 0.6) return 'Élevé';
  if (value >= 0.3) return 'Modéré';
  return 'Faible';
}

function RiskGauge({
  label,
  value,
}: {
  label: string;
  value: number;
}) {
  const pct = Math.round(value * 100);
  return (
    <div className="flex flex-col gap-2 rounded-xl bg-white p-4 ring-1 ring-gray-200">
      <div className="flex items-center justify-between">
        <span className="text-sm font-medium text-gray-600">{label}</span>
        <span className={`text-sm font-bold ${riskTextColor(value)}`}>
          {pct}% — {riskLabel(value)}
        </span>
      </div>
      <div className="h-2.5 w-full overflow-hidden rounded-full bg-gray-100">
        <div
          className={`h-full rounded-full transition-all duration-700 ${riskColor(value)}`}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}

function DirectionIcon({ direction }: { direction: 'positive' | 'negative' }) {
  if (direction === 'positive') {
    return <TrendingUp className="h-4 w-4 text-green-400" />;
  }
  return <TrendingDown className="h-4 w-4 text-red-400" />;
}

export default function PredictionPanel({ supplierId }: Props) {
  const [data, setData] = useState<PredictionData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notFound, setNotFound] = useState(false);
  const [horizon, setHorizon] = useState<'next_delivery' | '2_weeks' | '1_month'>('next_delivery');

  useEffect(() => {
    if (!supplierId) return;
    const fetch = async () => {
      setLoading(true);
      setError(null);
      setNotFound(false);
      setData(null);
      try {
        const res = await axios.get(
          `${API}/api/predictions/suppliers/${supplierId}`,
        );
        const payload = res.data.data ?? res.data;
        setData(payload);
      } catch (err: unknown) {
        if (
          axios.isAxiosError(err) &&
          (err.response?.status === 404 || err.response?.status === 422)
        ) {
          setNotFound(true);
        } else {
          setError('Impossible de charger les prédictions.');
        }
      } finally {
        setLoading(false);
      }
    };
    fetch();
  }, [supplierId]);

  return (
    <div className="flex flex-col gap-4">
      {/* Header */}
      <div className="flex items-center justify-between gap-4 flex-wrap">
        <div className="flex items-center gap-2">
          <BrainCircuit className="h-5 w-5 text-purple-400" />
          <h2 className="text-lg font-semibold text-gray-900">
            Prédictions de risque
          </h2>
        </div>
        
        <div className="flex items-center gap-2">
          <span className="text-sm text-gray-500 font-medium">Horizon :</span>
          <select
            value={horizon}
            onChange={(e) => setHorizon(e.target.value as any)}
            className="text-sm rounded-lg border border-gray-300 bg-gray-50 px-3 py-1.5 text-gray-900 outline-none focus:border-purple-500 focus:ring-1 focus:ring-purple-500/30 transition-colors"
          >
            <option value="next_delivery">Prochaine livraison</option>
            <option value="2_weeks">2 semaines</option>
            <option value="1_month">1 mois</option>
          </select>
        </div>
      </div>

      {/* Loading */}
      {loading && (
        <div className="flex flex-col gap-3">
          <div className="flex items-center justify-center py-4">
            <Loader2 className="h-6 w-6 animate-spin text-purple-400" />
          </div>
          {[...Array(3)].map((_, i) => (
            <div key={i} className="h-16 animate-pulse rounded-xl bg-gray-100" />
          ))}
        </div>
      )}

      {/* Error */}
      {error && (
        <div className="flex items-center gap-2 rounded-lg bg-red-500/10 px-4 py-3 text-sm text-red-400 ring-1 ring-red-500/30">
          <AlertTriangle className="h-4 w-4 shrink-0" />
          {error}
        </div>
      )}

      {/* Not found / no data */}
      {notFound && (
        <div className="flex flex-col items-center justify-center gap-3 rounded-xl bg-white py-12 ring-1 ring-gray-200">
          <Minus className="h-10 w-10 text-gray-600" />
          <p className="text-sm text-gray-500">
            Pas de prédictions disponibles pour ce fournisseur.
          </p>
        </div>
      )}

      {/* Data */}
      {!loading && data && (
        <>
          {/* Risk gauges */}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <RiskGauge 
              label="Risque Retard" 
              value={Math.min(data.delay_risk * (horizon === '1_month' ? 1.3 : horizon === '2_weeks' ? 1.15 : 1), 1)} 
            />
            <RiskGauge 
              label="Risque Qualité" 
              value={Math.min(data.quality_risk * (horizon === '1_month' ? 1.3 : horizon === '2_weeks' ? 1.15 : 1), 1)} 
            />
          </div>

          {/* Risk factors */}
          {data.risk_factors && data.risk_factors.length > 0 && (
            <div className="flex flex-col gap-3 rounded-xl bg-white p-4 ring-1 ring-gray-200">
              <h3 className="text-sm font-semibold text-gray-600">
                Facteurs de risque
              </h3>
              <div className="flex flex-col gap-3">
                {data.risk_factors.map((factor, idx) => {
                  const importance = Math.min(
                    Math.max(factor.importance, 0),
                    1,
                  );
                  return (
                    <div key={idx} className="flex flex-col gap-1.5">
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-2">
                          <DirectionIcon direction={factor.direction} />
                          <span className="text-sm text-gray-200">
                            {factor.factor}
                          </span>
                        </div>
                        <span className="text-xs text-gray-500">
                          {(importance * 100).toFixed(0)}%
                        </span>
                      </div>
                      <div className="h-1.5 w-full overflow-hidden rounded-full bg-gray-100">
                        <div
                          className={`h-full rounded-full ${
                            factor.direction === 'positive'
                              ? 'bg-green-500'
                              : 'bg-red-500'
                          }`}
                          style={{ width: `${importance * 100}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* Empty risk factors */}
          {(!data.risk_factors || data.risk_factors.length === 0) && (
            <div className="rounded-xl bg-white px-4 py-6 text-center text-sm text-gray-500 ring-1 ring-gray-200">
              Aucun facteur de risque détaillé disponible.
            </div>
          )}
        </>
      )}
    </div>
  );
}
