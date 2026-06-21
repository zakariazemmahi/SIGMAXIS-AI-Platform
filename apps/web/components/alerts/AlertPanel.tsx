'use client';

import React, { useCallback, useEffect, useState } from 'react';
import axios from 'axios';
import {
  AlertCircle,
  AlertTriangle,
  Bell,
  BellOff,
  CheckCheck,
  Info,
  Loader2,
  RefreshCw,
  X,
  Zap,
} from 'lucide-react';

const API = process.env.NEXT_PUBLIC_SUPPLIER_API_URL ?? 'http://127.0.0.1:8000';

// ─── Types ────────────────────────────────────────────────────────────────────

type Severity = 'critical' | 'warning' | 'info';

interface Alert {
  id: string;
  alert_type: string;
  severity: Severity;
  title: string;
  message: string;
  is_read: boolean;
  is_dismissed: boolean;
  created_at: string;
  supplier_id: string | null;
}

interface AlertCounts {
  critical: number;
  warning: number;
  info: number;
  total: number;
}

// ─── Severity helpers ─────────────────────────────────────────────────────────

const SEVERITY_CONFIG: Record<
  Severity,
  {
    label: string;
    border: string;
    badge: string;
    icon: React.ElementType;
    tabActive: string;
  }
> = {
  critical: {
    label: 'Critique',
    border: 'border-l-red-500',
    badge: 'bg-red-500/20 text-red-400 border border-red-500/30',
    icon: AlertCircle,
    tabActive: 'bg-red-500/20 text-red-400 border border-red-500/40',
  },
  warning: {
    label: 'Avertissement',
    border: 'border-l-amber-500',
    badge: 'bg-amber-500/20 text-amber-400 border border-amber-500/30',
    icon: AlertTriangle,
    tabActive: 'bg-amber-500/20 text-amber-400 border border-amber-500/40',
  },
  info: {
    label: 'Info',
    border: 'border-l-blue-500',
    badge: 'bg-blue-500/20 text-blue-400 border border-blue-500/30',
    icon: Info,
    tabActive: 'bg-blue-500/20 text-blue-400 border border-blue-500/40',
  },
};

// ─── Helpers ──────────────────────────────────────────────────────────────────

function formatDate(iso: string): string {
  return new Date(iso).toLocaleString('fr-FR', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

// ─── Alert Card ───────────────────────────────────────────────────────────────

interface AlertCardProps {
  alert: Alert;
  onRead: (id: string) => void;
  onDismiss: (id: string) => void;
  loadingRead: string | null;
  loadingDismiss: string | null;
}

function AlertCard({
  alert,
  onRead,
  onDismiss,
  loadingRead,
  loadingDismiss,
}: AlertCardProps) {
  const cfg = SEVERITY_CONFIG[alert.severity];
  const Icon = cfg.icon;

  return (
    <div
      className={`relative flex gap-3 rounded-lg border-l-4 border border-gray-200 bg-white p-4 transition-opacity ${
        alert.is_read ? 'opacity-60' : 'opacity-100'
      } ${cfg.border}`}
    >
      {/* Icon */}
      <div className="mt-0.5 shrink-0">
        <Icon className="h-4 w-4 text-gray-500" />
      </div>

      {/* Content */}
      <div className="flex-1 min-w-0">
        <div className="flex items-start justify-between gap-2 flex-wrap">
          <span className="text-sm font-semibold text-gray-900 leading-snug">
            {alert.title}
          </span>
          <span className={`shrink-0 text-xs px-2 py-0.5 rounded-full font-medium ${cfg.badge}`}>
            {cfg.label}
          </span>
        </div>

        <p className="mt-1 text-sm text-gray-500 leading-relaxed">
          {alert.message}
        </p>

        <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
          <span className="text-xs text-gray-600">{formatDate(alert.created_at)}</span>

          <div className="flex items-center gap-2">
            {/* Mark read */}
            {!alert.is_read && (
              <button
                onClick={() => onRead(alert.id)}
                disabled={loadingRead === alert.id}
                className="flex items-center gap-1 rounded-md bg-gray-100 px-2 py-1 text-xs text-gray-600 hover:bg-gray-200 hover:text-gray-900 transition-colors disabled:opacity-50"
                title="Marquer comme lu"
              >
                {loadingRead === alert.id ? (
                  <Loader2 className="h-3 w-3 animate-spin" />
                ) : (
                  <CheckCheck className="h-3 w-3" />
                )}
                Marquer lu
              </button>
            )}

            {/* Dismiss */}
            {!alert.is_dismissed && (
              <button
                onClick={() => onDismiss(alert.id)}
                disabled={loadingDismiss === alert.id}
                className="flex items-center gap-1 rounded-md bg-gray-100 px-2 py-1 text-xs text-gray-600 hover:bg-red-900/40 hover:text-red-400 transition-colors disabled:opacity-50"
                title="Ignorer"
              >
                {loadingDismiss === alert.id ? (
                  <Loader2 className="h-3 w-3 animate-spin" />
                ) : (
                  <X className="h-3 w-3" />
                )}
                Ignorer
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

// ─── Skeleton ─────────────────────────────────────────────────────────────────

function AlertSkeleton() {
  return (
    <div className="flex gap-3 rounded-lg border border-gray-200 bg-white p-4 animate-pulse">
      <div className="mt-1 h-4 w-4 rounded bg-gray-100 shrink-0" />
      <div className="flex-1 space-y-2">
        <div className="h-4 w-2/3 rounded bg-gray-100" />
        <div className="h-3 w-full rounded bg-gray-100" />
        <div className="h-3 w-1/3 rounded bg-gray-100" />
      </div>
    </div>
  );
}

// ─── Main Component ───────────────────────────────────────────────────────────

type FilterTab = 'all' | Severity;

interface AlertPanelProps {
  workspaceId?: string;
}

export default function AlertPanel({ workspaceId = '' }: AlertPanelProps) {
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [counts, setCounts] = useState<AlertCounts | null>(null);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [activeTab, setActiveTab] = useState<FilterTab>('all');
  const [loadingRead, setLoadingRead] = useState<string | null>(null);
  const [loadingDismiss, setLoadingDismiss] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  // ── Fetch ──────────────────────────────────────────────────────────────────

  const fetchAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params: Record<string, string> = {};
      if (workspaceId) params['workspace_id'] = workspaceId;
      if (activeTab !== 'all') params['severity'] = activeTab;

      const [alertsRes, countsRes] = await Promise.all([
        axios.get(`${API}/api/alerts`, { params }),
        axios.get(`${API}/api/alerts/counts`),
      ]);

      setAlerts(alertsRes.data?.alerts ?? []);
      setCounts(countsRes.data ?? null);
    } catch {
      setError('Impossible de charger les alertes.');
    } finally {
      setLoading(false);
    }
  }, [workspaceId, activeTab]);

  useEffect(() => {
    void fetchAll();
  }, [fetchAll]);

  // ── Actions ────────────────────────────────────────────────────────────────

  const handleMarkRead = async (id: string) => {
    setLoadingRead(id);
    try {
      await axios.put(`${API}/api/alerts/${id}/read`);
      setAlerts((prev) =>
        prev.map((a) => (a.id === id ? { ...a, is_read: true } : a)),
      );
      if (counts) {
        const alert = alerts.find((a) => a.id === id);
        if (alert && !alert.is_read) {
          setCounts((c) => c ? { ...c, total: Math.max(0, c.total - 1) } : c);
        }
      }
    } catch {
      /* silent */
    } finally {
      setLoadingRead(null);
    }
  };

  const handleDismiss = async (id: string) => {
    setLoadingDismiss(id);
    try {
      await axios.put(`${API}/api/alerts/${id}/dismiss`);
      setAlerts((prev) => prev.filter((a) => a.id !== id));
    } catch {
      /* silent */
    } finally {
      setLoadingDismiss(null);
    }
  };

  const handleGenerate = async () => {
    setGenerating(true);
    try {
      const params: Record<string, string> = {};
      if (workspaceId) params['workspace_id'] = workspaceId;
      await axios.post(`${API}/api/alerts/generate`, null, { params });
      await fetchAll();
    } catch {
      /* silent */
    } finally {
      setGenerating(false);
    }
  };

  // ── Filtered alerts ────────────────────────────────────────────────────────

  const filtered = activeTab === 'all'
    ? alerts
    : alerts.filter((a) => a.severity === activeTab);

  // ── Tabs config ────────────────────────────────────────────────────────────

  const tabs: { key: FilterTab; label: string; count: number | undefined }[] = [
    { key: 'all', label: 'Tous', count: counts?.total },
    { key: 'critical', label: 'Critique', count: counts?.critical },
    { key: 'warning', label: 'Avertissement', count: counts?.warning },
    { key: 'info', label: 'Info', count: counts?.info },
  ];

  // ── Render ─────────────────────────────────────────────────────────────────

  return (
    <div className="flex flex-col gap-4">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <Bell className="h-5 w-5 text-blue-400" />
          <h2 className="text-lg font-semibold text-gray-900">Alertes</h2>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={() => void fetchAll()}
            disabled={loading}
            className="flex items-center gap-1.5 rounded-md bg-gray-100 px-3 py-1.5 text-sm text-gray-600 hover:bg-gray-200 hover:text-gray-900 transition-colors disabled:opacity-50"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
            Actualiser
          </button>

          <button
            onClick={() => void handleGenerate()}
            disabled={generating}
            className="flex items-center gap-1.5 rounded-md bg-blue-600 px-3 py-1.5 text-sm text-gray-900 hover:bg-blue-500 transition-colors disabled:opacity-50"
          >
            {generating ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Zap className="h-4 w-4" />
            )}
            {generating ? 'Génération…' : 'Générer alertes'}
          </button>
        </div>
      </div>

      {/* Summary bar */}
      {counts && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
          {[
            { label: 'Total', value: counts.total, color: 'text-gray-900' },
            { label: 'Critique', value: counts.critical, color: 'text-red-400' },
            { label: 'Avertissement', value: counts.warning, color: 'text-amber-400' },
            { label: 'Info', value: counts.info, color: 'text-blue-400' },
          ].map(({ label, value, color }) => (
            <div
              key={label}
              className="flex flex-col items-center rounded-lg border border-gray-200 bg-white py-3 px-2"
            >
              <span className={`text-2xl font-bold ${color}`}>{value}</span>
              <span className="text-xs text-gray-500 mt-0.5">{label}</span>
            </div>
          ))}
        </div>
      )}

      {/* Filter tabs */}
      <div className="flex flex-wrap gap-2">
        {tabs.map(({ key, label, count }) => {
          const isActive = activeTab === key;
          let activeClass = 'bg-blue-600/20 text-blue-400 border border-blue-500/40';
          if (key === 'critical') activeClass = SEVERITY_CONFIG.critical.tabActive;
          if (key === 'warning') activeClass = SEVERITY_CONFIG.warning.tabActive;
          if (key === 'info') activeClass = SEVERITY_CONFIG.info.tabActive;

          return (
            <button
              key={key}
              onClick={() => setActiveTab(key)}
              className={`flex items-center gap-1.5 rounded-full px-3 py-1 text-sm font-medium transition-colors ${
                isActive
                  ? activeClass
                  : 'bg-gray-100 text-gray-500 border border-transparent hover:bg-gray-200 hover:text-gray-900'
              }`}
            >
              {label}
              {count !== undefined && (
                <span className="rounded-full bg-gray-200 px-1.5 py-0.5 text-xs">
                  {count}
                </span>
              )}
            </button>
          );
        })}
      </div>

      {/* Error */}
      {error && (
        <div className="flex items-center gap-2 rounded-lg border border-red-500/30 bg-red-500/10 px-4 py-3 text-sm text-red-400">
          <AlertCircle className="h-4 w-4 shrink-0" />
          {error}
        </div>
      )}

      {/* Alert list */}
      <div className="flex flex-col gap-3">
        {loading ? (
          Array.from({ length: 4 }).map((_, i) => <AlertSkeleton key={i} />)
        ) : filtered.length === 0 ? (
          <div className="flex flex-col items-center justify-center rounded-lg border border-gray-200 bg-white py-16 gap-3 text-gray-500">
            <BellOff className="h-10 w-10 opacity-40" />
            <p className="text-sm">Aucune alerte{activeTab !== 'all' ? ` (${SEVERITY_CONFIG[activeTab as Severity]?.label})` : ''}</p>
          </div>
        ) : (
          filtered.map((alert) => (
            <AlertCard
              key={alert.id}
              alert={alert}
              onRead={handleMarkRead}
              onDismiss={handleDismiss}
              loadingRead={loadingRead}
              loadingDismiss={loadingDismiss}
            />
          ))
        )}
      </div>
    </div>
  );
}
