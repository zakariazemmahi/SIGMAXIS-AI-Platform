'use client';

import { useEffect, useState } from 'react';
import axios from 'axios';
import {
  CheckCircle2,
  AlertTriangle,
  Loader2,
  BrainCog,
  DatabaseZap,
} from 'lucide-react';

const API = process.env.NEXT_PUBLIC_SUPPLIER_API_URL ?? 'http://127.0.0.1:8000';

interface SufficiencyData {
  overall_ready: boolean;
  delay_model: { ready: boolean; rows_available: number; rows_required: number; rows_needed: number };
  quality_model: { ready: boolean; rows_available: number; rows_required: number; rows_needed: number };
  context: { total_suppliers: number; total_delivery_records: number; total_defect_incidents: number };
  ml_libraries_installed: boolean;
  // Computed for display
  has_sufficient_data: boolean;
  delivery_count: number;
  defect_count: number;
  min_required: number;
  message: string;
}

interface TrainResult {
  status: string;
  message: string;
  accuracy?: number;
}

function normalizeSufficiency(raw: any): SufficiencyData {
  const overall_ready = raw.overall_ready ?? false;
  const delay_model = raw.delay_model ?? { ready: false, rows_available: 0, rows_required: 30, rows_needed: 30 };
  const quality_model = raw.quality_model ?? { ready: false, rows_available: 0, rows_required: 20, rows_needed: 20 };
  const context = raw.context ?? { total_suppliers: 0, total_delivery_records: 0, total_defect_incidents: 0 };

  return {
    overall_ready,
    delay_model,
    quality_model,
    context,
    ml_libraries_installed: raw.ml_libraries_installed ?? false,
    // Computed fields for display
    has_sufficient_data: overall_ready,
    delivery_count: delay_model.rows_available ?? context.total_delivery_records ?? 0,
    defect_count: quality_model.rows_available ?? context.total_defect_incidents ?? 0,
    min_required: delay_model.rows_required ?? 30,
    message: overall_ready
      ? ''
      : `Il faut ${delay_model.rows_needed ?? delay_model.rows_required} livraisons et ${quality_model.rows_needed ?? quality_model.rows_required} defauts supplementaires.`,
  };
}

export default function DataSufficiencyBanner() {
  const [data, setData] = useState<SufficiencyData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [training, setTraining] = useState(false);
  const [trainResult, setTrainResult] = useState<TrainResult | null>(null);

  const fetchSufficiency = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await axios.get(`${API}/api/predictions/sufficiency`);
      const payload = res.data.data ?? res.data;
      setData(normalizeSufficiency(payload));
    } catch {
      setError('Impossible de verifier la suffisance des donnees.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchSufficiency();
  }, []);

  const handleTrain = async () => {
    setTraining(true);
    setTrainResult(null);
    try {
      const res = await axios.post(`${API}/api/predictions/train`);
      const payload = res.data.data ?? res.data;
      setTrainResult(payload);
      await fetchSufficiency();
    } catch {
      setTrainResult({
        status: 'error',
        message: "Echec de l'entrainement du modele.",
      });
    } finally {
      setTraining(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center gap-3 rounded-xl bg-white px-4 py-3 ring-1 ring-gray-200">
        <Loader2 className="h-4 w-4 animate-spin text-blue-400" />
        <span className="text-sm text-gray-500">
          Verification des donnees...
        </span>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex items-center gap-2 rounded-xl bg-red-500/10 px-4 py-3 text-sm text-red-400 ring-1 ring-red-500/30">
        <AlertTriangle className="h-4 w-4 shrink-0" />
        {error}
      </div>
    );
  }

  if (!data) return null;

  const progressPct = data.min_required > 0
    ? Math.min(
        Math.round((data.delivery_count / data.min_required) * 100),
        100,
      )
    : 0;


  return (
    <div className="flex flex-col gap-3">
      {/* Main banner */}
      {data.has_sufficient_data ? (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-green-500/10 px-4 py-3 ring-1 ring-green-500/30">
          <div className="flex items-center gap-2 text-green-400">
            <CheckCircle2 className="h-5 w-5 shrink-0" />
            <span className="text-sm font-semibold">
              ✓ Données suffisantes pour les prédictions
            </span>
          </div>
          <div className="flex items-center gap-3">
            <span className="text-xs text-green-500/80">
              {data.delivery_count} livraisons · {data.defect_count} défauts
            </span>
            <button
              onClick={handleTrain}
              disabled={training}
              className="flex items-center gap-2 rounded-lg bg-green-600 px-3 py-1.5 text-xs font-semibold text-gray-900 transition hover:bg-green-500 disabled:opacity-60"
            >
              {training ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <BrainCog className="h-3.5 w-3.5" />
              )}
              Entraîner le modèle
            </button>
          </div>
        </div>
      ) : (
        <div className="flex flex-col gap-3 rounded-xl bg-amber-500/10 px-4 py-4 ring-1 ring-amber-500/30">
          <div className="flex items-start gap-2 text-amber-400">
            <DatabaseZap className="mt-0.5 h-5 w-5 shrink-0" />
            <div className="flex flex-col gap-1">
              <span className="text-sm font-semibold">
                Données insuffisantes pour les prédictions
              </span>
              {data.message && (
                <span className="text-xs text-amber-400/80">{data.message}</span>
              )}
            </div>
          </div>
          {/* Progress bar */}
          <div className="flex flex-col gap-1.5">
            <div className="flex items-center justify-between text-xs text-amber-400/70">
              <span>Livraisons collectées</span>
              <span>
                {data.delivery_count} / {data.min_required}
              </span>
            </div>
            <div className="h-2 w-full overflow-hidden rounded-full bg-amber-900/40">
              <div
                className="h-full rounded-full bg-amber-500 transition-all duration-700"
                style={{ width: `${progressPct}%` }}
              />
            </div>
            <p className="text-xs text-amber-500/60">
              {progressPct}% du minimum requis atteint
            </p>
          </div>
        </div>
      )}

      {/* Train result */}
      {trainResult && (
        <div
          className={`flex flex-col gap-1 rounded-xl px-4 py-3 text-sm ring-1 ${
            trainResult.status === 'error' || trainResult.status === 'échec'
              ? 'bg-red-500/10 text-red-400 ring-red-500/30'
              : 'bg-blue-500/10 text-blue-300 ring-blue-500/30'
          }`}
        >
          <span className="font-semibold">{trainResult.message}</span>
          {trainResult.accuracy != null && (
            <span className="text-xs opacity-80">
              Précision du modèle : {(trainResult.accuracy * 100).toFixed(1)}%
            </span>
          )}
        </div>
      )}
    </div>
  );
}
