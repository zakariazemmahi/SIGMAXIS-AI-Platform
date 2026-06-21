'use client';

import { useState, useEffect, useCallback } from 'react';
import axios from 'axios';
import Link from 'next/link';
import {
  BarChart3, Brain, Shield, Bell, ClipboardCheck, GitBranch,
  Upload, Activity, TrendingUp, TrendingDown, Users, Package,
  FolderOpen, ArrowRight, Plus, Clock, CheckCircle, AlertTriangle,
  Zap, Target, ChevronRight, Loader2, RefreshCw,
} from 'lucide-react';

const API_BASE_URL = process.env.NEXT_PUBLIC_SUPPLIER_API_URL ?? 'http://127.0.0.1:8000';

// ============================================================
// TYPES
// ============================================================

interface WorkspaceSummary {
  id: string; name: string; description: string | null;
  data_type: string; case_label: string; status: string;
  has_data: boolean; supplier_count: number; row_count: number;
  created_at: string; updated_at: string;
}
interface GlobalDashboardData {
  summary: { total_workspaces: number; workspaces_with_data: number; total_suppliers: number; total_orders: number };
  global_kpis: { avg_delay: number; avg_defect: number; delay_orders_analyzed: number; defect_orders_analyzed: number };
  risk_distribution: { faible: number; modere: number; eleve: number };
  workspaces: WorkspaceSummary[];
  case_breakdown: { case_a_count: number; case_b_count: number; case_c_count: number };
}
interface SigmaxisStats { total_suppliers?: number; avg_otd_rate?: number; avg_ppm?: number; alert_count?: number }

// ============================================================
// FEATURE CARDS (liens vers les modules SIGMAXIS)
// ============================================================

const SIGMAXIS_FEATURES = [
  {
    id: 'kpis', href: '/workspaces',
    icon: BarChart3, gradient: 'from-blue-500 to-blue-700',
    glow: 'shadow-blue-500/20',
    title: 'KPI Dashboard', badge: 'NOUVEAU',
    desc: 'OTD, PPM, classification ABC, classement fournisseurs, tendances mensuelles',
    tags: ['OTD', 'PPM', 'ABC', 'Tendances'],
  },
  {
    id: 'predictions', href: '/workspaces',
    icon: Brain, gradient: 'from-purple-500 to-purple-700',
    glow: 'shadow-purple-500/20',
    title: 'IA Prédictive', badge: 'NOUVEAU',
    desc: 'Prédiction de risque par RandomForest/XGBoost avec explicabilité SHAP',
    tags: ['RandomForest', 'SHAP', 'Risque'],
  },
  {
    id: 'alerts', href: '/workspaces',
    icon: Bell, gradient: 'from-amber-500 to-orange-600',
    glow: 'shadow-amber-500/20',
    title: 'Alertes Auto', badge: 'NOUVEAU',
    desc: 'Alertes automatiques si OTD < 90%, PPM > 5000 ou défauts critiques détectés',
    tags: ['Seuils', 'Temps réel'],
  },
  {
    id: 'quality', href: '/workspaces',
    icon: Shield, gradient: 'from-emerald-500 to-green-700',
    glow: 'shadow-emerald-500/20',
    title: 'Qualité Données', badge: 'AMÉLIORÉ',
    desc: 'Quality Gate — 10 contrôles automatiques, score A-D, rapport détaillé',
    tags: ['Score A-D', '10 contrôles'],
  },
  {
    id: 'actions', href: '/workspaces',
    icon: ClipboardCheck, gradient: 'from-orange-500 to-red-600',
    glow: 'shadow-orange-500/20',
    title: 'Actions CAPA', badge: 'NOUVEAU',
    desc: 'Workflow Kanban — OPEN → IN_PROGRESS → REVIEW → CLOSED avec historique complet',
    tags: ['Kanban', 'CAPA', 'Audit trail'],
  },
  {
    id: 'engineering', href: '/workspaces',
    icon: GitBranch, gradient: 'from-indigo-500 to-violet-700',
    glow: 'shadow-indigo-500/20',
    title: 'Ingénierie ECN', badge: 'NOUVEAU',
    desc: 'Versions de design, Engineering Change Notices, impact qualité par version',
    tags: ['ECN', 'Versions', 'Impact qualité'],
  },
  {
    id: 'import', href: '/workspaces',
    icon: Upload, gradient: 'from-cyan-500 to-teal-700',
    glow: 'shadow-cyan-500/20',
    title: 'Import CSV+', badge: 'AMÉLIORÉ',
    desc: '76 alias de colonnes, auto-détection séparateur, validation avant import',
    tags: ['76 alias', 'Auto-detect'],
  },
];

// ============================================================
// MAIN PAGE
// ============================================================

export default function GlobalDashboardPage() {
  const [data, setData] = useState<GlobalDashboardData | null>(null);
  const [sigmaxisStats, setSigmaxisStats] = useState<SigmaxisStats>({});
  const [loading, setLoading] = useState(true);

  const fetchAll = useCallback(async () => {
    setLoading(true);
    try {
      const [dashRes, kpiRes, alertRes] = await Promise.allSettled([
        axios.get(`${API_BASE_URL}/api/workspaces/global/dashboard`),
        axios.get(`${API_BASE_URL}/api/kpis/global`),
        axios.get(`${API_BASE_URL}/api/alerts/counts`),
      ]);
      if (dashRes.status === 'fulfilled') setData(dashRes.value.data);
      const stats: SigmaxisStats = {};
      if (kpiRes.status === 'fulfilled') {
        const d = kpiRes.value.data?.data ?? kpiRes.value.data;
        stats.avg_otd_rate = d?.avg_otd_rate;
        stats.avg_ppm = d?.avg_ppm;
        stats.total_suppliers = d?.total_suppliers;
      }
      if (alertRes.status === 'fulfilled') {
        const ac = alertRes.value.data;
        stats.alert_count = (ac?.critical ?? 0) + (ac?.warning ?? 0) + (ac?.info ?? 0);
      }
      setSigmaxisStats(stats);
    } catch {}
    setLoading(false);
  }, []);

  useEffect(() => { fetchAll(); }, [fetchAll]);

  // ============================================================
  // LOADING
  // ============================================================
  if (loading) return (
    <div className="min-h-screen bg-gray-950 flex items-center justify-center">
      <div className="text-center">
        <Loader2 className="w-10 h-10 text-blue-500 animate-spin mx-auto mb-3" />
        <p className="text-gray-400 text-sm">Chargement...</p>
      </div>
    </div>
  );

  const summary = data?.summary;
  const kpis = data?.global_kpis;
  const otd = sigmaxisStats.avg_otd_rate;
  const ppm = sigmaxisStats.avg_ppm;
  const alertCount = sigmaxisStats.alert_count ?? 0;

  return (
    <div className="min-h-screen bg-gray-950">

      {/* ── HEADER ── */}
      <header className="bg-gray-900 border-b border-gray-800 sticky top-0 z-40">
        <div className="max-w-screen-2xl mx-auto px-4 sm:px-6 py-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-blue-500 to-purple-600 flex items-center justify-center">
              <Zap className="w-5 h-5 text-white" />
            </div>
            <div>
              <h1 className="text-base font-bold text-white">Dashboard Fournisseurs</h1>
              <p className="text-xs text-gray-500">SIGMAXIS AI Platform</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            {alertCount > 0 && (
              <Link href="/workspaces">
                <button className="relative p-2 rounded-lg bg-red-500/10 border border-red-500/30 hover:bg-red-500/20 transition-colors">
                  <Bell className="w-4 h-4 text-red-400" />
                  <span className="absolute -top-1 -right-1 bg-red-500 text-white text-[10px] rounded-full w-4 h-4 flex items-center justify-center">
                    {alertCount > 9 ? '9+' : alertCount}
                  </span>
                </button>
              </Link>
            )}
            <Link href="/workspaces">
              <button className="px-3 py-1.5 text-sm text-gray-400 hover:text-white hover:bg-gray-800 rounded-lg transition-colors flex items-center gap-1.5">
                <FolderOpen className="w-4 h-4" />Workspaces
              </button>
            </Link>
            <button onClick={fetchAll} className="p-2 rounded-lg hover:bg-gray-800 transition-colors">
              <RefreshCw className="w-4 h-4 text-gray-500" />
            </button>
          </div>
        </div>
      </header>

      <main className="max-w-screen-2xl mx-auto px-4 sm:px-6 py-8 space-y-8">

        {/* ── HERO BANNER SIGMAXIS ── */}
        <div className="relative overflow-hidden rounded-2xl bg-gradient-to-br from-blue-600 via-blue-700 to-purple-800 p-8">
          <div className="absolute inset-0 bg-[url('data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iNjAiIGhlaWdodD0iNjAiIHZpZXdCb3g9IjAgMCA2MCA2MCIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj48ZyBmaWxsPSJub25lIiBmaWxsLXJ1bGU9ImV2ZW5vZGQiPjxnIGZpbGw9IiNmZmYiIGZpbGwtb3BhY2l0eT0iMC4wNCI+PHBhdGggZD0iTTM2IDM0djZoNnYtNmgtNnptMCAwdi02aC02djZoNnptNiAwaDZ2LTZoLTZ2NnoiLz48L2c+PC9nPjwvc3ZnPg==')] opacity-50" />
          <div className="relative flex flex-col md:flex-row md:items-center justify-between gap-6">
            <div>
              <div className="inline-flex items-center gap-2 bg-white/20 backdrop-blur-sm rounded-full px-3 py-1 text-xs text-white mb-3">
                <Zap className="w-3 h-3" /> Plateforme IA — Version 2.0
              </div>
              <h2 className="text-2xl sm:text-3xl font-bold text-white mb-2">
                SIGMAXIS AI Platform
              </h2>
              <p className="text-blue-100 text-sm max-w-xl">
                Toutes vos nouvelles fonctionnalités sont disponibles — KPIs avancés, prédictions IA,
                alertes automatiques, actions correctives et plus.
              </p>
            </div>
            <Link href="/workspaces">
              <button className="flex-shrink-0 flex items-center gap-2 px-6 py-3 bg-white text-blue-700 font-bold rounded-xl hover:bg-blue-50 transition-colors shadow-xl">
                Ouvrir la Plateforme
                <ArrowRight className="w-4 h-4" />
              </button>
            </Link>
          </div>
        </div>

        {/* ── KPI SUMMARY BAR ── */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
          {[
            {
              label: 'OTD Global', icon: TrendingUp,
              value: otd != null ? `${otd.toFixed(1)}%` : (kpis ? `${(100 - kpis.avg_delay * 5).toFixed(0)}%` : '—'),
              color: otd != null && otd >= 90 ? 'text-emerald-400' : 'text-amber-400',
              bg: 'bg-emerald-500/10', border: 'border-emerald-500/20',
            },
            {
              label: 'PPM Moyen', icon: Shield,
              value: ppm != null ? ppm.toFixed(0) : (kpis ? `${kpis.avg_defect.toFixed(2)}%` : '—'),
              color: ppm != null && ppm > 5000 ? 'text-red-400' : 'text-blue-400',
              bg: 'bg-blue-500/10', border: 'border-blue-500/20',
            },
            {
              label: 'Fournisseurs',
              icon: Users,
              value: summary?.total_suppliers ?? sigmaxisStats.total_suppliers ?? '—',
              color: 'text-purple-400', bg: 'bg-purple-500/10', border: 'border-purple-500/20',
            },
            {
              label: 'Commandes',
              icon: Package,
              value: summary?.total_orders?.toLocaleString() ?? '—',
              color: 'text-cyan-400', bg: 'bg-cyan-500/10', border: 'border-cyan-500/20',
            },
          ].map((stat) => (
            <div key={stat.label} className={`${stat.bg} border ${stat.border} rounded-xl p-4`}>
              <div className="flex items-center gap-2 mb-2">
                <stat.icon className={`w-4 h-4 ${stat.color}`} />
                <span className="text-xs text-gray-500">{stat.label}</span>
              </div>
              <div className={`text-2xl font-bold ${stat.color}`}>{stat.value}</div>
            </div>
          ))}
        </div>

        {/* ── NOUVELLES FONCTIONNALITÉS ── */}
        <div>
          <div className="flex items-center justify-between mb-5">
            <div>
              <h2 className="text-lg font-bold text-white">Nouvelles fonctionnalités</h2>
              <p className="text-sm text-gray-500">Découvrez vos nouveaux outils d'analyse — cliquez pour y accéder</p>
            </div>
            <Link href="/workspaces">
              <button className="text-sm text-blue-400 hover:text-blue-300 flex items-center gap-1 transition-colors">
                Tout voir <ChevronRight className="w-4 h-4" />
              </button>
            </Link>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {SIGMAXIS_FEATURES.map((feat) => (
              <Link key={feat.id} href={feat.href}>
                <div className={`group relative bg-gray-900 border border-gray-800 rounded-2xl p-5 cursor-pointer hover:border-gray-700 hover:shadow-lg hover:${feat.glow} transition-all duration-200`}>
                  {/* Badge */}
                  <span className={`absolute top-3 right-3 text-[10px] font-bold px-2 py-0.5 rounded-full ${
                    feat.badge === 'NOUVEAU'
                      ? 'bg-blue-500/20 text-blue-400'
                      : 'bg-amber-500/20 text-amber-400'
                  }`}>
                    {feat.badge}
                  </span>

                  {/* Icon */}
                  <div className={`w-10 h-10 rounded-xl bg-gradient-to-br ${feat.gradient} flex items-center justify-center mb-4 shadow-lg group-hover:scale-110 transition-transform`}>
                    <feat.icon className="w-5 h-5 text-white" />
                  </div>

                  {/* Content */}
                  <h3 className="text-sm font-bold text-white mb-1.5">{feat.title}</h3>
                  <p className="text-xs text-gray-500 leading-relaxed mb-3">{feat.desc}</p>

                  {/* Tags */}
                  <div className="flex flex-wrap gap-1">
                    {feat.tags.map(tag => (
                      <span key={tag} className="text-[10px] px-2 py-0.5 bg-gray-800 text-gray-400 rounded-full">
                        {tag}
                      </span>
                    ))}
                  </div>

                  {/* Arrow */}
                  <ArrowRight className="absolute bottom-4 right-4 w-4 h-4 text-gray-700 group-hover:text-gray-400 group-hover:translate-x-0.5 transition-all" />
                </div>
              </Link>
            ))}
          </div>
        </div>

        {/* ── WORKSPACES EXISTANTS ── */}
        <div>
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-bold text-white">Mes Workspaces (V1)</h2>
            <Link href="/workspaces">
              <button className="text-sm text-blue-400 hover:text-blue-300 flex items-center gap-1 transition-colors">
                Gérer <ChevronRight className="w-4 h-4" />
              </button>
            </Link>
          </div>

          {(!data || data.workspaces.length === 0) ? (
            <div className="bg-gray-900 border border-gray-800 rounded-2xl p-10 text-center">
              <FolderOpen className="w-10 h-10 text-gray-700 mx-auto mb-3" />
              <p className="text-gray-500 text-sm">Aucun workspace existant</p>
              <Link href="/workspaces">
                <button className="mt-4 px-4 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded-lg text-sm font-medium transition-colors">
                  Créer un workspace
                </button>
              </Link>
            </div>
          ) : (
            <div className="bg-gray-900 border border-gray-800 rounded-2xl overflow-hidden">
              {data.workspaces.slice(0, 5).map((ws, i) => (
                <Link key={ws.id} href={`/workspaces?open=${ws.id}`}>
                  <div className={`flex items-center justify-between px-5 py-4 hover:bg-gray-800/50 transition-colors cursor-pointer ${
                    i < data.workspaces.length - 1 ? 'border-b border-gray-800' : ''
                  }`}>
                    <div className="flex items-center gap-4">
                      <div className={`w-9 h-9 rounded-lg flex items-center justify-center text-base ${
                        ws.data_type === 'delays' ? 'bg-blue-500/15' :
                        ws.data_type === 'late_days' ? 'bg-purple-500/15' : 'bg-green-500/15'
                      }`}>
                        {ws.data_type === 'delays' ? '📅' : ws.data_type === 'late_days' ? '🔍' : '📊'}
                      </div>
                      <div>
                        <div className="text-sm font-semibold text-white">{ws.name}</div>
                        <div className="text-xs text-gray-500 mt-0.5">
                          {ws.supplier_count} fournisseurs · {ws.row_count} commandes
                        </div>
                      </div>
                    </div>
                    <div className="flex items-center gap-3">
                      {ws.has_data ? (
                        <span className="text-xs text-emerald-400 bg-emerald-500/10 px-2 py-0.5 rounded-full flex items-center gap-1">
                          <CheckCircle className="w-3 h-3" /> Données
                        </span>
                      ) : (
                        <span className="text-xs text-gray-500 bg-gray-800 px-2 py-0.5 rounded-full">Vide</span>
                      )}
                      <ArrowRight className="w-4 h-4 text-gray-600" />
                    </div>
                  </div>
                </Link>
              ))}
            </div>
          )}
        </div>

        {/* ── QUICK ACTIONS ── */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 pb-8">
          <Link href="/workspaces">
            <div className="bg-gradient-to-br from-blue-600 to-purple-700 rounded-2xl p-6 hover:from-blue-500 hover:to-purple-600 transition-all cursor-pointer shadow-lg shadow-blue-500/20 group">
              <Zap className="w-7 h-7 text-white mb-3 group-hover:scale-110 transition-transform" />
              <h3 className="font-bold text-white mb-1">Ouvrir Workspaces</h3>
              <p className="text-blue-200 text-xs">Accéder à toutes les analyses et fonctionnalités</p>
            </div>
          </Link>
          <Link href="/workspaces">
            <div className="bg-gray-900 border border-gray-800 rounded-2xl p-6 hover:border-gray-700 transition-all cursor-pointer group">
              <FolderOpen className="w-7 h-7 text-blue-400 mb-3 group-hover:scale-110 transition-transform" />
              <h3 className="font-bold text-white mb-1">Gérer Workspaces</h3>
              <p className="text-gray-500 text-xs">Créer, modifier ou analyser vos espaces</p>
            </div>
          </Link>
          <Link href="/workspaces">
            <div className="bg-gray-900 border border-gray-800 rounded-2xl p-6 hover:border-gray-700 transition-all cursor-pointer group">
              <Plus className="w-7 h-7 text-emerald-400 mb-3 group-hover:scale-110 transition-transform" />
              <h3 className="font-bold text-white mb-1">Nouveau Workspace</h3>
              <p className="text-gray-500 text-xs">Démarrer une nouvelle analyse fournisseur</p>
            </div>
          </Link>
        </div>

      </main>
    </div>
  );
}
