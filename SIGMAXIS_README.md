# SIGMAXIS AI Platform — Guide de démarrage

> Plateforme intelligente de gestion des performances fournisseurs.
> **Stack** : FastAPI · PostgreSQL (Supabase) · Next.js 15 · RandomForest/XGBoost · Recharts

---

## Architecture

```
next-supabase-saas-kit-lite/
├── backend/                     # API FastAPI (Python)
│   ├── main.py                  # Entry point — 112 routes
│   ├── auth/rbac.py             # RBAC (viewer/analyst/admin)
│   ├── models_v2.py             # 10 modèles SQLAlchemy
│   ├── services/                # Logique métier
│   │   ├── kpi_engine.py        # OTD, PPM, ABC, Score
│   │   ├── alert_service.py     # Génération alertes
│   │   ├── prediction_service.py# Orchestration ML
│   │   ├── engineering_service.py
│   │   └── pfmea_service.py     # PFMEA + RPN auto
│   ├── ml/                      # Modèles IA
│   │   ├── delay_predictor.py   # RandomForest retards
│   │   ├── quality_predictor.py # Prédiction défauts
│   │   └── explainer.py         # SHAP explicabilité
│   ├── routes/                  # Endpoints API
│   │   ├── kpi_routes.py        # /api/kpis/*
│   │   ├── prediction_routes.py # /api/predictions/*
│   │   ├── alert_routes.py      # /api/alerts/*
│   │   ├── action_routes.py     # /api/actions/*
│   │   ├── engineering_routes.py# /api/engineering/*
│   │   └── quality_routes.py    # /api/quality/* + /api/quality/pfmea/*
│   └── migrations/v2_schema.sql # SQL pour Supabase
│
└── apps/web/                    # Frontend Next.js
    ├── app/sigmaxis/page.tsx    # Page principale (8 onglets)
    ├── components/
    │   ├── dashboard/           # KPI, Ranking, ABC, Trends, Risk
    │   ├── quality/             # DataQuality, PFMEA, ControlPlan
    │   ├── alerts/              # AlertPanel
    │   ├── actions/             # Kanban workflow
    │   └── predictions/         # PredictionPanel, SHAP, Timeline
    └── lib/auth/useCurrentUser.tsx  # Hook RBAC React
```

---

## Démarrage Rapide

### Prérequis
- Python 3.11+
- Node.js 18+
- Supabase CLI

### 1 — Supabase (Base de données)

```bash
# Démarrer Supabase local
npx supabase start

# Appliquer le schéma v2
psql postgresql://postgres:postgres@localhost:54322/postgres \
  -f backend/migrations/v2_schema.sql
```

### 2 — Backend FastAPI

```bash
cd next-supabase-saas-kit-lite

# Installer les dépendances
pip install -r backend/requirements.txt

# Initialiser la DB + seed données de démo
python backend/migrate_and_seed.py

# Lancer l'API
uvicorn backend.main:app --reload --port 8000
```

API disponible sur `http://localhost:8000/docs`

### 3 — Frontend Next.js

```bash
cd apps/web
npm install
npm run dev
```

Frontend sur `http://localhost:3000/sigmaxis`

---

## Variables d'environnement

### Backend (`backend/.env`)
```env
DATABASE_URL=postgresql://postgres:postgres@localhost:54322/postgres
DEV_MODE=true
```

### Frontend (`apps/web/.env.local`)
```env
NEXT_PUBLIC_SUPPLIER_API_URL=http://127.0.0.1:8000
NEXT_PUBLIC_SUPABASE_URL=http://localhost:54321
NEXT_PUBLIC_SUPABASE_ANON_KEY=<votre-clé-anon>
```

---

## API Reference (résumé)

| Méthode | Endpoint | Rôle min. | Description |
|---------|----------|-----------|-------------|
| GET | `/api/kpis/global` | viewer | KPIs globaux |
| GET | `/api/kpis/suppliers` | viewer | Classement fournisseurs |
| GET | `/api/kpis/abc` | viewer | Classification ABC |
| GET | `/api/predictions/suppliers/{id}` | viewer | Prédiction risque |
| POST | `/api/predictions/train` | analyst | Entraîner les modèles ML |
| GET | `/api/alerts` | viewer | Liste alertes |
| POST | `/api/alerts/generate` | analyst | Générer alertes automatiques |
| POST | `/api/actions` | analyst | Créer action corrective |
| PUT | `/api/actions/{id}/status` | analyst | Changer statut |
| GET | `/api/quality/pfmea/summary` | viewer | Résumé PFMEA + RPN |
| POST | `/api/quality/pfmea/auto-update` | analyst | Auto-update occurrence |
| POST | `/api/import/upload` | analyst | Import CSV |
| GET | `/api/engineering/timeline` | viewer | Timeline ECN |

**Documentation interactive** : `http://localhost:8000/docs`

---

## Rôles RBAC

| Rôle | Niveau | Permissions |
|------|--------|------------|
| `viewer` | 1 | Lecture KPIs, alertes, PFMEA, prédictions |
| `analyst` | 2 | + Import CSV, créer actions, entraîner ML, générer alertes |
| `admin` | 3 | + Gestion utilisateurs, suppression données |

**En développement** (`DEV_MODE=true`) : tout utilisateur sans header `X-User-ID` reçoit le rôle `analyst` automatiquement.

---

## Tests

```bash
# Test end-to-end complet (sans Supabase)
python backend/test_e2e.py

# Vérification rapide des imports
python backend/test_integration.py

# Qualité du schéma CSV
python backend/test_extended_ingestion.py
```

---

## Plateforme SIGMAXIS `/sigmaxis`

| Onglet | Description | Rôle |
|--------|-------------|------|
| 📊 KPI Dashboard | OTD, PPM, ABC, classement | viewer |
| 🛡️ Qualité | Incidents, imports | viewer |
| 🧠 Prédictions IA | Risque RandomForest + SHAP | viewer |
| 🔔 Alertes | Alertes automatiques | viewer |
| ✅ Actions | Kanban corrective actions | viewer (créer = analyst) |
| 📥 Import CSV | Upload avec quality gate | **analyst** |
| ⚡ PFMEA | RPN + plan de contrôle | viewer |
| 🔀 Ingénierie | ECN + versions design | viewer |
