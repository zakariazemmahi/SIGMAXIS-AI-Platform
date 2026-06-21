'use client';

/**
 * DesignVersionTimeline
 * GET /api/engineering/timeline?supplier_id={supplierId}
 * Response: { timeline: [{ component_id, component_name, version_code, ecn_number, effective_date,
 *                          quality_impact: 'positive'|'neutral'|'negative'|null }] }
 */

import React, { useState, useEffect, useCallback } from 'react';
import axios from 'axios';
import {
  GitBranch,
  Loader2,
  AlertTriangle,
  RefreshCw,
  Layers,
  FileText,
  Clock,
  TrendingUp,
  TrendingDown,
  Minus,
} from 'lucide-react';

const API = process.env.NEXT_PUBLIC_SUPPLIER_API_URL ?? 'http://127.0.0.1:8000';

// ─── Types ────────────────────────────────────────────────────────────────────

type QualityImpact = 'positive' | 'neutral' | 'negative' | null;

interface TimelineEntry {
  component_id: string;
  component_name: string;
  version_code: string;
  ecn_number: string | null;
  effective_date: string;
  quality_impact: QualityImpact;
}

interface DesignVersionTimelineProps {
  supplierId?: string;
}

// ─── Impact badge ─────────────────────────────────────────────────────────────

const IMPACT_CONFIG: Record<
  NonNullable<QualityImpact>,
  { label: string; bg: string; border: string; text: string; icon: React.ReactNode }
> = {
  positive: {
    label: 'Positif',
    bg: 'bg-emerald-500/10',
    border: 'border-emerald-600/40',
    text: 'text-emerald-400',
    icon: <TrendingUp className="w-3 h-3" />,
  },
  neutral: {
    label: 'Neutre',
    bg: 'bg-gray-100',
    border: 'border-gray-300',
    text: 'text-gray-500',
    icon: <Minus className="w-3 h-3" />,
  },
  negative: {
    label: 'Négatif',
    bg: 'bg-red-500/10',
    border: 'border-red-600/40',
    text: 'text-red-400',
    icon: <TrendingDown className="w-3 h-3" />,
  },
};

function ImpactBadge({ impact }: { impact: QualityImpact }) {
  if (!impact) return null;
  const cfg = IMPACT_CONFIG[impact];
  return (
    <span
      className={`inline-flex items-center gap-1 text-xs px-2 py-0.5 rounded border
                  ${cfg.bg} ${cfg.border} ${cfg.text}`}
    >
      {cfg.icon}
      {cfg.label}
    </span>
  );
}

function dotColor(impact: QualityImpact): string {
  switch (impact) {
    case 'positive': return 'bg-emerald-400 border-emerald-500';
    case 'negative': return 'bg-red-400 border-red-500';
    default:         return 'bg-gray-600 border-gray-500';
  }
}

// ─── Skeleton ─────────────────────────────────────────────────────────────────

function Skeleton() {
  return (
    <div className="p-5 space-y-6 animate-pulse">
      {[...Array(4)].map((_, i) => (
        <div key={i} className="relative pl-10">
          <div className="absolute left-2.5 top-1.5 w-3 h-3 rounded-full bg-gray-200 border-2 border-gray-200" />
          <div className="bg-gray-100/40 rounded-xl p-4 border border-gray-200/50 space-y-2">
            <div className="flex items-center gap-2">
              <div className="h-4 w-24 rounded bg-gray-200" />
              <div className="h-4 w-16 rounded bg-gray-200/60" />
            </div>
            <div className="h-3 w-40 rounded bg-gray-200/50" />
          </div>
        </div>
      ))}
    </div>
  );
}

// ─── Main component ───────────────────────────────────────────────────────────

export default function DesignVersionTimeline({ supplierId }: DesignVersionTimelineProps) {
  const [entries, setEntries] = useState<TimelineEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchTimeline = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params: Record<string, string> = {};
      if (supplierId) params.supplier_id = supplierId;

      const res = await axios.get<{ timeline: TimelineEntry[] }>(
        `${API}/api/engineering/timeline`,
        { params },
      );

      // Sort ascending by effective_date
      const sorted = (res.data.timeline ?? []).slice().sort(
        (a, b) => new Date(a.effective_date).getTime() - new Date(b.effective_date).getTime(),
      );
      setEntries(sorted);
    } catch (err: any) {
      if (err?.response?.status === 404) {
        setEntries([]);
      } else {
        setError(err?.response?.data?.detail ?? err.message ?? 'Erreur de chargement');
      }
    } finally {
      setLoading(false);
    }
  }, [supplierId]);

  useEffect(() => {
    fetchTimeline();
  }, [fetchTimeline]);

  return (
    <div className="bg-white rounded-2xl border border-gray-200 overflow-hidden">
      {/* Header */}
      <div className="flex items-center justify-between p-5 border-b border-gray-200">
        <div className="flex items-center gap-2">
          <GitBranch className="w-5 h-5 text-indigo-400" />
          <h3 className="text-base font-bold text-gray-900">Versions Design &amp; ECN</h3>
        </div>
        <button
          type="button"
          onClick={fetchTimeline}
          disabled={loading}
          className="p-2 rounded-lg hover:bg-gray-100 transition-colors disabled:opacity-50"
          aria-label="Rafraîchir"
        >
          <RefreshCw className={`w-4 h-4 text-gray-500 ${loading ? 'animate-spin' : ''}`} />
        </button>
      </div>

      {/* Body */}
      {loading ? (
        <Skeleton />
      ) : error ? (
        <div className="flex flex-col items-center justify-center py-16 gap-3 text-red-400">
          <AlertTriangle className="w-7 h-7" />
          <p className="text-sm">{error}</p>
          <button
            type="button"
            onClick={fetchTimeline}
            className="text-xs px-3 py-1.5 rounded-lg bg-gray-100 hover:bg-gray-200
                       border border-gray-300 text-gray-600 transition-colors"
          >
            Réessayer
          </button>
        </div>
      ) : entries.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-16 gap-3 text-gray-500">
          <Layers className="w-10 h-10 text-gray-700" />
          <p className="text-sm">Aucun changement de version enregistré</p>
        </div>
      ) : (
        <div className="p-5">
          {/* Vertical timeline */}
          <div className="relative">
            {/* Vertical line */}
            <div className="absolute left-4 top-0 bottom-0 w-px bg-gray-100" />

            {entries.map((entry) => (
              <div key={entry.component_id + entry.version_code + entry.effective_date}
                   className="relative pl-10 pb-6 last:pb-0">

                {/* Dot */}
                <div
                  className={`absolute left-2.5 top-1.5 w-3 h-3 rounded-full border-2 ${dotColor(entry.quality_impact)}`}
                />

                {/* Card */}
                <div className="bg-gray-100/30 rounded-xl p-4 border border-gray-200/50
                                hover:border-gray-300 transition-colors">

                  {/* Row 1: date */}
                  <div className="flex items-center gap-1.5 text-xs text-gray-500 mb-2">
                    <Clock className="w-3 h-3" />
                    {new Date(entry.effective_date).toLocaleDateString('fr-FR', {
                      year: 'numeric',
                      month: 'long',
                      day: 'numeric',
                    })}
                  </div>

                  {/* Row 2: component + version + impact */}
                  <div className="flex flex-wrap items-center gap-2 mb-1.5">
                    <span className="text-sm font-bold text-gray-900">
                      {entry.component_name}
                    </span>
                    <span className="text-xs font-mono text-indigo-300 bg-indigo-500/10
                                     border border-indigo-600/30 px-2 py-0.5 rounded">
                      {entry.version_code}
                    </span>
                    <ImpactBadge impact={entry.quality_impact} />
                  </div>

                  {/* Row 3: ECN number */}
                  {entry.ecn_number && (
                    <div className="flex items-center gap-1.5 text-xs text-gray-500">
                      <FileText className="w-3 h-3" />
                      <span>ECN&nbsp;:&nbsp;{entry.ecn_number}</span>
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
