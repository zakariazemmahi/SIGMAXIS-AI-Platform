'use client';

/**
 * RoleGuard — Composant de protection conditionnelle basé sur le rôle RBAC.
 *
 * Usage :
 *   <RoleGuard minRole="analyst">
 *     <ImportUploadPanel />
 *   </RoleGuard>
 *
 *   <RoleGuard minRole="admin" fallback={<p>Admin requis</p>}>
 *     <AdminPanel />
 *   </RoleGuard>
 */

import React from 'react';
import { Lock } from 'lucide-react';
import { useCurrentUser, UserRole } from '../lib/auth/useCurrentUser';

const ROLE_LEVELS: Record<UserRole | 'user', number> = {
  viewer:  1,
  user:    1,
  analyst: 2,
  admin:   3,
};

interface RoleGuardProps {
  /** Rôle minimum requis pour afficher les enfants */
  minRole: 'viewer' | 'analyst' | 'admin';
  /** Contenu affiché si l'utilisateur n'a pas le rôle requis (défaut: message d'accès refusé) */
  fallback?: React.ReactNode;
  /** Si true, ne rend rien du tout au lieu d'afficher le fallback */
  silent?: boolean;
  children: React.ReactNode;
}

export default function RoleGuard({ minRole, fallback, silent = false, children }: RoleGuardProps) {
  const user = useCurrentUser();

  // Pas encore chargé
  if (!user.loaded) return null;

  const minLevel = ROLE_LEVELS[minRole];
  const hasAccess = user.roleLevel >= minLevel;

  if (hasAccess) return <>{children}</>;

  if (silent) return null;

  if (fallback) return <>{fallback}</>;

  // Message par défaut
  const roleLabel: Record<string, string> = {
    viewer: 'utilisateur connecté',
    analyst: 'analyste',
    admin: 'administrateur',
  };

  return (
    <div className="flex flex-col items-center justify-center py-10 text-center">
      <div className="w-12 h-12 rounded-full bg-gray-800 flex items-center justify-center mb-3">
        <Lock className="w-6 h-6 text-gray-500" />
      </div>
      <p className="text-sm font-medium text-gray-300">Accès restreint</p>
      <p className="text-xs text-gray-500 mt-1">
        Cette fonctionnalité nécessite le rôle{' '}
        <span className="text-amber-400 font-medium">{roleLabel[minRole]}</span>.
      </p>
      <p className="text-xs text-gray-600 mt-1">
        Votre rôle actuel : <span className="text-gray-400">{user.role}</span>
      </p>
    </div>
  );
}

/**
 * RoleButton — Bouton désactivé automatiquement si l'utilisateur n'a pas le rôle.
 */
interface RoleButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  minRole: 'viewer' | 'analyst' | 'admin';
  children: React.ReactNode;
}

export function RoleButton({ minRole, children, className = '', ...props }: RoleButtonProps) {
  const user = useCurrentUser();
  const minLevel = ROLE_LEVELS[minRole];
  const hasAccess = user.roleLevel >= minLevel;

  return (
    <button
      {...props}
      disabled={!hasAccess || props.disabled}
      title={!hasAccess ? `Rôle ${minRole} requis` : props.title}
      className={`${className} ${!hasAccess ? 'opacity-40 cursor-not-allowed' : ''}`}
    >
      {children}
    </button>
  );
}

/**
 * RoleBadge — Badge affichant le rôle actuel de l'utilisateur.
 */
export function RoleBadge() {
  const user = useCurrentUser();
  if (!user.loaded || !user.email) return null;

  const config: Record<string, { bg: string; text: string; label: string }> = {
    admin:   { bg: 'bg-purple-500/15', text: 'text-purple-300', label: 'Admin' },
    analyst: { bg: 'bg-blue-500/15',   text: 'text-blue-300',   label: 'Analyste' },
    viewer:  { bg: 'bg-gray-800',      text: 'text-gray-400',   label: 'Viewer' },
    user:    { bg: 'bg-gray-800',      text: 'text-gray-400',   label: 'Viewer' },
  };

  const c = config[user.role] ?? config.viewer;

  return (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-medium ${c.bg} ${c.text}`}>
      <span className="w-1.5 h-1.5 rounded-full bg-current opacity-75" />
      {c.label}
    </span>
  );
}
