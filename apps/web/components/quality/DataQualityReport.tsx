'use client';

/**
 * DataQualityReport — Comprehensive quality gate results display
 * 
 * Shows quality score, grade, individual checks, anomalies,
 * data sufficiency assessment, and column coverage.
 */

import React, { useState } from 'react';
import {
  CheckCircle, XCircle, AlertTriangle, Info,
  ChevronDown, ChevronUp, FileSpreadsheet,
  Database, Shield, BarChart3, Gauge, Bug,
  Columns, Clock, Users, Target, TrendingUp,
  AlertCircle,
} from 'lucide-react';
import type { QualityReport, QualityCheck, QualityAnomaly, DataSufficiency } from '../../lib/api/client';

// ============================================
// GRADE BADGE
// ============================================

function GradeBadge({ grade, score }: { grade: string; score: number }) {
  const colors: Record<string, string> = {
    A: 'bg-emerald-500/20 text-emerald-400 border-emerald-500/30',
    B: 'bg-blue-500/20 text-blue-400 border-blue-500/30',
    C: 'bg-amber-500/20 text-amber-400 border-amber-500/30',
    D: 'bg-red-500/20 text-red-400 border-red-500/30',
  };

  const labels: Record<string, string> = {
    A: 'Excellent',
    B: 'Bon',
    C: 'Moyen',
    D: 'Insuffisant',
  };

  return (
    <div className="flex items-center gap-4">
      <div className={`w-20 h-20 rounded-2xl border-2 flex items-center justify-center ${colors[grade] || colors.D}`}>
        <span className="text-3xl font-black">{grade}</span>
      </div>
      <div>
        <div className="text-2xl font-bold text-gray-900">{score}/100</div>
        <div className="text-sm text-gray-500">{labels[grade] || 'Inconnu'}</div>
      </div>
    </div>
  );
}

// ============================================
// SCORE BAR
// ============================================

function ScoreBar({ score }: { score: number }) {
  const getColor = (s: number) => {
    if (s >= 90) return 'bg-emerald-500';
    if (s >= 70) return 'bg-blue-500';
    if (s >= 50) return 'bg-amber-500';
    return 'bg-red-500';
  };

  return (
    <div className="w-full bg-gray-100 rounded-full h-3 overflow-hidden">
      <div
        className={`h-3 rounded-full transition-all duration-1000 ease-out ${getColor(score)}`}
        style={{ width: `${score}%` }}
      />
    </div>
  );
}

// ============================================
// CHECK ITEM
// ============================================

function CheckItem({ check }: { check: QualityCheck }) {
  const [expanded, setExpanded] = useState(false);

  const Icon = check.passed ? CheckCircle : check.penalty > 10 ? XCircle : AlertTriangle;
  const iconColor = check.passed
    ? 'text-emerald-400'
    : check.penalty > 10
    ? 'text-red-400'
    : 'text-amber-400';

  const checkLabels: Record<string, string> = {
    required_columns: 'Colonnes requises',
    column_coverage: 'Couverture colonnes',
    missing_values: 'Valeurs manquantes',
    date_validation: 'Validation dates',
    numeric_ranges: 'Plages numériques',
    duplicates: 'Doublons',
    suppliers: 'Fournisseurs',
    data_sufficiency: 'Suffisance données',
    outliers: 'Valeurs aberrantes',
    cause_context: 'Contexte causal',
    file_not_empty: 'Fichier non vide',
    file_parseable: 'Fichier lisible',
  };

  return (
    <div className="border border-gray-300/50 rounded-lg overflow-hidden">
      <button
        onClick={() => setExpanded(!expanded)}
        className="w-full flex items-center justify-between px-4 py-3 hover:bg-gray-100/50 transition-colors"
      >
        <div className="flex items-center gap-3">
          <Icon className={`w-5 h-5 ${iconColor}`} />
          <div className="text-left">
            <div className="text-sm font-medium text-gray-900">
              {checkLabels[check.name] || check.name}
            </div>
            <div className="text-xs text-gray-500 mt-0.5">{check.message}</div>
          </div>
        </div>
        <div className="flex items-center gap-2">
          {!check.passed && (
            <span className="text-xs px-2 py-0.5 rounded bg-red-500/20 text-red-300">
              -{check.penalty} pts
            </span>
          )}
          {check.details && (
            expanded ? <ChevronUp className="w-4 h-4 text-gray-500" /> : <ChevronDown className="w-4 h-4 text-gray-500" />
          )}
        </div>
      </button>

      {expanded && check.details && (
        <div className="px-4 py-3 bg-white shadow-sm border-t border-gray-300/50">
          <pre className="text-xs text-gray-500 overflow-x-auto whitespace-pre-wrap">
            {JSON.stringify(check.details, null, 2)}
          </pre>
        </div>
      )}
    </div>
  );
}

// ============================================
// ANOMALY TABLE
// ============================================

function AnomalyTable({ anomalies }: { anomalies: QualityAnomaly[] }) {
  const [showAll, setShowAll] = useState(false);
  const displayed = showAll ? anomalies : anomalies.slice(0, 10);

  const severityColors: Record<string, string> = {
    error: 'text-red-400 bg-red-500/10',
    warning: 'text-amber-400 bg-amber-500/10',
    info: 'text-blue-400 bg-blue-500/10',
  };

  if (anomalies.length === 0) {
    return (
      <div className="flex items-center gap-2 text-sm text-emerald-400 py-4">
        <CheckCircle className="w-4 h-4" />
        Aucune anomalie détectée
      </div>
    );
  }

  return (
    <div>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="text-gray-500 text-left border-b border-gray-300/50">
              <th className="px-3 py-2 font-medium">Ligne</th>
              <th className="px-3 py-2 font-medium">Champ</th>
              <th className="px-3 py-2 font-medium">Problème</th>
              <th className="px-3 py-2 font-medium">Valeur</th>
              <th className="px-3 py-2 font-medium">Sévérité</th>
            </tr>
          </thead>
          <tbody>
            {displayed.map((a, i) => (
              <tr key={i} className="border-b border-gray-200/50 hover:bg-gray-100/30">
                <td className="px-3 py-2 text-gray-600 font-mono">{a.row}</td>
                <td className="px-3 py-2 text-gray-600 font-mono">{a.field}</td>
                <td className="px-3 py-2 text-gray-500">
                  {a.message || a.issue.replace(/_/g, ' ')}
                </td>
                <td className="px-3 py-2 text-gray-500 font-mono text-xs max-w-[200px] truncate">
                  {typeof a.value === 'object' ? JSON.stringify(a.value) : String(a.value ?? '')}
                </td>
                <td className="px-3 py-2">
                  <span className={`text-xs px-2 py-0.5 rounded ${severityColors[a.severity] || 'text-gray-500'}`}>
                    {a.severity}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {anomalies.length > 10 && (
        <button
          onClick={() => setShowAll(!showAll)}
          className="mt-2 text-xs text-blue-400 hover:text-blue-300 transition-colors"
        >
          {showAll ? 'Masquer' : `Voir les ${anomalies.length - 10} anomalies restantes`}
        </button>
      )}
    </div>
  );
}

// ============================================
// DATA SUFFICIENCY PANEL
// ============================================

function DataSufficiencyPanel({ data }: { data: DataSufficiency }) {
  return (
    <div className="space-y-4">
      {/* ML Readiness */}
      <div className="flex items-center gap-3">
        <div className={`w-3 h-3 rounded-full ${data.ml_ready ? 'bg-emerald-400' : 'bg-amber-400'}`} />
        <span className="text-sm text-gray-600">
          {data.ml_ready
            ? `Données suffisantes pour le ML (${data.total_rows} lignes ≥ ${data.min_rows_needed})`
            : `Données insuffisantes pour le ML (${data.total_rows}/${data.min_rows_needed} lignes)`
          }
        </span>
      </div>

      {/* Trend Readiness */}
      <div className="flex items-center gap-3">
        <div className={`w-3 h-3 rounded-full ${data.trend_ready ? 'bg-emerald-400' : 'bg-amber-400'}`} />
        <span className="text-sm text-gray-600">
          {data.trend_ready
            ? `Historique suffisant (${data.date_span_months} mois)`
            : `Historique insuffisant (${data.date_span_months} mois, minimum 3 requis)`
          }
        </span>
      </div>

      {/* Date Range */}
      {data.date_range && (
        <div className="flex items-center gap-2 text-xs text-gray-500">
          <Clock className="w-3 h-3" />
          {data.date_range.start} → {data.date_range.end}
        </div>
      )}

      {/* Per Supplier */}
      {Object.keys(data.per_supplier).length > 0 && (
        <div className="mt-3">
          <div className="text-xs font-medium text-gray-500 uppercase mb-2">Par fournisseur</div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
            {Object.entries(data.per_supplier).map(([name, info]) => (
              <div
                key={name}
                className={`flex items-center justify-between px-3 py-2 rounded-lg border text-sm ${
                  info.sufficient
                    ? 'border-emerald-700/30 bg-emerald-900/10'
                    : 'border-amber-700/30 bg-amber-900/10'
                }`}
              >
                <span className="text-gray-600 truncate">{name}</span>
                <span className={`font-mono text-xs ${info.sufficient ? 'text-emerald-400' : 'text-amber-400'}`}>
                  {info.row_count} lignes
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

// ============================================
// COLUMN COVERAGE
// ============================================

function ColumnCoverage({ coverage }: { coverage: any }) {
  if (!coverage) return null;

  const renderGroup = (label: string, items: Record<string, boolean>) => (
    <div className="mb-4">
      <div className="text-xs font-medium text-gray-500 uppercase mb-2">{label}</div>
      <div className="flex flex-wrap gap-2">
        {Object.entries(items).map(([col, present]) => (
          <span
            key={col}
            className={`text-xs px-2.5 py-1 rounded-full font-mono ${
              present
                ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-600/30'
                : 'bg-gray-100 text-gray-500 border border-gray-300'
            }`}
          >
            {present ? '✓' : '✗'} {col}
          </span>
        ))}
      </div>
    </div>
  );

  return (
    <div>
      {coverage.required && renderGroup('Requises', coverage.required)}
      {coverage.recommended && renderGroup('Recommandées', coverage.recommended)}
      {coverage.optional && renderGroup('Optionnelles', coverage.optional)}
      {coverage.recommended_ratio !== undefined && (
        <div className="mt-3 flex gap-4 text-xs text-gray-500">
          <span>Recommandées: {coverage.recommended_ratio}%</span>
          <span>Optionnelles: {coverage.optional_ratio}%</span>
        </div>
      )}
    </div>
  );
}

// ============================================
// SUMMARY STATS
// ============================================

function SummaryStats({ stats }: { stats: any }) {
  if (!stats || Object.keys(stats).length === 0) return null;

  return (
    <div className="space-y-4">
      {/* Supplier distribution */}
      {stats.suppliers && (
        <div>
          <div className="text-xs font-medium text-gray-500 uppercase mb-2">
            <Users className="w-3 h-3 inline mr-1" />
            Fournisseurs ({stats.suppliers.unique_count})
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
            {Object.entries(stats.suppliers.distribution as Record<string, number>).map(([name, count]) => (
              <div key={name} className="flex items-center justify-between bg-gray-100/50 rounded px-3 py-1.5 text-sm">
                <span className="text-gray-600 truncate mr-2">{name}</span>
                <span className="text-gray-500 font-mono">{count}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Delivery preview */}
      {stats.delivery_preview && (
        <div>
          <div className="text-xs font-medium text-gray-500 uppercase mb-2">
            <TrendingUp className="w-3 h-3 inline mr-1" />
            Aperçu livraisons
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <StatCard
              label="OTD"
              value={`${stats.delivery_preview.otd_rate}%`}
              color={stats.delivery_preview.otd_rate >= 95 ? 'emerald' : stats.delivery_preview.otd_rate >= 85 ? 'amber' : 'red'}
            />
            <StatCard label="À l'heure" value={stats.delivery_preview.on_time_count} color="emerald" />
            <StatCard label="En retard" value={stats.delivery_preview.late_count} color="red" />
            <StatCard label="Retard moy." value={`${stats.delivery_preview.avg_delay}j`} color="blue" />
          </div>
        </div>
      )}

      {/* Defect preview */}
      {stats.defect_preview && (
        <div>
          <div className="text-xs font-medium text-gray-500 uppercase mb-2">
            <Bug className="w-3 h-3 inline mr-1" />
            Aperçu qualité
          </div>
          <div className="grid grid-cols-2 gap-3">
            <StatCard label="Lignes avec défauts" value={stats.defect_preview.rows_with_defects} color="red" />
            <StatCard label="Taux défauts" value={`${stats.defect_preview.defect_rate}%`} color="amber" />
          </div>
        </div>
      )}

      {/* Severity distribution */}
      {stats.severity_distribution && Object.keys(stats.severity_distribution).length > 0 && (
        <div>
          <div className="text-xs font-medium text-gray-500 uppercase mb-2">Sévérité</div>
          <div className="flex gap-3">
            {Object.entries(stats.severity_distribution as Record<string, number>).map(([sev, count]) => {
              const sevColors: Record<string, string> = {
                minor: 'text-blue-400 bg-blue-500/10',
                major: 'text-amber-400 bg-amber-500/10',
                critical: 'text-red-400 bg-red-500/10',
              };
              return (
                <span key={sev} className={`text-xs px-3 py-1 rounded-lg ${sevColors[sev] || 'text-gray-500 bg-gray-100'}`}>
                  {sev}: {count}
                </span>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}

function StatCard({ label, value, color }: { label: string; value: any; color: string }) {
  const colors: Record<string, string> = {
    emerald: 'text-emerald-400',
    blue: 'text-blue-400',
    amber: 'text-amber-400',
    red: 'text-red-400',
  };

  return (
    <div className="bg-gray-100/50 rounded-lg px-3 py-2">
      <div className={`text-lg font-bold ${colors[color] || 'text-gray-900'}`}>{value}</div>
      <div className="text-xs text-gray-500">{label}</div>
    </div>
  );
}

// ============================================
// MAIN COMPONENT
// ============================================

interface DataQualityReportProps {
  report: QualityReport;
  onImport?: () => void;
  onCancel?: () => void;
}

export default function DataQualityReport({ report, onImport, onCancel }: DataQualityReportProps) {
  const [activeTab, setActiveTab] = useState<'checks' | 'anomalies' | 'coverage' | 'stats' | 'sufficiency'>('checks');

  const tabs = [
    { id: 'checks' as const, label: 'Contrôles', icon: Shield, count: report.checks?.length || 0 },
    { id: 'anomalies' as const, label: 'Anomalies', icon: AlertTriangle, count: report.anomalies?.length || 0 },
    { id: 'coverage' as const, label: 'Colonnes', icon: Columns },
    { id: 'stats' as const, label: 'Aperçu', icon: BarChart3 },
    { id: 'sufficiency' as const, label: 'ML', icon: Target },
  ];

  const passedChecks = report.checks?.filter(c => c.passed).length || 0;
  const totalChecks = report.checks?.length || 0;

  return (
    <div className="bg-white rounded-2xl border border-gray-200 overflow-hidden">
      {/* Header with grade */}
      <div className="p-6 border-b border-gray-200">
        <div className="flex items-start justify-between">
          <div>
            <div className="flex items-center gap-2 text-sm text-gray-500 mb-3">
              <FileSpreadsheet className="w-4 h-4" />
              <span>{report.filename}</span>
              <span className="text-gray-600">·</span>
              <span>{report.row_count} lignes</span>
              <span className="text-gray-600">·</span>
              <span>{report.column_count} colonnes</span>
              <span className="text-gray-600">·</span>
              <span>Séparateur: {report.separator_detected === ';' ? 'point-virgule' : 'virgule'}</span>
            </div>
            <GradeBadge grade={report.grade} score={report.overall_score} />
          </div>

          <div className="text-right">
            <div className="text-sm text-gray-500 mb-1">
              {passedChecks}/{totalChecks} contrôles réussis
            </div>
            <ScoreBar score={report.overall_score} />
          </div>
        </div>

        {/* Action buttons */}
        {(onImport || onCancel) && (
          <div className="flex gap-3 mt-5">
            {onImport && report.grade !== 'D' && (
              <button
                onClick={onImport}
                className="px-5 py-2.5 bg-emerald-600 hover:bg-emerald-500 text-gray-900 rounded-lg text-sm font-medium transition-colors flex items-center gap-2"
              >
                <Database className="w-4 h-4" />
                Importer les données
              </button>
            )}
            {onImport && report.grade === 'D' && (
              <button
                onClick={onImport}
                className="px-5 py-2.5 bg-red-600/80 hover:bg-red-600 text-gray-900 rounded-lg text-sm font-medium transition-colors flex items-center gap-2"
              >
                <AlertCircle className="w-4 h-4" />
                Importer malgré les erreurs
              </button>
            )}
            {onCancel && (
              <button
                onClick={onCancel}
                className="px-5 py-2.5 bg-gray-100 hover:bg-gray-200 text-gray-600 rounded-lg text-sm font-medium transition-colors"
              >
                Annuler
              </button>
            )}
          </div>
        )}
      </div>

      {/* Tabs */}
      <div className="border-b border-gray-200">
        <div className="flex overflow-x-auto">
          {tabs.map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`flex items-center gap-2 px-5 py-3 text-sm font-medium whitespace-nowrap transition-colors border-b-2 ${
                activeTab === tab.id
                  ? 'text-gray-900 border-blue-500'
                  : 'text-gray-500 hover:text-gray-600 border-transparent'
              }`}
            >
              <tab.icon className="w-4 h-4" />
              {tab.label}
              {'count' in tab && tab.count !== undefined && tab.count > 0 && (
                <span className={`text-xs px-1.5 py-0.5 rounded-full ${
                  activeTab === tab.id ? 'bg-blue-500/20 text-blue-300' : 'bg-gray-100 text-gray-500'
                }`}>
                  {tab.count}
                </span>
              )}
            </button>
          ))}
        </div>
      </div>

      {/* Tab content */}
      <div className="p-6">
        {activeTab === 'checks' && (
          <div className="space-y-2">
            {report.checks?.map((check, i) => (
              <CheckItem key={i} check={check} />
            ))}
          </div>
        )}

        {activeTab === 'anomalies' && (
          <AnomalyTable anomalies={report.anomalies || []} />
        )}

        {activeTab === 'coverage' && (
          <ColumnCoverage coverage={report.column_coverage} />
        )}

        {activeTab === 'stats' && (
          <SummaryStats stats={report.summary_stats} />
        )}

        {activeTab === 'sufficiency' && report.data_sufficiency && (
          <DataSufficiencyPanel data={report.data_sufficiency} />
        )}
      </div>

      {/* Warnings footer */}
      {report.warnings && report.warnings.length > 0 && (
        <div className="px-6 pb-6">
          <div className="bg-amber-500/5 border border-amber-700/30 rounded-lg p-4">
            <div className="flex items-center gap-2 text-sm font-medium text-amber-400 mb-2">
              <AlertTriangle className="w-4 h-4" />
              {report.warnings.length} avertissement{report.warnings.length > 1 ? 's' : ''}
            </div>
            {report.warnings.map((w: any, i: number) => (
              <div key={i} className="text-xs text-amber-300/70 mt-1">
                • {w.message || JSON.stringify(w)}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
