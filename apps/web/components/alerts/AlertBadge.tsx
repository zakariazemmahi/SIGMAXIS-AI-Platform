'use client';

import React, { useState, useEffect, useCallback } from 'react';
import axios from 'axios';
import { Bell } from 'lucide-react';

const API_BASE_URL =
  process.env.NEXT_PUBLIC_SUPPLIER_API_URL ?? 'http://127.0.0.1:8000';

interface AlertCounts {
  total: number;
  unread: number;
  critical: number;
  warning: number;
  info: number;
}

interface AlertBadgeProps {
  workspaceId?: string;
}

export default function AlertBadge({ workspaceId }: AlertBadgeProps) {
  const [counts, setCounts] = useState<AlertCounts | null>(null);

  const fetchCounts = useCallback(async () => {
    try {
      const params = workspaceId ? { workspace_id: workspaceId } : {};
      const res = await axios.get(`${API_BASE_URL}/api/alerts/counts`, {
        params,
      });
      setCounts(res.data);
    } catch (err) {
      console.error('Erreur lors du chargement des compteurs d\'alertes:', err);
    }
  }, [workspaceId]);

  useEffect(() => {
    fetchCounts();
    const interval = setInterval(fetchCounts, 30000);
    return () => clearInterval(interval);
  }, [fetchCounts]);

  const hasCritical = (counts?.critical ?? 0) > 0;
  const unread = counts?.unread ?? 0;

  return (
    <button
      className="relative flex h-9 w-9 items-center justify-center rounded-xl border border-gray-200 bg-white shadow-sm text-gray-500 transition-all duration-200 hover:border-gray-300 hover:bg-gray-100 hover:text-gray-900"
      title={`${unread} alerte(s) non lue(s)`}
    >
      <Bell className="h-4.5 w-4.5" />

      {unread > 0 && (
        <span
          className={`absolute -right-1 -top-1 flex h-5 min-w-[20px] items-center justify-center rounded-full px-1 text-[10px] font-bold text-gray-900 ${
            hasCritical ? 'bg-red-500' : 'bg-amber-500'
          }`}
        >
          {unread > 99 ? '99+' : unread}

          {/* Pulse animation for critical */}
          {hasCritical && (
            <span className="absolute inset-0 animate-ping rounded-full bg-red-500 opacity-40" />
          )}
        </span>
      )}
    </button>
  );
}
