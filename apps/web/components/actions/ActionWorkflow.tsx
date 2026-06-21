'use client';

import React, { useCallback, useEffect, useState } from 'react';
import axios from 'axios';
import {
  AlertCircle,
  CalendarDays,
  ChevronDown,
  ChevronUp,
  ClipboardList,
  Loader2,
  Plus,
  RefreshCw,
} from 'lucide-react';
import ActionForm from './ActionForm';

const API = process.env.NEXT_PUBLIC_SUPPLIER_API_URL ?? 'http://127.0.0.1:8000';

// ─── Types ────────────────────────────────────────────────────────────────────

type ActionStatus = 'open' | 'in_progress' | 'pending_review' | 'closed';
type Priority = 'low' | 'medium' | 'high' | 'critical';

interface Action {
  id: string;
  title: string;
  action_type: string;
  status: ActionStatus;
  priority: Priority;
  supplier_id: string | null;
  assignee_id: string | null;
  due_date: string | null;
  description: string | null;
  created_at: string;
  updated_at: string;
}

// ─── Config ───────────────────────────────────────────────────────────────────

const COLUMNS: { key: ActionStatus; label: string; color: string; header: string }[] = [
  { key: 'open', label: 'Ouvert', color: 'border-t-gray-500', header: 'bg-gray-100/60 text-gray-600' },
  { key: 'in_progress', label: 'En cours', color: 'border-t-blue-500', header: 'bg-blue-900/30 text-blue-300' },
  { key: 'pending_review', label: 'En revue', color: 'border-t-amber-500', header: 'bg-amber-900/30 text-amber-300' },
  { key: 'closed', label: 'Terminé', color: 'border-t-emerald-500', header: 'bg-emerald-900/30 text-emerald-300' },
];

const PRIORITY_CONFIG: Record<
  Priority,
  { label: string; badge: string }
> = {
  critical: { label: 'Critique', badge: 'bg-red-500/20 text-red-400 border border-red-500/30' },
  high: { label: 'Élevé', badge: 'bg-orange-500/20 text-orange-400 border border-orange-500/30' },
  medium: { label: 'Moyen', badge: 'bg-blue-500/20 text-blue-400 border border-blue-500/30' },
  low: { label: 'Faible', badge: 'bg-gray-500/20 text-gray-500 border border-gray-500/30' },
};

// ─── Helpers ──────────────────────────────────────────────────────────────────

function formatDate(iso: string | null): string {
  if (!iso) return '—';
  return new Date(iso).toLocaleDateString('fr-FR', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
  });
}

function isOverdue(due_date: string | null): boolean {
  if (!due_date) return false;
  return new Date(due_date) < new Date();
}

// ─── Card ─────────────────────────────────────────────────────────────────────

interface ActionCardProps {
  action: Action;
  onStatusChange: (id: string, status: ActionStatus) => Promise<void>;
  updatingId: string | null;
}

function ActionCard({ action, onStatusChange, updatingId }: ActionCardProps) {
  const [expanded, setExpanded] = useState(false);
  const pCfg = PRIORITY_CONFIG[action.priority];
  const overdue = isOverdue(action.due_date) && action.status !== 'closed';

  return (
    <div className="rounded-lg border border-gray-200 bg-white overflow-hidden">
      {/* Card header */}
      <div
        className="cursor-pointer select-none p-3 hover:bg-gray-100/40 transition-colors"
        onClick={() => setExpanded((e) => !e)}
      >
        <div className="flex items-start justify-between gap-2">
          <span className="text-sm font-medium text-gray-900 leading-snug flex-1 min-w-0">
            {action.title}
          </span>
          {expanded ? (
            <ChevronUp className="h-4 w-4 shrink-0 text-gray-500 mt-0.5" />
          ) : (
            <ChevronDown className="h-4 w-4 shrink-0 text-gray-500 mt-0.5" />
          )}
        </div>

        <div className="mt-2 flex flex-wrap items-center gap-1.5">
          {/* Priority badge */}
          <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${pCfg.badge}`}>
            {pCfg.label}
          </span>

          {/* Action type tag */}
          <span className="text-xs px-2 py-0.5 rounded-full bg-gray-100 text-gray-500 border border-gray-300">
            {action.action_type}
          </span>
        </div>

        {/* Due date */}
        {action.due_date && (
          <div className={`mt-2 flex items-center gap-1 text-xs ${overdue ? 'text-red-400' : 'text-gray-500'}`}>
            <CalendarDays className="h-3 w-3" />
            <span>{overdue ? 'Échue : ' : 'Échéance : '}{formatDate(action.due_date)}</span>
          </div>
        )}
      </div>

      {/* Expanded details */}
      {expanded && (
        <div className="border-t border-gray-200 bg-gray-50/50 px-3 pb-3 pt-2 space-y-3">
          {action.description && (
            <p className="text-xs text-gray-500 leading-relaxed">{action.description}</p>
          )}

          {action.supplier_id && (
            <p className="text-xs text-gray-500">
              Fournisseur : <span className="text-gray-600">{action.supplier_id}</span>
            </p>
          )}

          <p className="text-xs text-gray-500">
            Créé le : <span className="text-gray-500">{formatDate(action.created_at)}</span>
          </p>

          {/* Status changer */}
          <div className="flex items-center gap-2 pt-1">
            <span className="text-xs text-gray-500 shrink-0">Déplacer vers :</span>
            <div className="flex flex-wrap gap-1">
              {COLUMNS.filter((c) => c.key !== action.status).map((col) => (
                <button
                  key={col.key}
                  disabled={updatingId === action.id}
                  onClick={() => void onStatusChange(action.id, col.key)}
                  className="text-xs rounded-md bg-gray-100 px-2 py-1 text-gray-600 hover:bg-gray-200 hover:text-gray-900 transition-colors disabled:opacity-50"
                >
                  {updatingId === action.id ? (
                    <Loader2 className="h-3 w-3 animate-spin inline mr-1" />
                  ) : null}
                  {col.label}
                </button>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

// ─── Skeleton ─────────────────────────────────────────────────────────────────

function CardSkeleton() {
  return (
    <div className="rounded-lg border border-gray-200 bg-white p-3 animate-pulse space-y-2">
      <div className="h-4 w-3/4 rounded bg-gray-100" />
      <div className="h-3 w-1/3 rounded bg-gray-100" />
    </div>
  );
}

// ─── Main Component ───────────────────────────────────────────────────────────

interface ActionWorkflowProps {
  workspaceId?: string;
}

export default function ActionWorkflow({ workspaceId }: ActionWorkflowProps) {
  const [actions, setActions] = useState<Action[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);
  const [updatingId, setUpdatingId] = useState<string | null>(null);

  // ── Fetch ──────────────────────────────────────────────────────────────────

  const fetchActions = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params: Record<string, string> = {};
      if (workspaceId) params['workspace_id'] = workspaceId;
      const res = await axios.get(`${API}/api/actions`, { params });
      setActions(res.data?.actions ?? []);
    } catch {
      setError('Impossible de charger les actions.');
    } finally {
      setLoading(false);
    }
  }, [workspaceId]);

  useEffect(() => {
    void fetchActions();
  }, [fetchActions]);

  // ── Status change ──────────────────────────────────────────────────────────

  const handleStatusChange = async (id: string, status: ActionStatus) => {
    setUpdatingId(id);
    try {
      await axios.put(`${API}/api/actions/${id}/status`, { new_status: status });
      setActions((prev) =>
        prev.map((a) => (a.id === id ? { ...a, status } : a)),
      );
    } catch {
      /* silent */
    } finally {
      setUpdatingId(null);
    }
  };

  // ── Columns ────────────────────────────────────────────────────────────────

  const getColumnActions = (status: ActionStatus) =>
    actions.filter((a) => a.status === status);

  // ── Render ─────────────────────────────────────────────────────────────────

  return (
    <div className="flex flex-col gap-4">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <ClipboardList className="h-5 w-5 text-blue-400" />
          <h2 className="text-lg font-semibold text-gray-900">Actions correctives</h2>
          {!loading && (
            <span className="rounded-full bg-gray-100 px-2 py-0.5 text-xs text-gray-500">
              {actions.length} action{actions.length !== 1 ? 's' : ''}
            </span>
          )}
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={() => void fetchActions()}
            disabled={loading}
            className="flex items-center gap-1.5 rounded-md bg-gray-100 px-3 py-1.5 text-sm text-gray-600 hover:bg-gray-200 hover:text-gray-900 transition-colors disabled:opacity-50"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
            Actualiser
          </button>

          <button
            onClick={() => setShowForm((v) => !v)}
            className="flex items-center gap-1.5 rounded-md bg-blue-600 px-3 py-1.5 text-sm text-gray-900 hover:bg-blue-500 transition-colors"
          >
            <Plus className="h-4 w-4" />
            Nouvelle action
          </button>
        </div>
      </div>

      {/* Create form */}
      {showForm && (
        <ActionForm
          workspaceId={workspaceId}
          onSuccess={() => {
            setShowForm(false);
            void fetchActions();
          }}
          onCancel={() => setShowForm(false)}
        />
      )}

      {/* Error */}
      {error && (
        <div className="flex items-center gap-2 rounded-lg border border-red-500/30 bg-red-500/10 px-4 py-3 text-sm text-red-400">
          <AlertCircle className="h-4 w-4 shrink-0" />
          {error}
        </div>
      )}

      {/* Kanban board */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {COLUMNS.map((col) => {
          const colActions = getColumnActions(col.key);
          return (
            <div
              key={col.key}
              className={`flex flex-col rounded-xl border border-gray-200 overflow-hidden border-t-2 ${col.color}`}
            >
              {/* Column header */}
              <div className={`flex items-center justify-between px-3 py-2 ${col.header}`}>
                <span className="text-sm font-semibold uppercase tracking-wide">
                  {col.label}
                </span>
                <span className="rounded-full bg-black/20 px-2 py-0.5 text-xs font-medium">
                  {loading ? '…' : colActions.length}
                </span>
              </div>

              {/* Cards */}
              <div className="flex flex-col gap-2 p-2 bg-gray-50/40 min-h-[120px]">
                {loading ? (
                  Array.from({ length: 2 }).map((_, i) => <CardSkeleton key={i} />)
                ) : colActions.length === 0 ? (
                  <div className="flex flex-1 items-center justify-center py-8 text-xs text-gray-600">
                    Aucune action
                  </div>
                ) : (
                  colActions.map((action) => (
                    <ActionCard
                      key={action.id}
                      action={action}
                      onStatusChange={handleStatusChange}
                      updatingId={updatingId}
                    />
                  ))
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
