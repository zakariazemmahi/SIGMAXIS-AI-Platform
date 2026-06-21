# SIGMAXIS AI Platform — Architecture Documentation

## Overview

The SIGMAXIS AI Platform is a supplier performance management system combining predictive AI, KPI dashboards, and quality loop management. It helps industrial companies predict and prevent supply chain risks through data-driven insights.

## System Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                      FRONTEND (Next.js 15)                      │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐          │
│  │Dashboard │ │Workspace │ │  Admin   │ │   Auth   │          │
│  │  Views   │ │  Views   │ │  Panel   │ │  Pages   │          │
│  └────┬─────┘ └────┬─────┘ └────┬─────┘ └────┬─────┘          │
│       └─────────────┴────────────┴─────────────┘               │
│                         │ HTTP/REST                             │
└─────────────────────────┼───────────────────────────────────────┘
                          │
┌─────────────────────────┼───────────────────────────────────────┐
│                   BACKEND (FastAPI)                              │
│                          │                                       │
│  ┌───────────────────────┴────────────────────────────────┐     │
│  │                    API ROUTES                           │     │
│  │  main.py │ workspace_routes │ admin_routes │ v2 routes  │     │
│  └────┬──────────────────┬──────────────┬─────────────────┘     │
│       │                  │              │                        │
│  ┌────┴──────┐  ┌────────┴──────┐  ┌───┴──────────────┐        │
│  │ Services  │  │   ML Engine   │  │  Data Quality    │        │
│  │ KPI Engine│  │ RF / XGBoost  │  │  Gate + PFMEA    │        │
│  │ Alerts    │  │ SHAP Explain  │  │  Import Logs     │        │
│  └────┬──────┘  └────────┬──────┘  └───┬──────────────┘        │
│       └─────────────────┬┴─────────────┘                        │
│                         │                                        │
│  ┌──────────────────────┴────────────────────────────────┐      │
│  │              SQLAlchemy ORM Layer                      │      │
│  │  models.py │ workspace_models.py │ models_v2.py       │      │
│  └──────────────────────┬────────────────────────────────┘      │
└─────────────────────────┼───────────────────────────────────────┘
                          │
┌─────────────────────────┼───────────────────────────────────────┐
│              PostgreSQL (Supabase)                               │
│  ┌──────────┐ ┌───────────────┐ ┌──────────────┐               │
│  │suppliers │ │delivery_      │ │defect_       │               │
│  │orders    │ │records        │ │incidents     │               │
│  │accounts  │ │components     │ │import_logs   │               │
│  │workspaces│ │design_versions│ │kpi_defs      │               │
│  │user_roles│ │alerts         │ │corrective_   │               │
│  │audit_logs│ │pfmea_records  │ │actions       │               │
│  └──────────┘ └───────────────┘ └──────────────┘               │
└─────────────────────────────────────────────────────────────────┘
```

## Tech Stack

| Layer | Technology | Version |
|-------|-----------|---------|
| Frontend Framework | Next.js (App Router) | 15.5.4 |
| UI Library | React | 19.1.1 |
| Styling | TailwindCSS | 4.1.14 |
| Charts | Recharts | 2.15.3 |
| UI Components | Shadcn UI (@kit/ui) | — |
| Backend Framework | FastAPI | 0.115.5 |
| ORM | SQLAlchemy | 2.0.36 |
| Database | PostgreSQL (Supabase) | 15+ |
| Auth | Supabase Auth + JWT | — |
| ML Classification | scikit-learn (RF) + XGBoost | 1.5.2 / 2.1.3 |
| ML Explainability | SHAP | 0.46.0 |
| Data Processing | pandas + numpy | 2.2.3 / 2.1.3 |
| LLM Integration | Ollama (local) | — |

## Database Schema (19 Tables)

### Original Tables (preserved)
- **suppliers** — Supplier master data with ratings
- **orders** — Legacy delivery orders (backward compat)
- **accounts** — User accounts
- **workspaces** — Workspace containers for analysis
- **workspace_datasets** — Uploaded CSV data (JSON storage)
- **custom_kpis** — Per-workspace custom KPI definitions
- **model_selections** — ML model preferences per workspace
- **user_roles** — Role assignments (viewer/analyst/admin)
- **admin_audit_logs** — Admin action audit trail

### v2 Extended Tables (new)
- **components** — Part/reference catalogue
- **design_versions** — ECN-driven revision history per component
- **delivery_records** — Planned vs actual delivery with cause context
- **defect_incidents** — Quality events with severity, PPM, root cause
- **import_logs** — CSV import audit trail with quality reports
- **kpi_definitions** — Global configurable KPI catalogue
- **alerts** — Threshold breach and prediction risk alerts
- **corrective_actions** — CAPA workflow (open→assigned→review→closed)
- **corrective_action_history** — Immutable audit log per action
- **pfmea_records** — Process FMEA with auto-updated RPN scores

## Role-Based Access Control

| Permission | Viewer | Analyst | Admin |
|-----------|--------|---------|-------|
| View dashboards | ✅ | ✅ | ✅ |
| View predictions | ✅ | ✅ | ✅ |
| Import data | ❌ | ✅ | ✅ |
| Create corrective actions | ❌ | ✅ | ✅ |
| Define custom KPIs | ❌ | ❌ | ✅ |
| Manage suppliers | ❌ | ❌ | ✅ |
| Manage users/roles | ❌ | ❌ | ✅ |
| View audit logs | ❌ | ❌ | ✅ |

## Module Architecture

### Backend Modules
```
backend/
├── main.py                     # FastAPI entrypoint, all routers
├── database.py                 # SQLAlchemy engine, session, init
├── models.py                   # Core models (Supplier, Order, Account)
├── models_v2.py                # Extended models (10 new tables)
├── workspace_models.py         # Workspace system models
├── admin_models.py             # RBAC models (3 roles)
├── mon_analyse.py              # Legacy analytics engine
├── kpi_expression_parser.py    # AST-based formula evaluator
├── llm_ingestion.py            # Ollama-powered CSV column mapping
├── routes/                     # v2 API routes
│   ├── ingestion_routes.py     # CSV import with quality gate
│   ├── kpi_routes.py           # KPI computation endpoints
│   ├── prediction_routes.py    # ML prediction endpoints
│   ├── quality_routes.py       # Data quality + PFMEA
│   ├── alert_routes.py         # Alert CRUD
│   ├── action_routes.py        # Corrective action CRUD
│   └── engineering_routes.py   # Design version management
├── services/                   # Business logic layer
│   ├── data_quality_service.py # Data Quality Gate
│   ├── kpi_engine.py           # KPI computation engine
│   ├── prediction_service.py   # ML model training + inference
│   ├── alert_service.py        # Alert generation
│   ├── pfmea_service.py        # PFMEA auto-update
│   └── engineering_service.py  # Design version management
└── ml/                         # Machine learning module
    ├── feature_engineering.py  # Feature extraction
    ├── delay_predictor.py      # Delivery delay model (RF/XGBoost)
    ├── quality_predictor.py    # Quality defect model (RF/XGBoost)
    ├── explainer.py            # SHAP explainability
    ├── model_store.py          # Model persistence (filesystem)
    └── trained_models/         # Serialized model files (.joblib)
```

### ML Pipeline

```
CSV Data → Feature Engineering → Model Training → Prediction → SHAP Explanation
                                       ↓
                                 Model Store
                              (trained_models/)
```

**Prediction Models:**
1. **Delivery Delay Predictor** — Binary classification: will this order be late?
   - Algorithm: Random Forest + XGBoost ensemble
   - Features: historical OTD, lead time variance, supplier PPM, order qty, season
2. **Quality Defect Predictor** — Binary classification: will there be a defect?
   - Algorithm: Random Forest + XGBoost ensemble
   - Features: historical PPM, cause distribution, design version, component category

**Explainability:** Top 3 contributing factors per prediction via SHAP values.

### Data Flow

```
CSV Upload → Data Quality Gate → Import Log → Delivery Records / Defect Incidents
                   ↓                                      ↓
          Quality Report                         KPI Engine → Alerts
                                                      ↓
                                              ML Predictions → SHAP
                                                      ↓
                                              Corrective Actions → PFMEA Update
```

## API Endpoint Map

| Group | Prefix | Key Endpoints |
|-------|--------|--------------|
| Core | `/api/` | dashboard/data, predictions, suppliers |
| Workspaces | `/api/workspaces/` | CRUD, upload, dashboard, KPIs |
| Admin | `/api/admin/` | users, roles, audit-log, stats |
| Ingestion | `/api/import/` | upload, validate, logs |
| KPIs | `/api/kpis/` | compute, definitions, configure |
| Predictions | `/api/predict/` | delay, quality, explain |
| Quality | `/api/quality/` | report, pfmea, control-plan |
| Alerts | `/api/alerts/` | list, read, dismiss, configure |
| Actions | `/api/actions/` | CRUD, history, assign, close |
| Engineering | `/api/engineering/` | components, versions, timeline |

## Security Architecture

1. **Authentication**: Supabase Auth (bcrypt passwords, JWT tokens, MFA)
2. **Authorization**: Server-side role check on every protected endpoint
3. **Audit Trail**: All imports, KPI changes, and admin actions logged
4. **CORS**: Configured for frontend origin only
5. **Input Validation**: Pydantic models on all request bodies
6. **Formula Safety**: AST-based parser (no eval/exec) for custom KPIs
