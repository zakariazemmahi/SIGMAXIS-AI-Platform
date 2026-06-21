'use client';
/**
 * WorkspaceDashboard Component
 * 
 * Main entry point for workspace management.
 * Displays list of workspaces, allows creation of new workspaces,
 * and provides navigation to individual workspace views.
 * 
 * TWO-STEP WORKSPACE LIFECYCLE:
 * 1) Create Workspace - metadata only (name, description, case type)
 * 2) Configure Workspace - mandatory dataset import before use
 */

import { useState, useEffect, useCallback } from 'react';
import axios from 'axios';
import Link from 'next/link';
import {
  Plus, FolderOpen, Trash2, Settings, Calendar,
  Database, AlertCircle, CheckCircle, FileText,
  BarChart3, ChevronRight, Search, Zap, Upload,
  Shield, Brain, ArrowRight, Info
} from 'lucide-react';
import { AppLogo } from './app-logo';

const API_BASE_URL = process.env.NEXT_PUBLIC_SUPPLIER_API_URL ?? 'http://127.0.0.1:8000';

// ============================================
// TYPE DEFINITIONS
// ============================================

interface Workspace {
  id: string;
  name: string;
  description: string | null;
  data_type: string;
  status: string;
  created_at: string;
  updated_at: string;
  has_data: boolean;
  supplier_count: number;
  row_count: number;
}

// Nouveaux types V2 SIGMAXIS — format unifié avec auto-détection
const DATA_TYPE_INFO = {
  sigmaxis: {
    label: 'SIGMAXIS V2 — Format Unifié (Recommandé)',
    description: 'Import intelligent avec auto-détection de 76 alias de colonnes. KPIs OTD, PPM, ABC, prédictions IA et alertes automatiques.',
    columns: ['supplier_name', 'planned_date', 'actual_date', 'qty_planned', 'qty_delivered', 'delay_days', 'defect_type', 'qty_defective', 'qty_inspected'],
    color: 'bg-blue-100 text-blue-800',
    badge: 'RECOMMANDÉ',
    badgeColor: 'bg-blue-600 text-white',
    icon: '⚡',
    features: ['OTD + PPM + ABC automatique', 'Prédictions IA RandomForest', 'Alertes temps réel'],
  },
  delivery_only: {
    label: 'Livraisons Uniquement',
    description: 'Analyse des délais de livraison : OTD, retards moyens, tendances.',
    columns: ['supplier_name', 'planned_date', 'actual_date', 'qty_planned', 'qty_delivered'],
    color: 'bg-emerald-100 text-emerald-800',
    badge: 'STANDARD',
    badgeColor: 'bg-gray-500 text-white',
    icon: '📅',
    features: ['OTD rate', 'Retard moyen', 'Tendances mensuelles'],
  },
  quality_only: {
    label: 'Qualité Uniquement',
    description: 'Analyse des incidents qualité : PPM, taux de défauts, récurrence.',
    columns: ['supplier_name', 'defect_type', 'qty_defective', 'qty_inspected', 'severity'],
    color: 'bg-purple-100 text-purple-800',
    badge: 'STANDARD',
    badgeColor: 'bg-gray-500 text-white',
    icon: '🔍',
    features: ['PPM rate', 'Défauts critiques', 'Récurrences'],
  },
  // Garder la compatibilité V1
  delays: {
    label: 'V1 — Retards (Legacy)',
    description: 'Ancien format Case A. Compatible avec les fichiers existants.',
    columns: ['supplier', 'date_promised', 'date_delivered'],
    color: 'bg-gray-100 text-gray-600',
    badge: 'LEGACY',
    badgeColor: 'bg-gray-400 text-white',
    icon: '📁',
    features: ['Compatibilité V1 uniquement'],
  },
  late_days: {
    label: 'V1 — Défauts (Legacy)',
    description: 'Ancien format Case B. Compatible avec les fichiers existants.',
    columns: ['supplier', 'defects'],
    color: 'bg-gray-100 text-gray-600',
    badge: 'LEGACY',
    badgeColor: 'bg-gray-400 text-white',
    icon: '📁',
    features: ['Compatibilité V1 uniquement'],
  },
  mixed: {
    label: 'V1 — Mixte (Legacy)',
    description: 'Ancien format Case C. Compatible avec les fichiers existants.',
    columns: ['supplier', 'date_promised', 'date_delivered', 'defects'],
    color: 'bg-gray-100 text-gray-600',
    badge: 'LEGACY',
    badgeColor: 'bg-gray-400 text-white',
    icon: '📁',
    features: ['Compatibilité V1 uniquement'],
  },
};

// ============================================
// PROPS INTERFACE
// ============================================

interface WorkspaceDashboardProps {
  onSelectWorkspace: (workspaceId: string, workspaceName: string) => void;
}

// ============================================
// MAIN COMPONENT
// ============================================

export default function WorkspaceDashboard({ onSelectWorkspace }: WorkspaceDashboardProps) {
  // State
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [searchTerm, setSearchTerm] = useState('');
  const [statusFilter, setStatusFilter] = useState<string>('all');

  // New workspace form state
  const [newWorkspace, setNewWorkspace] = useState({
    name: '',
    description: '',
    data_type: 'sigmaxis'   // V2 par défaut
  });
  const [showLegacy, setShowLegacy] = useState(false);
  const [creating, setCreating] = useState(false);

  // ============================================
  // DATA FETCHING
  // ============================================

  const fetchWorkspaces = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const response = await axios.get(`${API_BASE_URL}/api/workspaces`);
      setWorkspaces(response.data);
    } catch (err) {
      console.error('Erreur chargement workspaces:', err);
      setError('Impossible de charger les workspaces. Vérifiez que le backend est lancé.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchWorkspaces();
  }, [fetchWorkspaces]);

  // ============================================
  // ACTIONS
  // ============================================

  // Create workspace with METADATA ONLY - no dataset import at this step
  const handleCreateWorkspace = async () => {
    if (!newWorkspace.name.trim()) {
      alert('Veuillez entrer un nom pour le workspace');
      return;
    }

    try {
      setCreating(true);

      // Create workspace with metadata only
      await axios.post(`${API_BASE_URL}/api/workspaces`, newWorkspace);
      
      // Reset form and refresh list
      setNewWorkspace({ name: '', description: '', data_type: 'sigmaxis' });
      setShowCreateModal(false);
      await fetchWorkspaces();
    } catch (err) {
      if (axios.isAxiosError(err)) {
        alert(`Erreur: ${err.response?.data?.detail || 'Impossible de créer le workspace'}`);
      } else {
        alert('Erreur inconnue');
      }
    } finally {
      setCreating(false);
    }
  };

  const handleDeleteWorkspace = async (workspace: Workspace) => {
    if (!confirm(`Êtes-vous sûr de vouloir supprimer "${workspace.name}" ? Cette action est irréversible.`)) {
      return;
    }

    try {
      await axios.delete(`${API_BASE_URL}/api/workspaces/${workspace.id}`);
      await fetchWorkspaces();
    } catch (err) {
      if (axios.isAxiosError(err)) {
        alert(`Erreur: ${err.response?.data?.detail || 'Impossible de supprimer le workspace'}`);
      }
    }
  };

  // ============================================
  // FILTERING
  // ============================================

  const filteredWorkspaces = workspaces.filter(ws => {
    const matchesSearch = ws.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
                         (ws.description?.toLowerCase().includes(searchTerm.toLowerCase()));
    const matchesStatus = statusFilter === 'all' || ws.status === statusFilter;
    return matchesSearch && matchesStatus;
  });

  // ============================================
  // RENDER HELPERS
  // ============================================

  const getStatusBadge = (workspace: Workspace) => {
    if (!workspace.has_data) {
      return {
        className: 'bg-amber-100 text-amber-800',
        label: 'À configurer'
      };
    }
    const styles = {
      active: { className: 'bg-green-100 text-green-800', label: 'Actif' },
      archived: { className: 'bg-gray-100 text-gray-800', label: 'Archivé' },
      pending: { className: 'bg-yellow-100 text-yellow-800', label: 'En attente' }
    };
    return styles[workspace.status as keyof typeof styles] || styles.pending;
  };

  const formatDate = (dateString: string) => {
    return new Date(dateString).toLocaleDateString('fr-FR', {
      day: '2-digit',
      month: 'short',
      year: 'numeric'
    });
  };

  // ============================================
  // LOADING STATE
  // ============================================

  if (loading) {
    return (
      <div className="flex min-h-[400px] items-center justify-center">
        <div className="text-center">
          <div className="h-12 w-12 animate-spin rounded-full border-4 border-blue-600 border-t-transparent mx-auto"></div>
          <p className="mt-4 text-gray-600">Chargement des workspaces...</p>
        </div>
      </div>
    );
  }

  // ============================================
  // ERROR STATE
  // ============================================

  if (error) {
    return (
      <div className="flex min-h-[400px] items-center justify-center">
        <div className="text-center bg-white p-8 rounded-xl shadow-lg max-w-md">
          <AlertCircle className="mx-auto h-12 w-12 text-red-500 mb-4" />
          <h2 className="text-xl font-bold text-gray-900 mb-2">Erreur de connexion</h2>
          <p className="text-gray-600 mb-4">{error}</p>
          <button 
            onClick={fetchWorkspaces}
            className="bg-blue-600 text-white px-6 py-2 rounded-lg hover:bg-blue-700"
          >
            Réessayer
          </button>
        </div>
      </div>
    );
  }

  // ============================================
  // MAIN RENDER
  // ============================================

  return (
    <div className="min-h-screen bg-gray-50 p-6">
      <div className="max-w-7xl mx-auto">
        
        {/* Header with Logo */}
        <div className="flex items-center justify-between mb-8">
          <div className="flex items-center gap-6">
            <AppLogo href="/dashboard" />
            <div className="border-l border-gray-300 pl-6">
              <h1 className="text-3xl font-bold text-gray-900 mb-1">
                Mes Workspaces
              </h1>
              <p className="text-gray-600">
                Gérez vos espaces de travail pour l'analyse des fournisseurs
              </p>
            </div>
          </div>
        </div>

        {/* Actions Bar */}
        <div className="flex flex-col md:flex-row gap-4 mb-6">
          {/* Search */}
          <div className="relative flex-1">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-5 w-5 text-gray-400" />
            <input
              type="text"
              placeholder="Rechercher un workspace..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="w-full pl-10 pr-4 py-2.5 rounded-lg bg-white border border-gray-200 text-gray-900 placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
            />
          </div>

          {/* Filter */}
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-4 py-2.5 rounded-lg bg-white border border-gray-200 text-gray-900 focus:outline-none focus:ring-2 focus:ring-blue-500"
          >
            <option value="all">Tous les statuts</option>
            <option value="active">Actifs</option>
            <option value="archived">Archivés</option>
          </select>

          {/* Create Button */}
          <button
            onClick={() => setShowCreateModal(true)}
            className="flex items-center gap-2 px-6 py-2.5 bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-700 hover:to-indigo-700 text-white font-semibold rounded-lg transition-all shadow-md"
          >
            <Plus className="h-5 w-5" />
            Nouveau Workspace
          </button>
        </div>

        {/* Workspaces Grid */}
        {filteredWorkspaces.length === 0 ? (
          <div className="text-center py-16 bg-white rounded-2xl border border-gray-100 shadow-sm">
            <FolderOpen className="mx-auto h-16 w-16 text-gray-300 mb-4" />
            <h3 className="text-xl font-semibold text-gray-900 mb-2">
              {workspaces.length === 0 ? 'Aucun workspace' : 'Aucun résultat'}
            </h3>
            <p className="text-gray-500 mb-6">
              {workspaces.length === 0 
                ? 'Créez votre premier workspace pour commencer l\'analyse'
                : 'Modifiez vos critères de recherche'
              }
            </p>
            {workspaces.length === 0 && (
              <button
                onClick={() => setShowCreateModal(true)}
                className="inline-flex items-center gap-2 px-6 py-3 bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-700 hover:to-indigo-700 text-white font-semibold rounded-lg shadow-md"
              >
                <Plus className="h-5 w-5" />
                Créer mon premier workspace
              </button>
            )}
          </div>
        ) : (
          <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
            {filteredWorkspaces.map((workspace) => {
              const statusInfo = getStatusBadge(workspace);
              return (
                <div
                  key={workspace.id}
                  className="bg-white rounded-xl border border-gray-100 overflow-hidden hover:shadow-lg hover:border-blue-200 transition-all group shadow-sm"
                >
                  {/* Card Header */}
                  <div className="p-6 border-b border-gray-100">
                    <div className="flex items-start justify-between mb-3">
                      <div className="flex-1">
                        <h3 className="text-lg font-semibold text-gray-900 truncate">
                          {workspace.name}
                        </h3>
                        <span className={`inline-block mt-1 px-2 py-0.5 text-xs font-medium rounded ${DATA_TYPE_INFO[workspace.data_type as keyof typeof DATA_TYPE_INFO]?.color || 'bg-gray-100 text-gray-800'}`}>
                          {DATA_TYPE_INFO[workspace.data_type as keyof typeof DATA_TYPE_INFO]?.label || workspace.data_type}
                        </span>
                      </div>
                      <span className={`px-2 py-1 text-xs font-medium rounded ${statusInfo.className}`}>
                        {statusInfo.label}
                      </span>
                    </div>
                    {workspace.description && (
                      <p className="text-sm text-gray-500 line-clamp-2">
                        {workspace.description}
                      </p>
                    )}
                  </div>

                  {/* Card Stats */}
                  <div className="p-4 bg-gray-50 grid grid-cols-3 gap-4 text-center">
                    <div>
                      <div className="flex items-center justify-center gap-1 text-gray-400 mb-1">
                        <Database className="h-4 w-4" />
                      </div>
                      <p className="text-lg font-semibold text-gray-900">{workspace.row_count}</p>
                      <p className="text-xs text-gray-500">Lignes</p>
                    </div>
                    <div>
                      <div className="flex items-center justify-center gap-1 text-gray-400 mb-1">
                        <FileText className="h-4 w-4" />
                      </div>
                      <p className="text-lg font-semibold text-gray-900">{workspace.supplier_count}</p>
                      <p className="text-xs text-gray-500">Fournisseurs</p>
                    </div>
                    <div>
                      <div className="flex items-center justify-center gap-1 text-gray-400 mb-1">
                        {workspace.has_data ? (
                          <CheckCircle className="h-4 w-4 text-green-500" />
                        ) : (
                          <AlertCircle className="h-4 w-4 text-amber-500" />
                        )}
                      </div>
                      <p className="text-xs text-gray-500 mt-1">
                        {workspace.has_data ? 'Configuré' : 'Non configuré'}
                      </p>
                    </div>
                  </div>

                  {/* Card Actions */}
                  <div className="p-4 flex items-center justify-between bg-white">
                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => handleDeleteWorkspace(workspace)}
                        className="p-2 text-gray-400 hover:text-red-500 hover:bg-red-50 rounded-lg transition-colors"
                        title="Supprimer"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                    
                    {/* Main action button - different based on configuration state */}
                    {workspace.has_data ? (
                      <button
                        onClick={() => onSelectWorkspace(workspace.id, workspace.name)}
                        className="flex items-center gap-2 px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white font-medium rounded-lg transition-colors"
                      >
                        <BarChart3 className="h-4 w-4" />
                        Analyser
                        <ChevronRight className="h-4 w-4" />
                      </button>
                    ) : (
                      <button
                        onClick={() => onSelectWorkspace(workspace.id, workspace.name)}
                        className="flex items-center gap-2 px-4 py-2 bg-gradient-to-r from-amber-500 to-orange-500 hover:from-amber-600 hover:to-orange-600 text-white font-medium rounded-lg transition-colors"
                      >
                        <Settings className="h-4 w-4" />
                        Configurer
                        <ChevronRight className="h-4 w-4" />
                      </button>
                    )}
                  </div>

                  {/* Footer */}
                  <div className="px-4 py-2 bg-gray-50 text-xs text-gray-400 flex items-center gap-1 border-t border-gray-100">
                    <Calendar className="h-3 w-3" />
                    Créé le {formatDate(workspace.created_at)}
                  </div>
                </div>
              );
            })}
          </div>
        )}

        {/* Create Workspace Modal - METADATA ONLY */}
        {showCreateModal && (
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm overflow-y-auto py-8">
            <div className="bg-white rounded-2xl p-8 w-full max-w-lg mx-4 shadow-2xl">
              <h2 className="text-xl font-bold text-gray-900 mb-1 flex items-center gap-2">
                <Zap className="w-5 h-5 text-blue-600" />
                Nouveau Workspace
              </h2>
              <p className="text-gray-500 mb-6 text-sm">
                Créez un workspace SIGMAXIS V2 pour accéder à toutes les nouvelles fonctionnalités.
              </p>

              {/* Name Input */}
              <div className="mb-4">
                <label className="block text-sm font-medium text-gray-700 mb-2">
                  Nom du workspace *
                </label>
                <input
                  type="text"
                  value={newWorkspace.name}
                  onChange={(e) => setNewWorkspace({ ...newWorkspace, name: e.target.value })}
                  placeholder="Ex: Analyse Q1 2026"
                  className="w-full px-4 py-3 rounded-lg bg-gray-50 border border-gray-200 text-gray-900 placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                />
              </div>

              {/* Description Input */}
              <div className="mb-4">
                <label className="block text-sm font-medium text-gray-700 mb-2">
                  Description (optionnel)
                </label>
                <textarea
                  value={newWorkspace.description}
                  onChange={(e) => setNewWorkspace({ ...newWorkspace, description: e.target.value })}
                  placeholder="Description du workspace..."
                  rows={2}
                  className="w-full px-4 py-3 rounded-lg bg-gray-50 border border-gray-200 text-gray-900 placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent resize-none"
                />
              </div>

              {/* Data Type Selection */}
              <div className="mb-6">
                <div className="flex items-center justify-between mb-3">
                  <label className="block text-sm font-medium text-gray-700">
                    Type de workspace *
                  </label>
                  <button
                    type="button"
                    onClick={() => setShowLegacy(!showLegacy)}
                    className="text-xs text-gray-400 hover:text-gray-600 underline"
                  >
                    {showLegacy ? 'Masquer' : 'Voir'} formats legacy V1
                  </button>
                </div>

                <div className="space-y-3">
                  {/* Filtrer : V2 en haut, legacy masqués par défaut */}
                  {Object.entries(DATA_TYPE_INFO)
                    .filter(([key]) => showLegacy ? true : !['delays', 'late_days', 'mixed'].includes(key))
                    .map(([key, info]) => (
                    <label
                      key={key}
                      className={`flex items-start gap-3 p-4 rounded-xl border-2 cursor-pointer transition-all ${
                        newWorkspace.data_type === key
                          ? key === 'sigmaxis'
                            ? 'border-blue-500 bg-blue-50'
                            : 'border-gray-400 bg-gray-50'
                          : 'border-gray-200 bg-white hover:border-gray-300'
                      } ${
                        ['delays','late_days','mixed'].includes(key) ? 'opacity-60' : ''
                      }`}
                    >
                      <input
                        type="radio"
                        name="data_type"
                        value={key}
                        checked={newWorkspace.data_type === key}
                        onChange={(e) => setNewWorkspace({ ...newWorkspace, data_type: e.target.value })}
                        className="mt-1.5"
                      />
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-2 mb-1">
                          <span>{info.icon}</span>
                          <p className="font-semibold text-gray-900 text-sm">{info.label}</p>
                          <span className={`text-[10px] font-bold px-1.5 py-0.5 rounded-full ${info.badgeColor}`}>
                            {info.badge}
                          </span>
                        </div>
                        <p className="text-xs text-gray-500 mb-2">{info.description}</p>
                        {/* Colonnes attendues */}
                        <p className="text-[10px] text-gray-400 mb-2">
                          Colonnes: <code className="bg-gray-100 px-1 rounded text-gray-600">{info.columns.slice(0,4).join(', ')}{info.columns.length > 4 ? '...' : ''}</code>
                        </p>
                        {/* Features (V2 seulement) */}
                        {'features' in info && !['delays','late_days','mixed'].includes(key) && (
                          <div className="flex flex-wrap gap-1">
                            {(info.features as string[]).map(f => (
                              <span key={f} className="text-[10px] px-2 py-0.5 bg-blue-100 text-blue-700 rounded-full">{f}</span>
                            ))}
                          </div>
                        )}
                      </div>
                    </label>
                  ))}
                </div>
              </div>

              {/* Info box V2 */}
              <div className={`mb-6 p-4 rounded-xl border ${
                newWorkspace.data_type === 'sigmaxis'
                  ? 'bg-blue-50 border-blue-200'
                  : ['delays','late_days','mixed'].includes(newWorkspace.data_type)
                    ? 'bg-amber-50 border-amber-200'
                    : 'bg-gray-50 border-gray-200'
              }`}>
                <div className="flex items-start gap-3">
                  <Zap className={`h-5 w-5 flex-shrink-0 mt-0.5 ${
                    newWorkspace.data_type === 'sigmaxis' ? 'text-blue-500' : 'text-amber-500'
                  }`} />
                  <div>
                    {newWorkspace.data_type === 'sigmaxis' ? (
                      <>
                        <p className="text-sm font-semibold text-blue-800 mb-1">Format SIGMAXIS V2 — Import Intelligent</p>
                        <p className="text-xs text-blue-600">
                          Après création, importez votre CSV via <strong>SIGMAXIS → Import CSV</strong>.
                          Le système détecte automatiquement 76 alias de colonnes (ex: "fournisseur", "supplier", "nom_frs"...).
                          Toutes les fonctionnalités seront disponibles : KPIs, IA, alertes.
                        </p>
                      </>
                    ) : ['delays','late_days','mixed'].includes(newWorkspace.data_type) ? (
                      <>
                        <p className="text-sm font-semibold text-amber-800 mb-1">Format Legacy V1</p>
                        <p className="text-xs text-amber-600">
                          Ce format est maintenu pour compatibilité. Pour profiter de toutes les nouvelles
                          fonctionnalités (IA, alertes), utilisez le format SIGMAXIS V2.
                        </p>
                      </>
                    ) : (
                      <>
                        <p className="text-sm font-semibold text-gray-800 mb-1">Étape suivante : Import CSV</p>
                        <p className="text-xs text-gray-600">
                          Après création, importez vos données via SIGMAXIS → Import CSV.
                        </p>
                      </>
                    )}
                  </div>
                </div>
              </div>

              {/* Actions */}
              <div className="flex gap-3">
                <button
                  onClick={() => {
                    setShowCreateModal(false);
                    setNewWorkspace({ name: '', description: '', data_type: 'sigmaxis' });
                    setShowLegacy(false);
                  }}
                  className="flex-1 px-4 py-3 bg-gray-100 hover:bg-gray-200 text-gray-700 font-medium rounded-lg transition-colors"
                >
                  Annuler
                </button>
                <button
                  onClick={handleCreateWorkspace}
                  disabled={creating || !newWorkspace.name.trim()}
                  className="flex-1 px-4 py-3 bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-700 hover:to-indigo-700 disabled:from-gray-400 disabled:to-gray-400 disabled:cursor-not-allowed text-white font-medium rounded-lg transition-all"
                >
                  {creating ? 'Création...' : 'Créer le Workspace'}
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
