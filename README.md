# 🏭 SIGMAXIS AI Platform
### Plateforme Intelligente de Gestion des Performances Fournisseurs

> **Projet académique** — ENSAM Casablanca  
> **Stack** : FastAPI · PostgreSQL (Supabase) · Next.js 15 · RandomForest / XGBoost · Recharts · SHAP

---

## 📋 Table des matières

1. [Présentation du projet](#-présentation-du-projet)
2. [Architecture](#-architecture)
3. [Prérequis](#-prérequis)
4. [Installation & Démarrage](#-installation--démarrage)
5. [Variables d'environnement](#-variables-denvironnement)
6. [Configuration Supabase](#-configuration-supabase)
7. [Fonctionnalités](#-fonctionnalités)
8. [API Reference](#-api-reference)
9. [Rôles & Permissions (RBAC)](#-rôles--permissions-rbac)
10. [Compte de test](#-compte-de-test)
11. [Tests](#-tests)
12. [Structure du projet](#-structure-du-projet)

---

## 🎯 Présentation du projet

**SIGMAXIS** est une plateforme d'intelligence artificielle dédiée à la **gestion avancée des performances fournisseurs**. Elle permet aux équipes qualité et achats de :

- 📊 **Suivre les KPIs** fournisseurs en temps réel (OTD, PPM, Score de risque, ABC)
- 🤖 **Prédire les risques** de retard et défauts qualité grâce à des modèles ML (RandomForest, XGBoost)
- 🔔 **Générer des alertes** automatiques sur les dérives qualité
- ✅ **Piloter les actions correctives** via un workflow Kanban intégré
- ⚡ **Analyser les PFMEA** avec mise à jour automatique des RPN
- 📥 **Importer des données CSV** avec contrôle qualité intelligent (LLM-assisted)
- 🔀 **Gérer les changements techniques** (Engineering Change Notices)

---

## 🏗 Architecture

```
next-supabase-saas-kit-lite/
├── backend/                          # API FastAPI (Python 3.11+)
│   ├── main.py                       # Point d'entrée — 112+ routes
│   ├── models_v2.py                  # 10 modèles SQLAlchemy
│   ├── database.py                   # Configuration PostgreSQL
│   ├── auth/rbac.py                  # RBAC (viewer / analyst / admin)
│   ├── services/                     # Logique métier
│   │   ├── kpi_engine.py             # Calculs OTD, PPM, ABC, Score
│   │   ├── alert_service.py          # Génération d'alertes automatiques
│   │   ├── prediction_service.py     # Orchestration modèles ML
│   │   ├── engineering_service.py    # Gestion ECN / versions design
│   │   └── pfmea_service.py          # PFMEA + calcul RPN automatique
│   ├── ml/                           # Moteur IA
│   │   ├── delay_predictor.py        # RandomForest — prédiction retards
│   │   ├── quality_predictor.py      # XGBoost — prédiction défauts
│   │   └── explainer.py              # SHAP — explicabilité des prédictions
│   ├── routes/                       # Routeurs API v2
│   │   ├── kpi_routes.py             # /api/kpis/*
│   │   ├── prediction_routes.py      # /api/predictions/*
│   │   ├── alert_routes.py           # /api/alerts/*
│   │   ├── action_routes.py          # /api/actions/*
│   │   ├── engineering_routes.py     # /api/engineering/*
│   │   └── quality_routes.py         # /api/quality/* + /api/quality/pfmea/*
│   ├── migrations/                   # Scripts SQL
│   │   ├── v2_schema.sql             # Schéma complet de la base
│   │   ├── 001_create_users_workspaces.sql
│   │   └── 002_seed_data.sql
│   ├── requirements.txt              # Dépendances Python
│   └── env.example                   # Exemple variables d'environnement backend
│
└── apps/web/                         # Frontend Next.js 15
    ├── app/
    │   ├── sigmaxis/page.tsx         # Page principale (8 onglets)
    │   └── (auth)/                   # Pages d'authentification Supabase
    ├── components/
    │   ├── dashboard/                # KPI Cards, Ranking, ABC, Trends, Risk
    │   ├── quality/                  # DataQuality, PFMEA, ControlPlan
    │   ├── alerts/                   # AlertPanel, AlertBadge
    │   ├── actions/                  # Kanban workflow
    │   └── predictions/              # PredictionPanel, SHAP, Timeline
    ├── lib/auth/useCurrentUser.tsx   # Hook RBAC React
    └── env.example                   # Exemple variables d'environnement frontend
```

---

## ✅ Prérequis

| Outil | Version minimale | Lien |
|-------|-----------------|------|
| **Python** | 3.11+ | [python.org](https://python.org) |
| **Node.js** | 18+ | [nodejs.org](https://nodejs.org) |
| **pnpm** | 8+ | `npm install -g pnpm` |
| **Supabase CLI** | Dernière | `npm install -g supabase` |
| **Git** | 2.x | [git-scm.com](https://git-scm.com) |

---

## 🚀 Installation & Démarrage

### Étape 1 — Cloner le dépôt

```bash
git clone <url-du-depot>
cd next-supabase-saas-kit-lite
```

### Étape 2 — Démarrer Supabase (base de données)

```bash
# Initialiser et démarrer Supabase local
npx supabase start

# La commande affiche les clés : notez SUPABASE_URL et ANON_KEY
```

Une fois Supabase démarré, **appliquer le schéma de base de données** :

```bash
# Appliquer le schéma principal
psql postgresql://postgres:postgres@localhost:54322/postgres \
  -f backend/migrations/v2_schema.sql

# Appliquer les migrations utilisateurs/workspaces
psql postgresql://postgres:postgres@localhost:54322/postgres \
  -f backend/migrations/001_create_users_workspaces.sql

# Insérer les données de démo (optionnel)
psql postgresql://postgres:postgres@localhost:54322/postgres \
  -f backend/migrations/002_seed_data.sql
```

> **Windows** : Utilisez l'outil `psql` de PostgreSQL ou le client Supabase Studio sur `http://localhost:54323`

### Étape 3 — Backend FastAPI (Python)

```bash
# Depuis la racine du projet
# Créer et activer un environnement virtuel
python -m venv .venv

# Linux/Mac
source .venv/bin/activate

# Windows
.venv\Scripts\activate

# Installer les dépendances
pip install -r backend/requirements.txt

# Configurer les variables d'environnement
cp backend/env.example backend/.env
# Éditez backend/.env avec vos paramètres

# Initialiser la base de données + seed automatique
python backend/migrate_and_seed.py

# Lancer l'API
uvicorn backend.main:app --reload --port 8000
```

✅ **API disponible sur** : `http://localhost:8000`  
📖 **Documentation interactive (Swagger)** : `http://localhost:8000/docs`

### Étape 4 — Frontend Next.js

```bash
# Installer les dépendances pnpm (depuis la racine)
pnpm install

# Configurer les variables d'environnement frontend
cp apps/web/env.example apps/web/.env.local
# Éditez apps/web/.env.local avec vos clés Supabase

# Lancer le serveur de développement
cd apps/web
pnpm dev
# OU depuis la racine :
pnpm --filter web dev
```

✅ **Frontend disponible sur** : `http://localhost:3000`  
🏭 **Tableau de bord SIGMAXIS** : `http://localhost:3000/sigmaxis`

---

## 🔧 Variables d'environnement

### Backend — `backend/.env`

Copiez `backend/env.example` vers `backend/.env` :

```env
# URL de connexion PostgreSQL (Supabase local)
DATABASE_URL=postgresql://postgres:postgres@127.0.0.1:54322/postgres

# Mode développement (authentification simplifiée)
DEV_MODE=true

# Clé API Groq (pour l'ingestion CSV intelligente par LLM — optionnel)
GROQ_API_KEY=your_groq_api_key_here
```

### Frontend — `apps/web/.env.local`

Copiez `apps/web/env.example` vers `apps/web/.env.local` :

```env
# URL du backend FastAPI
NEXT_PUBLIC_SUPPLIER_API_URL=http://127.0.0.1:8000

# Configuration Supabase (récupérée via : npx supabase status)
NEXT_PUBLIC_SUPABASE_URL=http://127.0.0.1:54321
NEXT_PUBLIC_SUPABASE_ANON_KEY=<votre-clé-anon-supabase>
SUPABASE_SERVICE_ROLE_KEY=<votre-service-role-key>

# Configuration site
NEXT_PUBLIC_SITE_URL=http://localhost:3000
NEXT_PUBLIC_PRODUCT_NAME=SIGMAXIS
NEXT_PUBLIC_DEFAULT_THEME_MODE=light
```

---

## 🗄 Configuration Supabase

### Option A — Supabase local (recommandé pour le développement)

```bash
# 1. Installer la CLI Supabase
npm install -g supabase

# 2. Démarrer Supabase local
npx supabase start

# 3. Récupérer les clés
npx supabase status
# → Note : API URL, anon key, service_role key

# 4. Accéder à Supabase Studio
open http://localhost:54323
```

### Option B — Supabase Cloud (production)

1. Créer un projet sur [supabase.com](https://supabase.com)
2. Récupérer les clés depuis **Settings → API**
3. Aller dans **SQL Editor** et exécuter les scripts :
   - `backend/migrations/v2_schema.sql`
   - `backend/migrations/001_create_users_workspaces.sql`
   - `backend/migrations/002_seed_data.sql` (optionnel)
4. Mettre à jour les variables d'environnement avec les clés de production

### Schéma de la base de données

Le fichier `backend/migrations/v2_schema.sql` contient :

| Table | Description |
|-------|-------------|
| `suppliers` | Fournisseurs avec KPIs et scores |
| `orders` | Commandes (date prévue/réelle, défauts) |
| `quality_incidents` | Incidents qualité avec contexte |
| `kpi_definitions` | KPIs configurables par workspace |
| `kpi_values` | Valeurs historisées des KPIs |
| `alerts` | Alertes automatiques générées |
| `corrective_actions` | Actions correctives (workflow Kanban) |
| `pfmea_entries` | Analyses PFMEA avec RPN |
| `engineering_changes` | Changements techniques (ECN) |
| `workspaces` | Espaces de travail multi-tenant |
| `workspace_members` | Membres et rôles par workspace |

---

## ⚡ Fonctionnalités

### 📊 KPI Dashboard
- Vue globale : OTD (On-Time Delivery), PPM (défauts par million), Score de risque
- Classement fournisseurs par performance
- Classification ABC (Pareto automatique)
- Graphiques de tendances temporelles (Recharts)

### 🤖 Prédictions IA
- **RandomForest** : prédiction de probabilité de retard par fournisseur
- **XGBoost** : prédiction du taux de défaut qualité
- **SHAP** : explicabilité des facteurs de risque (top features)
- Horizon configurable : prochaine livraison / 2 semaines / 1 mois

### 🔔 Système d'alertes
- Génération automatique basée sur seuils configurables
- Détection de dérives qualité progressives
- Notifications par niveau (critique / avertissement / info)

### ✅ Actions correctives
- Kanban board intégré (À faire / En cours / Terminé)
- Workflow complet avec responsable, date butoir, statut
- Traçabilité complète des actions

### ⚡ PFMEA & Qualité
- Analyse PFMEA avec calcul automatique du RPN
- Mise à jour automatique de l'occurrence basée sur les données réelles
- Plan de contrôle associé

### 📥 Import CSV intelligent
- Support CSV (virgule & point-virgule)
- Data Quality Gate : détection doublons, valeurs manquantes, hors bornes
- Ingestion LLM-assistée (Groq) pour mapping automatique des colonnes

### 🔀 Ingénierie
- Gestion des Engineering Change Notices (ECN)
- Versioning des designs (avant/après changement)
- Timeline visuelle des changements techniques

---

## 📡 API Reference

**Base URL** : `http://localhost:8000`  
**Documentation interactive** : `http://localhost:8000/docs`

| Méthode | Endpoint | Rôle min. | Description |
|---------|----------|-----------|-------------|
| GET | `/api/kpis/global` | viewer | KPIs globaux consolidés |
| GET | `/api/kpis/suppliers` | viewer | Classement fournisseurs |
| GET | `/api/kpis/abc` | viewer | Classification ABC Pareto |
| GET | `/api/predictions/suppliers/{id}` | viewer | Prédiction risque fournisseur |
| POST | `/api/predictions/train` | analyst | Entraîner les modèles ML |
| GET | `/api/alerts` | viewer | Liste des alertes actives |
| POST | `/api/alerts/generate` | analyst | Générer alertes automatiques |
| GET | `/api/actions` | viewer | Liste des actions correctives |
| POST | `/api/actions` | analyst | Créer une action corrective |
| PUT | `/api/actions/{id}/status` | analyst | Changer le statut d'une action |
| GET | `/api/quality/pfmea/summary` | viewer | Résumé PFMEA + RPN |
| POST | `/api/quality/pfmea/auto-update` | analyst | Auto-update occurrence PFMEA |
| POST | `/api/import/upload` | analyst | Import de données CSV |
| GET | `/api/engineering/timeline` | viewer | Timeline des ECN |
| GET | `/health` | — | Health check API |
| GET | `/api/dashboard/data` | viewer | Données dashboard principal |

---

## 👥 Rôles & Permissions (RBAC)

| Rôle | Niveau | Permissions |
|------|--------|-------------|
| `viewer` | 1 | Lecture KPIs, alertes, PFMEA, prédictions, actions |
| `analyst` | 2 | + Import CSV, créer/modifier actions, entraîner ML, générer alertes |
| `admin` | 3 | + Gestion utilisateurs, suppression données, configuration workspace |

> **Mode développement** (`DEV_MODE=true`) : tout utilisateur sans header `X-User-ID` reçoit automatiquement le rôle `analyst`.

---

## 🔐 Compte de test

Pour tester l'application en mode développement :

| Champ | Valeur |
|-------|--------|
| Email | `test@sigmaxis.com` |
| Mot de passe | `Test1234!` |
| Rôle | `analyst` |

> **Note** : Créez ce compte via Supabase Studio (`http://localhost:54323`) dans la section **Authentication**.  
> En mode `DEV_MODE=true`, l'authentification est optionnelle et le rôle `analyst` est accordé par défaut.

---

## 🧪 Tests

```bash
# Test end-to-end complet (sans Supabase requis)
python backend/test_e2e.py

# Vérification de la connexion à la base de données
python backend/test_connection.py

# Test de l'ingestion CSV étendue
python backend/test_extended_ingestion.py

# Test du point de terminaison API
python backend/test_endpoint.py

# Test des rôles RBAC
python backend/test_role_check.py

# Test export PDF
python backend/test_pdf_export.py
```

---

## 📁 Structure du projet

```
next-supabase-saas-kit-lite/
├── apps/
│   ├── web/                  # Application Next.js 15 (frontend)
│   └── e2e/                  # Tests end-to-end Playwright
├── backend/                  # API FastAPI (Python)
├── packages/                 # Packages partagés (monorepo)
├── tooling/                  # Configuration outils (ESLint, TypeScript)
├── docs/                     # Documentation technique
├── turbo.json                # Configuration Turborepo
├── pnpm-workspace.yaml       # Configuration workspace pnpm
└── package.json              # Package principal du monorepo
```

---

## 📞 Support

Pour toute question relative à l'installation ou à l'utilisation :

- 📧 Contactez l'équipe projet SIGMAXIS
- 📖 Consultez la documentation complète dans `/docs`
- 🐛 Consultez les logs FastAPI : `http://localhost:8000/docs`

---

*Projet réalisé dans le cadre du cours de développement d'applications intelligentes — ENSAM Casablanca, 2025–2026.*
