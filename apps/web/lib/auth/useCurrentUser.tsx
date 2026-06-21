'use client';

/**
 * useCurrentUser — Hook RBAC global
 *
 * En DEV (backend hors-ligne) : rôle analyst par défaut.
 * En PROD : lit la session Supabase puis interroge /api/admin/check-user-role.
 */

import { useState, useEffect, useCallback, createContext, useContext } from 'react';
import axios from 'axios';

const API_BASE_URL = process.env.NEXT_PUBLIC_SUPPLIER_API_URL ?? 'http://127.0.0.1:8000';

// ============================================================
// TYPES
// ============================================================

export type UserRole = 'viewer' | 'analyst' | 'admin' | 'user';

export interface RBACUser {
  id: string;
  email: string;
  role: UserRole;
  roleLevel: number;
  displayName: string | null;
  isAdmin: boolean;
  isAnalyst: boolean;
  isViewer: boolean;
  canWrite: boolean;
  canImport: boolean;
  canTrain: boolean;
  canManageUsers: boolean;
  loaded: boolean;
  error: string | null;
}

const ROLE_LEVELS: Record<string, number> = {
  viewer: 1, user: 1, analyst: 2, admin: 3,
};

function buildUser(id: string, email: string, role: string, displayName: string | null): RBACUser {
  const level = ROLE_LEVELS[role] ?? 1;
  return {
    id, email, role: role as UserRole, roleLevel: level, displayName,
    isAdmin: level >= 3, isAnalyst: level >= 2, isViewer: level >= 1,
    canWrite: level >= 2, canImport: level >= 2, canTrain: level >= 2,
    canManageUsers: level >= 3,
    loaded: true, error: null,
  };
}

const DEFAULT_USER: RBACUser = {
  id: '', email: '', role: 'viewer', roleLevel: 1, displayName: null,
  isAdmin: false, isAnalyst: false, isViewer: false,
  canWrite: false, canImport: false, canTrain: false, canManageUsers: false,
  loaded: false, error: null,
};

// ============================================================
// CONTEXT
// ============================================================

const RBACContext = createContext<RBACUser>(DEFAULT_USER);

export function useCurrentUser(): RBACUser {
  return useContext(RBACContext);
}

// ============================================================
// PROVIDER
// ============================================================

export function RBACProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<RBACUser>(DEFAULT_USER);

  const loadUser = useCallback(async () => {
    try {
      // Essayer d'obtenir la session via l'API interne Next.js (evite les imports Supabase directs)
      let userId = '';
      let email = '';

      try {
        // Appel à l'endpoint Next.js qui lit le cookie Supabase
        const sessionRes = await fetch('/api/auth/session', { credentials: 'include' });
        if (sessionRes.ok) {
          const sessionData = await sessionRes.json();
          userId = sessionData?.user?.id ?? '';
          email = sessionData?.user?.email ?? '';
        }
      } catch {
        // session endpoint absent — dev mode
      }

      if (!userId) {
        // Pas de session → mode dev si en développement
        if (process.env.NODE_ENV === 'development') {
          setUser(buildUser('dev-id', 'dev@sigmaxis.local', 'analyst', 'Dev Mode'));
        } else {
          setUser({ ...DEFAULT_USER, loaded: true });
        }
        return;
      }

      // Interroger le backend RBAC
      try {
        const res = await axios.get(`${API_BASE_URL}/api/admin/check-user-role`, {
          params: { user_id: userId },
          timeout: 3000,
        });
        const { role, display_name } = res.data;
        setUser(buildUser(userId, email, role ?? 'viewer', display_name ?? null));
      } catch {
        // Backend hors ligne → viewer par défaut (sécurisé)
        setUser(buildUser(userId, email, 'viewer', null));
      }

    } catch {
      // Toute erreur critique → mode dev analyst
      if (process.env.NODE_ENV === 'development') {
        setUser(buildUser('dev-id', 'dev@sigmaxis.local', 'analyst', 'Dev Mode'));
      } else {
        setUser({ ...DEFAULT_USER, loaded: true });
      }
    }
  }, []);

  useEffect(() => { loadUser(); }, [loadUser]);

  return <RBACContext.Provider value={user}>{children}</RBACContext.Provider>;
}
