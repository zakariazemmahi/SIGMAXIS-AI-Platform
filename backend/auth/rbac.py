"""
SIGMAXIS Platform — RBAC (Role-Based Access Control)
======================================================

Fournit des dépendances FastAPI réutilisables pour protéger les routes
selon les 3 rôles de la plateforme :

  • VIEWER  (viewer / user) — lecture seule
  • ANALYST (analyst)       — lecture + import + actions correctives
  • ADMIN   (admin)         — accès total + gestion utilisateurs

Usage dans une route FastAPI :
-------------------------------

    from backend.auth.rbac import require_viewer, require_analyst, require_admin, CurrentUser

    # Route accessible à tous les connectés (viewer+)
    @router.get("/data")
    async def get_data(user: CurrentUser = Depends(require_viewer)):
        ...

    # Route analyst+ uniquement
    @router.post("/import")
    async def import_data(user: CurrentUser = Depends(require_analyst)):
        ...

    # Route admin uniquement
    @router.delete("/user/{id}")
    async def delete_user(user: CurrentUser = Depends(require_admin)):
        ...

Headers requis par le client :
--------------------------------
    X-User-ID    : UUID de l'utilisateur (depuis Supabase session)
    X-User-Email : email (optionnel, pour logs)

En développement (DEV_MODE=true dans .env) :
    Si X-User-ID est absent → rôle ANALYST accordé automatiquement
    pour faciliter les tests sans base de données active.
"""

import os
import uuid
from typing import Optional
from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

try:
    from backend.database import get_db
except ImportError:
    from database import get_db


# ============================================
# CONFIGURATION
# ============================================

# En mode DEV, l'absence d'auth accorde le rôle ANALYST automatiquement
DEV_MODE = os.getenv("DEV_MODE", "true").lower() in ("true", "1", "yes")

# Hiérarchie des rôles (niveau croissant)
ROLE_HIERARCHY = {
    "viewer":  1,
    "user":    1,   # alias legacy
    "analyst": 2,
    "admin":   3,
}


# ============================================
# USER CONTEXT
# ============================================

@dataclass
class CurrentUser:
    """Contexte utilisateur injecté dans les routes protégées."""
    user_id: str
    email: str
    role: str
    role_level: int
    is_dev_bypass: bool = False

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"

    @property
    def is_analyst_or_above(self) -> bool:
        return self.role_level >= 2

    @property
    def is_viewer_or_above(self) -> bool:
        return self.role_level >= 1


# ============================================
# CORE AUTH DEPENDENCY
# ============================================

async def _get_current_user(
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    x_user_email: Optional[str] = Header(None, alias="X-User-Email"),
    # Support also the admin header for backward compatibility
    x_admin_user_id: Optional[str] = Header(None, alias="X-Admin-User-ID"),
    db: Session = Depends(get_db),
) -> CurrentUser:
    """
    Résoudre l'identité et le rôle de l'utilisateur courant.

    Ordre de résolution :
      1. Header X-User-ID  (utilisateurs normaux)
      2. Header X-Admin-User-ID (compatibilité route admin existante)
      3. Mode DEV (fallback automatique avec rôle analyst)
    """
    effective_id = x_user_id or x_admin_user_id

    # ---- Mode développement sans auth ----
    if not effective_id:
        if DEV_MODE:
            return CurrentUser(
                user_id="00000000-0000-0000-0000-000000000000",
                email="dev@sigmaxis.local",
                role="analyst",
                role_level=2,
                is_dev_bypass=True,
            )
        raise HTTPException(
            status_code=401,
            detail="Authentification requise. Header X-User-ID manquant.",
        )

    # ---- Valider UUID ----
    try:
        user_uuid = uuid.UUID(effective_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Format X-User-ID invalide (UUID attendu).")

    # ---- Chercher le rôle en base ----
    try:
        row = db.execute(
            text("SELECT role::text, is_active, email FROM user_roles WHERE user_id = :uid"),
            {"uid": str(user_uuid)},
        ).fetchone()
    except Exception:
        # DB non disponible → DEV_MODE fallback
        if DEV_MODE:
            return CurrentUser(
                user_id=str(user_uuid),
                email=x_user_email or "dev@sigmaxis.local",
                role="analyst",
                role_level=2,
                is_dev_bypass=True,
            )
        raise HTTPException(status_code=503, detail="Base de données inaccessible.")

    if not row:
        # Utilisateur authentifié mais pas encore dans user_roles → viewer par défaut
        return CurrentUser(
            user_id=str(user_uuid),
            email=x_user_email or "",
            role="viewer",
            role_level=1,
        )

    role_str, is_active, db_email = row[0], row[1], row[2]

    if not is_active:
        raise HTTPException(status_code=403, detail="Compte désactivé.")

    role_level = ROLE_HIERARCHY.get(role_str, 1)

    return CurrentUser(
        user_id=str(user_uuid),
        email=x_user_email or db_email or "",
        role=role_str,
        role_level=role_level,
    )


# ============================================
# ROLE-BASED DEPENDENCIES
# ============================================

def _make_role_dependency(min_level: int, min_role_name: str):
    """Factory qui crée une dépendance exigeant un niveau de rôle minimum."""
    async def _dep(user: CurrentUser = Depends(_get_current_user)) -> CurrentUser:
        if user.role_level < min_level:
            raise HTTPException(
                status_code=403,
                detail=(
                    f"Accès refusé. Rôle '{min_role_name}' ou supérieur requis. "
                    f"Votre rôle actuel : '{user.role}'."
                ),
            )
        return user
    return _dep


# Dépendances publiques à importer dans les routes
require_viewer  = _make_role_dependency(1, "viewer")   # Tout utilisateur connecté
require_analyst = _make_role_dependency(2, "analyst")  # Analyst + Admin
require_admin   = _make_role_dependency(3, "admin")    # Admin uniquement


# ============================================
# PERMISSIONS MÉTIER (helpers optionnels)
# ============================================

class Permission:
    """
    Permissions métier centralisées.
    Permet de changer les règles dans un seul endroit.
    """

    # ---- Lecture ----
    VIEW_KPIS        = require_viewer    # Tout le monde voit les KPIs
    VIEW_ALERTS      = require_viewer
    VIEW_DEFECTS     = require_viewer
    VIEW_PFMEA       = require_viewer
    VIEW_PREDICTIONS = require_viewer

    # ---- Écriture / Actions ----
    IMPORT_DATA      = require_analyst   # Import CSV
    GENERATE_ALERTS  = require_analyst   # Déclencher scan alertes
    CREATE_ACTION    = require_analyst   # Créer action corrective
    UPDATE_ACTION    = require_analyst   # Avancer statut action
    TRAIN_MODEL      = require_analyst   # Entraîner le modèle ML
    UPDATE_PFMEA     = require_analyst   # Auto-update PFMEA

    # ---- Administration ----
    MANAGE_USERS     = require_admin     # CRUD utilisateurs
    PROMOTE_ROLES    = require_admin     # Changer les rôles
    DELETE_DATA      = require_admin     # Suppression données
    VIEW_AUDIT_LOG   = require_admin     # Voir les logs d'audit
