'use client';

import React, { useState } from 'react';
import axios from 'axios';
import { AlertCircle, CalendarDays, Loader2, Tag, X } from 'lucide-react';

const API = process.env.NEXT_PUBLIC_SUPPLIER_API_URL ?? 'http://127.0.0.1:8000';

// ─── Types ────────────────────────────────────────────────────────────────────

type ActionType = '8D' | 'CAPA' | '5Why' | 'Kaizen' | 'other';
type Priority = 'low' | 'medium' | 'high' | 'critical';

interface ActionFormData {
  title: string;
  action_type: ActionType;
  priority: Priority;
  description: string;
  due_date: string;
  supplier_id: string;
  assignee_id: string;
}

interface ActionFormProps {
  workspaceId?: string;
  onSuccess: () => void;
  onCancel: () => void;
}

// ─── Config ───────────────────────────────────────────────────────────────────

const ACTION_TYPES: { value: ActionType; label: string }[] = [
  { value: '8D', label: '8D' },
  { value: 'CAPA', label: 'CAPA' },
  { value: '5Why', label: '5 Pourquoi' },
  { value: 'Kaizen', label: 'Kaizen' },
  { value: 'other', label: 'Autre' },
];

const PRIORITIES: { value: Priority; label: string; color: string }[] = [
  { value: 'low', label: 'Faible', color: 'text-gray-500' },
  { value: 'medium', label: 'Moyen', color: 'text-blue-400' },
  { value: 'high', label: 'Élevé', color: 'text-orange-400' },
  { value: 'critical', label: 'Critique', color: 'text-red-400' },
];

// ─── Component ────────────────────────────────────────────────────────────────

export default function ActionForm({ workspaceId, onSuccess, onCancel }: ActionFormProps) {
  const [form, setForm] = useState<ActionFormData>({
    title: '',
    action_type: '8D',
    priority: 'medium',
    description: '',
    due_date: '',
    supplier_id: '',
    assignee_id: '',
  });

  const [submitting, setSubmitting] = useState(false);
  const [errors, setErrors] = useState<Partial<Record<keyof ActionFormData, string>>>({});
  const [serverError, setServerError] = useState<string | null>(null);

  // ── Handlers ───────────────────────────────────────────────────────────────

  const handleChange = (
    e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>,
  ) => {
    const { name, value } = e.target;
    setForm((prev) => ({ ...prev, [name]: value }));
    if (errors[name as keyof ActionFormData]) {
      setErrors((prev) => ({ ...prev, [name]: undefined }));
    }
  };

  const validate = (): boolean => {
    const newErrors: Partial<Record<keyof ActionFormData, string>> = {};
    if (!form.title.trim()) {
      newErrors.title = 'Le titre est obligatoire.';
    }
    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!validate()) return;

    setSubmitting(true);
    setServerError(null);

    try {
      const payload = {
        title: form.title.trim(),
        action_type: form.action_type,
        status: 'open' as const,
        priority: form.priority,
        description: form.description.trim() || null,
        due_date: form.due_date || null,
        supplier_id: form.supplier_id.trim() || null,
        assignee_id: form.assignee_id.trim() || null,
        workspace_id: workspaceId || null,
      };

      await axios.post(`${API}/api/actions`, payload);
      onSuccess();
    } catch (err: unknown) {
      const message =
        axios.isAxiosError(err)
          ? err.response?.data?.detail ?? 'Erreur lors de la création.'
          : 'Erreur inattendue.';
      setServerError(message);
    } finally {
      setSubmitting(false);
    }
  };

  // ── Render ─────────────────────────────────────────────────────────────────

  return (
    <div className="rounded-xl border border-gray-200 bg-white p-6">
      {/* Header */}
      <div className="mb-5 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Tag className="h-5 w-5 text-blue-400" />
          <h3 className="text-base font-semibold text-gray-900">Nouvelle action corrective</h3>
        </div>
        <button
          onClick={onCancel}
          className="rounded-md p-1 text-gray-500 hover:bg-gray-100 hover:text-gray-900 transition-colors"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      {/* Server error */}
      {serverError && (
        <div className="mb-4 flex items-center gap-2 rounded-lg border border-red-500/30 bg-red-500/10 px-4 py-3 text-sm text-red-400">
          <AlertCircle className="h-4 w-4 shrink-0" />
          {serverError}
        </div>
      )}

      <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4" noValidate>
        {/* Titre */}
        <div>
          <label className="mb-1.5 block text-sm font-medium text-gray-600">
            Titre <span className="text-red-400">*</span>
          </label>
          <input
            name="title"
            type="text"
            value={form.title}
            onChange={handleChange}
            placeholder="Ex : Corriger le taux de non-conformité"
            className={`w-full rounded-lg border bg-gray-100 px-3 py-2 text-sm text-gray-900 placeholder-gray-600 outline-none transition-colors focus:border-blue-500 focus:ring-1 focus:ring-blue-500/30 ${
              errors.title ? 'border-red-500' : 'border-gray-300'
            }`}
          />
          {errors.title && (
            <p className="mt-1 text-xs text-red-400">{errors.title}</p>
          )}
        </div>

        {/* Type d'action + Priorité */}
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label className="mb-1.5 block text-sm font-medium text-gray-600">
              Type d&apos;action
            </label>
            <select
              name="action_type"
              value={form.action_type}
              onChange={handleChange}
              className="w-full rounded-lg border border-gray-300 bg-gray-100 px-3 py-2 text-sm text-gray-900 outline-none focus:border-blue-500 focus:ring-1 focus:ring-blue-500/30"
            >
              {ACTION_TYPES.map(({ value, label }) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1.5 block text-sm font-medium text-gray-600">
              Priorité
            </label>
            <select
              name="priority"
              value={form.priority}
              onChange={handleChange}
              className="w-full rounded-lg border border-gray-300 bg-gray-100 px-3 py-2 text-sm text-gray-900 outline-none focus:border-blue-500 focus:ring-1 focus:ring-blue-500/30"
            >
              {PRIORITIES.map(({ value, label, color }) => (
                <option key={value} value={value} className={color}>
                  {label}
                </option>
              ))}
            </select>
          </div>
        </div>

        {/* Description */}
        <div>
          <label className="mb-1.5 block text-sm font-medium text-gray-600">
            Description
          </label>
          <textarea
            name="description"
            value={form.description}
            onChange={handleChange}
            rows={3}
            placeholder="Décrivez l'action à mener…"
            className="w-full rounded-lg border border-gray-300 bg-gray-100 px-3 py-2 text-sm text-gray-900 placeholder-gray-600 outline-none resize-none focus:border-blue-500 focus:ring-1 focus:ring-blue-500/30"
          />
        </div>

        {/* Date échéance */}
        <div>
          <label className="mb-1.5 flex items-center gap-1.5 text-sm font-medium text-gray-600">
            <CalendarDays className="h-4 w-4 text-gray-500" />
            Date d&apos;échéance
          </label>
          <input
            name="due_date"
            type="date"
            value={form.due_date}
            onChange={handleChange}
            className="w-full rounded-lg border border-gray-300 bg-gray-100 px-3 py-2 text-sm text-gray-900 outline-none focus:border-blue-500 focus:ring-1 focus:ring-blue-500/30 [color-scheme:dark]"
          />
        </div>

        {/* Actions */}
        <div className="flex justify-end gap-3 pt-2">
          <button
            type="button"
            onClick={onCancel}
            disabled={submitting}
            className="rounded-lg border border-gray-300 bg-gray-100 px-4 py-2 text-sm text-gray-600 hover:bg-gray-200 hover:text-gray-900 transition-colors disabled:opacity-50"
          >
            Annuler
          </button>
          <button
            type="submit"
            disabled={submitting}
            className="flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-gray-900 hover:bg-blue-500 transition-colors disabled:opacity-50"
          >
            {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
            {submitting ? 'Création…' : 'Créer l\'action'}
          </button>
        </div>
      </form>
    </div>
  );
}
