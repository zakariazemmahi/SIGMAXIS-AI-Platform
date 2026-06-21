'use client';

import { useEffect, useState } from 'react';
import axios from 'axios';
import { Lightbulb, Loader2, AlertTriangle, ChevronDown } from 'lucide-react';

const API = process.env.NEXT_PUBLIC_SUPPLIER_API_URL ?? 'http://127.0.0.1:8000';

type FailureMode = 'retard' | 'defaut_qualite' | 'non-conformite' | 'rupture';

const FAILURE_MODE_LABELS: Record<FailureMode, string> = {
  retard: 'Retard',
  defaut_qualite: 'Défaut qualité',
  'non-conformite': 'Non-conformité',
  rupture: 'Rupture',
};

const DEFAULT_SEVERITY = 8;
const DEFAULT_OCCURRENCE = 6;

export default function ControlPlanSuggestions() {
  const [failureMode, setFailureMode] = useState<FailureMode>('retard');
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchSuggestions = async (mode: FailureMode) => {
    setLoading(true);
    setError(null);
    setSuggestions([]);
    try {
      const res = await axios.get(`${API}/api/quality/pfmea/control-suggestions`, {
        params: {
          failure_mode: mode,
          severity_score: DEFAULT_SEVERITY,
          occurrence_score: DEFAULT_OCCURRENCE,
        },
      });
      const payload = res.data.data ?? res.data;
      setSuggestions(payload.suggestions ?? []);
    } catch {
      setError('Impossible de charger les suggestions.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchSuggestions(failureMode);
  }, [failureMode]);

  return (
    <div className="flex flex-col gap-4">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <Lightbulb className="h-5 w-5 text-yellow-400" />
          <h2 className="text-lg font-semibold text-gray-900">
            Suggestions de plan de contrôle
          </h2>
        </div>

        {/* Failure Mode Select */}
        <div className="relative">
          <select
            value={failureMode}
            onChange={(e) => setFailureMode(e.target.value as FailureMode)}
            className="appearance-none rounded-lg bg-gray-100 py-2 pl-3 pr-8 text-sm text-gray-900 ring-1 ring-gray-700 focus:outline-none focus:ring-2 focus:ring-blue-500"
          >
            {(Object.keys(FAILURE_MODE_LABELS) as FailureMode[]).map((key) => (
              <option key={key} value={key}>
                {FAILURE_MODE_LABELS[key]}
              </option>
            ))}
          </select>
          <ChevronDown className="pointer-events-none absolute right-2 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-500" />
        </div>
      </div>

      {/* Filter info pills */}
      <div className="flex flex-wrap gap-2">
        <span className="rounded-full bg-gray-100 px-3 py-1 text-xs text-gray-500 ring-1 ring-gray-700">
          Mode : <span className="text-gray-900">{FAILURE_MODE_LABELS[failureMode]}</span>
        </span>
        <span className="rounded-full bg-gray-100 px-3 py-1 text-xs text-gray-500 ring-1 ring-gray-700">
          Sévérité : <span className="text-gray-900">{DEFAULT_SEVERITY}</span>
        </span>
        <span className="rounded-full bg-gray-100 px-3 py-1 text-xs text-gray-500 ring-1 ring-gray-700">
          Occurrence : <span className="text-gray-900">{DEFAULT_OCCURRENCE}</span>
        </span>
      </div>

      {/* Error */}
      {error && (
        <div className="flex items-center gap-2 rounded-lg bg-red-500/10 px-4 py-3 text-sm text-red-400 ring-1 ring-red-500/30">
          <AlertTriangle className="h-4 w-4 shrink-0" />
          {error}
        </div>
      )}

      {/* Loading skeletons */}
      {loading && (
        <div className="flex flex-col gap-3">
          <div className="flex items-center justify-center py-4">
            <Loader2 className="h-6 w-6 animate-spin text-blue-400" />
          </div>
          {[...Array(4)].map((_, i) => (
            <div key={i} className="h-16 animate-pulse rounded-xl bg-gray-100" />
          ))}
        </div>
      )}

      {/* Suggestions list */}
      {!loading && !error && suggestions.length > 0 && (
        <div className="flex flex-col gap-3">
          {suggestions.map((suggestion, index) => (
            <div
              key={index}
              className="flex gap-3 rounded-xl bg-white p-4 ring-1 ring-gray-200 transition hover:ring-gray-300"
            >
              <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-yellow-500/10 ring-1 ring-yellow-500/30">
                <Lightbulb className="h-4 w-4 text-yellow-400" />
              </div>
              <p className="text-sm leading-relaxed text-gray-600">{suggestion}</p>
            </div>
          ))}
        </div>
      )}

      {/* Empty state */}
      {!loading && !error && suggestions.length === 0 && (
        <div className="flex flex-col items-center justify-center gap-3 rounded-xl bg-white py-12 ring-1 ring-gray-200">
          <Lightbulb className="h-10 w-10 text-gray-600" />
          <p className="text-sm text-gray-500">Aucune suggestion disponible</p>
        </div>
      )}
    </div>
  );
}
