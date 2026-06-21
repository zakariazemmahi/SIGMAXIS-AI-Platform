# 📚 SIGMAXIS AI Platform — Documentation Technique

> **Version** : 5.0.0  
> **Date** : Juin 2026  
> **Projet** : ENSAM Casablanca — Gestion Intelligente des Performances Fournisseurs

---

## Table des matières

1. [Vue d'ensemble](#1-vue-densemble)
2. [Architecture technique](#2-architecture-technique)
3. [Modèle de données](#3-modèle-de-données)
4. [Moteur IA & Prédictions](#4-moteur-ia--prédictions)
5. [API Reference complète](#5-api-reference-complète)
6. [Interface utilisateur](#6-interface-utilisateur)
7. [Système RBAC](#7-système-rbac)
8. [Import de données (CSV)](#8-import-de-données-csv)
9. [Reporting & Export](#9-reporting--export)
10. [Guide de déploiement](#10-guide-de-déploiement)

---

## 1. Vue d'ensemble

### 1.1 Contexte

Dans le domaine industriel, la gestion des performances fournisseurs est un enjeu critique. Les entreprises font face à des défis quotidiens :

- **Retards de livraison** impactant la production
- **Défauts qualité** générant des coûts de non-conformité
- **Manque de visibilité** sur les risques fournisseurs
- **Réactivité insuffisante** face aux dérives

**SIGMAXIS** répond à ces enjeux en combinant :
- Un cockpit KPI temps réel
- Des algorithmes de machine learning prédictifs
- Un système d'alertes automatiques
- Un workflow d'actions correctives

### 1.2 Périmètre fonctionnel

| Module | Statut | Description |
|--------|--------|-------------|
| KPI Dashboard | ✅ Implémenté | OTD, PPM, ABC, Score de risque |
| Prédictions IA | ✅ Implémenté | RandomForest + XGBoost + SHAP |
| Alertes | ✅ Implémenté | Génération automatique sur seuils |
| Actions correctives | ✅ Implémenté | Kanban workflow complet |
| PFMEA | ✅ Implémenté | RPN auto-calculé |
| Import CSV | ✅ Implémenté | Data Quality Gate + LLM-assisted |
| Ingénierie (ECN) | ✅ Implémenté | Timeline changements techniques |
| Multi-workspace | ✅ Implémenté | Isolation par projet/usine |
| Export PDF/Excel | ✅ Implémenté | Rapports automatisés |

---

## 2. Architecture technique

### 2.1 Stack technologique

```
┌─────────────────────────────────────────────────────────┐
│                    FRONTEND (Next.js 15)                │
│  React 18 · TypeScript · Tailwind CSS · Recharts       │
│  Supabase Auth · SWR (data fetching)                   │
└─────────────────────┬───────────────────────────────────┘
                      │ HTTP / REST API
                      │ (CORS activé, localhost:8000)
┌─────────────────────▼───────────────────────────────────┐
│                   BACKEND (FastAPI)                     │
│  Python 3.11 · SQLAlchemy ORM · Pydantic v2            │
│  Uvicorn ASGI server · 112+ endpoints REST             │
└────────┬──────────────────────────────┬─────────────────┘
         │                              │
┌────────▼──────────┐     ┌────────────▼──────────────────┐
│   PostgreSQL       │     │      Moteur IA / ML           │
│   (Supabase)       │     │  scikit-learn · XGBoost       │
│   Port 54322       │     │  SHAP · pandas · numpy        │
│   10 tables        │     │  Groq LLM (ingestion)         │
└───────────────────┘     └───────────────────────────────┘
```

### 2.2 Organisation du code backend

```
backend/
├── main.py                 # Application FastAPI, configuration CORS, inclusion routers
├── database.py             # Session SQLAlchemy, get_db(), init_db()
├── models.py               # Modèles V1 (Supplier, Order, Account)
├── models_v2.py            # Modèles V2 (10 entités complètes)
├── mon_analyse.py          # Moteur d'analyse statistique
├── kpi_expression_parser.py # Parser d'expressions KPI dynamiques
├── auth/
│   └── rbac.py             # Système RBAC (viewer/analyst/admin)
├── services/
│   ├── kpi_engine.py       # Calculs KPI (OTD, PPM, ABC, Score)
│   ├── alert_service.py    # Génération alertes automatiques
│   ├── prediction_service.py # Orchestration modèles ML
│   ├── engineering_service.py # Gestion ECN
│   └── pfmea_service.py    # Analyse PFMEA + RPN
├── ml/
│   ├── delay_predictor.py  # Modèle RandomForest retards
│   ├── quality_predictor.py # Modèle XGBoost défauts
│   └── explainer.py        # SHAP explicabilité
├── routes/
│   ├── kpi_routes.py       # /api/kpis/*
│   ├── prediction_routes.py # /api/predictions/*
│   ├── alert_routes.py     # /api/alerts/*
│   ├── action_routes.py    # /api/actions/*
│   ├── engineering_routes.py # /api/engineering/*
│   ├── quality_routes.py   # /api/quality/*
│   └── ingestion_routes.py # /api/ingest/*
├── workspace_routes.py     # Gestion multi-workspace
├── upload_routes.py        # Upload CSV
├── reporting_routes.py     # Export PDF/Excel
├── admin_routes.py         # Administration
└── migrations/
    ├── v2_schema.sql       # Schéma DB complet
    ├── 001_create_users_workspaces.sql
    └── 002_seed_data.sql
```

### 2.3 Organisation du code frontend

```
apps/web/
├── app/
│   ├── sigmaxis/           # Page principale SIGMAXIS
│   │   └── page.tsx        # 8 onglets (KPI, Qualité, IA, Alertes, Actions, Import, PFMEA, ECN)
│   ├── (auth)/             # Pages d'authentification
│   └── layout.tsx          # Layout principal
├── components/
│   ├── dashboard/
│   │   ├── KpiCards.tsx    # Cartes KPI (OTD, PPM, Score, ABC)
│   │   ├── SupplierRanking.tsx # Classement fournisseurs
│   │   ├── TrendsChart.tsx # Graphiques de tendances
│   │   ├── AbcClassification.tsx # Analyse ABC
│   │   └── RiskMatrix.tsx  # Matrice de risques
│   ├── quality/
│   │   ├── DataQualityPanel.tsx  # Rapport qualité données
│   │   ├── PfmeaTable.tsx        # Tableau PFMEA
│   │   └── ControlPlan.tsx       # Plan de contrôle
│   ├── alerts/
│   │   └── AlertPanel.tsx  # Gestion des alertes
│   ├── actions/
│   │   └── KanbanBoard.tsx # Tableau Kanban actions
│   └── predictions/
│       ├── PredictionPanel.tsx # Vue prédictions
│       ├── ShapExplainer.tsx   # Graphique SHAP
│       └── Timeline.tsx        # Timeline prédictive
└── lib/
    └── auth/
        └── useCurrentUser.tsx  # Hook RBAC React
```

---

## 3. Modèle de données

### 3.1 Schéma entité-relation

```
suppliers          orders                quality_incidents
─────────          ──────                ────────────────
id (UUID) ◄────── supplier_id           id (UUID)
name               id (UUID)             supplier_id (FK)
email              date_promised         reference
phone              date_delivered        incident_type
quality_rating     defects               severity
delivery_rating    quantity              date_detected
notes              amount                description
created_at         order_reference       status
                   notes                 context (JSON)
                   created_at

kpi_definitions    kpi_values            alerts
───────────────    ──────────            ──────
id (UUID)          id (UUID)             id (UUID)
workspace_id       kpi_id (FK)           supplier_id (FK)
name               supplier_id (FK)      alert_type
expression         value                 severity
unit               period                message
thresholds (JSON)  calculated_at         status
                                         created_at

corrective_actions pfmea_entries         engineering_changes
──────────────────  ─────────────         ──────────────────
id (UUID)           id (UUID)             id (UUID)
supplier_id (FK)    supplier_id (FK)      reference
action_type         component             ecn_number
description         failure_mode          design_version
responsible         severity (S)          effective_date
due_date            occurrence (O)        change_type
status              detection (D)         description
priority            rpn (S×O×D)           impact_level
created_at          updated_at            status
```

### 3.2 Description des tables principales

#### `suppliers`
Référentiel principal des fournisseurs.

| Colonne | Type | Description |
|---------|------|-------------|
| `id` | UUID | Identifiant unique |
| `name` | VARCHAR | Nom du fournisseur |
| `email` | VARCHAR | Contact email |
| `quality_rating` | INTEGER (1-10) | Note qualité |
| `delivery_rating` | INTEGER (1-10) | Note livraison |
| `created_at` | TIMESTAMP | Date d'ajout |

#### `orders`
Historique des commandes et livraisons.

| Colonne | Type | Description |
|---------|------|-------------|
| `date_promised` | DATE | Date de livraison promise |
| `date_delivered` | DATE | Date de livraison réelle |
| `defects` | FLOAT | Taux de défaut (0.0 à 1.0) |
| `quantity` | INTEGER | Quantité commandée |
| `amount` | FLOAT | Montant de la commande |

#### `kpi_definitions`
Définitions des KPIs configurables par workspace.

| Colonne | Type | Description |
|---------|------|-------------|
| `name` | VARCHAR | Nom du KPI (ex: "OTD") |
| `expression` | TEXT | Formule de calcul dynamique |
| `unit` | VARCHAR | Unité (%, jours, ppm...) |
| `thresholds` | JSONB | Seuils vert/orange/rouge |

---

## 4. Moteur IA & Prédictions

### 4.1 Architecture du moteur IA

Le moteur IA de SIGMAXIS est composé de trois couches :

```
┌─────────────────────────────────────────┐
│          Couche d'Orchestration          │
│       prediction_service.py             │
│  (sélection modèle, préparation data)   │
└────────────┬──────────────┬─────────────┘
             │              │
┌────────────▼──────┐  ┌────▼────────────────┐
│  Prédiction Retard│  │  Prédiction Défauts  │
│  delay_predictor  │  │  quality_predictor   │
│  RandomForest     │  │  XGBoost             │
└────────────┬──────┘  └────┬────────────────┘
             │              │
┌────────────▼──────────────▼─────────────┐
│              Explicabilité SHAP          │
│              explainer.py               │
│  (top features, waterfall charts)       │
└─────────────────────────────────────────┘
```

### 4.2 Modèle de prédiction des retards

**Algorithme** : RandomForestClassifier (scikit-learn)

**Features utilisées** :
- `delivery_rating` : note historique de livraison
- `quality_rating` : note historique de qualité
- `avg_delay_days` : retard moyen sur les 3 dernières commandes
- `defect_trend` : tendance du taux de défaut
- `order_count` : nombre de commandes (maturité de la relation)
- `avg_defect_rate` : taux de défaut moyen

**Output** :
- `delay_probability` : probabilité de retard (0.0 à 1.0)
- `risk_level` : faible / modéré / élevé / critique
- `shap_values` : contribution de chaque feature

### 4.3 Modèle de prédiction des défauts

**Algorithme** : XGBoostClassifier

**Features utilisées** :
- `quality_rating` : note qualité historique
- `defect_trend` : tendance sur 3 périodes
- `incident_count` : nombre d'incidents qualité
- `pfmea_rpn_avg` : RPN moyen des analyses PFMEA
- `ecn_count` : nombre de changements techniques récents

**Output** :
- `defect_probability` : probabilité de défaut qualité
- `predicted_ppm` : PPM prédit pour la prochaine période

### 4.4 Méthodes de prédiction statistique (backup)

En complément des modèles ML, trois méthodes statistiques sont disponibles :

| Méthode | Description | Usage |
|---------|-------------|-------|
| Moyenne glissante | Fenêtre de N périodes | Tendance court terme |
| Régression linéaire | Trend sur l'historique | Projection moyen terme |
| Lissage exponentiel | Poids décroissants | Sensible aux derniers événements |

### 4.5 Explicabilité SHAP

SIGMAXIS utilise **SHAP (SHapley Additive exPlanations)** pour rendre les prédictions explicables :

```python
# Exemple de sortie SHAP pour un fournisseur
{
  "supplier": "Fournisseur B",
  "risk_score": 0.78,
  "shap_explanations": [
    {"feature": "defect_trend", "impact": +0.32, "direction": "↑ risque"},
    {"feature": "delivery_rating", "impact": -0.18, "direction": "↓ risque"},
    {"feature": "avg_delay_days", "impact": +0.24, "direction": "↑ risque"}
  ]
}
```

### 4.6 Calcul des KPIs

#### OTD (On-Time Delivery)
```
OTD = (Commandes livrées à temps / Total commandes) × 100
Seuil vert : OTD ≥ 95%
Seuil orange : 85% ≤ OTD < 95%
Seuil rouge : OTD < 85%
```

#### PPM (Parts Per Million)
```
PPM = (Nombre de défauts / Quantité totale livrée) × 1,000,000
Seuil vert : PPM ≤ 500
Seuil orange : 500 < PPM ≤ 2,000
Seuil rouge : PPM > 2,000
```

#### Score de Risque Composite
```
Score = w1 × (1 - OTD/100) + w2 × (PPM/PPM_max) + w3 × delay_probability
w1 = 0.35, w2 = 0.35, w3 = 0.30
Score ∈ [0, 1] → 0 = excellent, 1 = critique
```

#### Classification ABC (Pareto)
```
Classe A : Top 20% des fournisseurs par valeur d'achats → priorité maximale
Classe B : 30% suivants → surveillance régulière
Classe C : 50% restants → surveillance périodique
```

---

## 5. API Reference complète

### 5.1 Authentification

En mode développement (`DEV_MODE=true`) :
- Aucune authentification requise
- Rôle `analyst` accordé par défaut

En production :
```http
X-User-ID: <uuid-utilisateur>
X-Workspace-ID: <uuid-workspace>
```

### 5.2 Endpoints KPIs

#### `GET /api/kpis/global`
Retourne les KPIs consolidés de tous les fournisseurs.

**Réponse** :
```json
{
  "otd_global": 87.3,
  "ppm_global": 1250,
  "risk_score_avg": 0.42,
  "suppliers_count": 15,
  "alerts_count": 3,
  "timestamp": "2026-06-21T14:00:00"
}
```

#### `GET /api/kpis/suppliers`
Classement des fournisseurs par performance.

**Paramètres** :
- `workspace_id` (optionnel) : filtrer par workspace
- `limit` (optionnel, défaut=10) : nombre de résultats

**Réponse** :
```json
{
  "suppliers": [
    {
      "id": "uuid",
      "name": "Fournisseur C",
      "otd": 99.2,
      "ppm": 120,
      "risk_score": 0.08,
      "rank": 1,
      "abc_class": "A"
    }
  ],
  "total": 15
}
```

#### `GET /api/kpis/abc`
Classification ABC Pareto des fournisseurs.

### 5.3 Endpoints Prédictions

#### `GET /api/predictions/suppliers/{supplier_id}`
Prédiction de risque pour un fournisseur.

**Réponse** :
```json
{
  "supplier_id": "uuid",
  "delay_probability": 0.73,
  "defect_probability": 0.45,
  "risk_level": "élevé",
  "predicted_otd_next": 78.5,
  "shap_values": [...],
  "confidence": 0.82
}
```

#### `POST /api/predictions/train`
Entraîner les modèles ML sur les données actuelles.

**Corps** :
```json
{
  "workspace_id": "uuid",
  "retrain_all": true
}
```

### 5.4 Endpoints Alertes

#### `GET /api/alerts`
Liste des alertes actives.

**Réponse** :
```json
{
  "alerts": [
    {
      "id": "uuid",
      "supplier_name": "Fournisseur B",
      "alert_type": "quality_drift",
      "severity": "critical",
      "message": "Dérive qualité détectée : PPM en hausse de 340% sur 30 jours",
      "status": "active",
      "created_at": "2026-06-20T08:30:00"
    }
  ],
  "total": 5,
  "critical": 2
}
```

#### `POST /api/alerts/generate`
Générer automatiquement les alertes basées sur les seuils configurés.

### 5.5 Endpoints Actions correctives

#### `POST /api/actions`
Créer une action corrective.

**Corps** :
```json
{
  "supplier_id": "uuid",
  "action_type": "quality_improvement",
  "description": "Audit qualité sur site",
  "responsible": "Jean Martin",
  "due_date": "2026-07-15",
  "priority": "high"
}
```

#### `PUT /api/actions/{id}/status`
Mettre à jour le statut d'une action.

**Corps** :
```json
{
  "status": "in_progress",
  "comment": "Audit planifié pour le 10 juillet"
}
```

### 5.6 Endpoints PFMEA

#### `GET /api/quality/pfmea/summary`
Résumé des analyses PFMEA avec RPN.

**Réponse** :
```json
{
  "pfmea_entries": [
    {
      "component": "Axe de transmission",
      "failure_mode": "Rupture par fatigue",
      "severity": 8,
      "occurrence": 3,
      "detection": 4,
      "rpn": 96,
      "recommended_action": "Contrôle NDT systématique"
    }
  ],
  "high_risk_count": 5,
  "avg_rpn": 78
}
```

#### `POST /api/quality/pfmea/auto-update`
Mise à jour automatique de l'occurrence basée sur les données réelles d'incidents.

### 5.7 Endpoints Import CSV

#### `POST /api/import/upload`
Importer un fichier CSV de données fournisseurs.

**Paramètres** :
- `file` : fichier CSV (multipart/form-data)
- `workspace_id` : workspace cible
- `separator` : `,` ou `;` (défaut : auto-détecté)
- `use_llm` : activer le mapping LLM (défaut : false)

**Réponse** :
```json
{
  "status": "success",
  "rows_imported": 156,
  "rows_rejected": 3,
  "quality_report": {
    "duplicates": 2,
    "missing_values": 1,
    "out_of_range": 0
  },
  "import_id": "uuid"
}
```

---

## 6. Interface utilisateur

### 6.1 Page principale SIGMAXIS (`/sigmaxis`)

La page principale est organisée en **8 onglets** :

| Onglet | Icône | Description | Rôle requis |
|--------|-------|-------------|-------------|
| KPI Dashboard | 📊 | Vue globale KPIs, classement, ABC | viewer |
| Qualité | 🛡️ | Incidents, rapports qualité | viewer |
| Prédictions IA | 🧠 | Risques RandomForest + SHAP | viewer |
| Alertes | 🔔 | Alertes automatiques actives | viewer |
| Actions | ✅ | Kanban actions correctives | viewer / analyst |
| Import CSV | 📥 | Upload avec quality gate | **analyst** |
| PFMEA | ⚡ | RPN + plan de contrôle | viewer |
| Ingénierie | 🔀 | ECN + timeline changements | viewer |

### 6.2 KPI Dashboard

Le dashboard affiche :
- **4 cartes KPI** : OTD global, PPM global, Score de risque moyen, Nombre d'alertes
- **Classement fournisseurs** : tableau trié par score de risque avec badges de classe ABC
- **Graphique de tendances** : évolution OTD et PPM sur 12 mois
- **Matrice de risques** : positionnement 2D (retard vs qualité)

### 6.3 Module Prédictions IA

- **Vue fournisseur** : sélection d'un fournisseur → probabilité de retard + défauts
- **Graphique SHAP** : waterfall chart des facteurs contributifs
- **Timeline prédictive** : projection des KPIs sur les prochaines semaines

---

## 7. Système RBAC

### 7.1 Définition des rôles

```python
ROLES = {
    "viewer": 1,    # Lecture seule
    "analyst": 2,   # Lecture + écriture opérationnelle
    "admin": 3      # Accès complet + administration
}
```

### 7.2 Permissions par fonctionnalité

| Fonctionnalité | viewer | analyst | admin |
|----------------|--------|---------|-------|
| Voir les KPIs | ✅ | ✅ | ✅ |
| Voir les prédictions | ✅ | ✅ | ✅ |
| Voir les alertes | ✅ | ✅ | ✅ |
| Voir les PFMEA | ✅ | ✅ | ✅ |
| Créer des actions | ❌ | ✅ | ✅ |
| Modifier des actions | ❌ | ✅ | ✅ |
| Importer des CSV | ❌ | ✅ | ✅ |
| Générer des alertes | ❌ | ✅ | ✅ |
| Entraîner les modèles ML | ❌ | ✅ | ✅ |
| Modifier PFMEA | ❌ | ✅ | ✅ |
| Gérer les utilisateurs | ❌ | ❌ | ✅ |
| Supprimer des données | ❌ | ❌ | ✅ |
| Configurer les workspaces | ❌ | ❌ | ✅ |

### 7.3 Implémentation

```python
# auth/rbac.py
def require_role(min_role: str):
    """Décorateur de vérification de rôle"""
    def dependency(x_user_id: str = Header(None)):
        if DEV_MODE and not x_user_id:
            return "analyst"  # Mode dev : rôle par défaut
        user_role = get_user_role(x_user_id)
        if ROLES[user_role] < ROLES[min_role]:
            raise HTTPException(403, "Permissions insuffisantes")
        return user_role
    return dependency
```

---

## 8. Import de données (CSV)

### 8.1 Format CSV attendu

**Colonnes obligatoires** :

| Colonne | Type | Exemple |
|---------|------|---------|
| `supplier` | Texte | "Fournisseur ABC" |
| `date_promised` | Date (YYYY-MM-DD) | "2026-01-15" |
| `date_delivered` | Date (YYYY-MM-DD) | "2026-01-17" |
| `quantity` | Entier | 500 |
| `defects` | Flottant (0.0-1.0) | 0.02 |

**Colonnes optionnelles** :

| Colonne | Type | Description |
|---------|------|-------------|
| `reference` | Texte | Référence composant |
| `amount` | Flottant | Montant commande (€) |
| `order_ref` | Texte | Référence commande |
| `context` | Texte | Contexte (cause retard...) |

### 8.2 Data Quality Gate

Le système vérifie automatiquement :

| Contrôle | Description | Action |
|----------|-------------|--------|
| **Doublons** | Même supplier + date_promised + reference | Rejet ou mise à jour |
| **Valeurs manquantes** | Colonnes obligatoires vides | Rejet de la ligne |
| **Dates incohérentes** | date_delivered < date_promised | Signalement |
| **Hors bornes** | defects > 1.0, quantité négative | Rejet |
| **Fournisseur inconnu** | Nom non présent dans la DB | Création auto ou rejet |

### 8.3 Ingestion LLM-assistée

Avec `use_llm=true` et une clé GROQ configurée, le système utilise un LLM (Groq / Llama) pour :
- **Mapper automatiquement** les colonnes CSV (même si les noms diffèrent)
- **Normaliser les noms** de fournisseurs
- **Détecter les anomalies** complexes
- **Générer un rapport qualité** en langage naturel

---

## 9. Reporting & Export

### 9.1 Export PDF

```bash
GET /api/reporting/pdf/{supplier_id}
GET /api/reporting/pdf/global
```

Contenu du rapport PDF :
- Page de titre avec logo
- Synthèse des KPIs
- Graphiques de performance
- Liste des alertes actives
- Actions correctives en cours
- Tableau PFMEA (si applicable)

### 9.2 Export Excel

```bash
GET /api/reporting/excel/{supplier_id}
GET /api/reporting/excel/global
```

Feuilles Excel générées :
- `KPIs_Globaux` : synthèse des indicateurs
- `Fournisseurs` : liste détaillée avec classement
- `Commandes` : historique des livraisons
- `Alertes` : liste des alertes
- `Actions` : suivi des actions correctives

---

## 10. Guide de déploiement

### 10.1 Environnement de développement

Voir le fichier [README.md](../README.md) pour les instructions complètes.

### 10.2 Prérequis production

| Composant | Recommandation |
|-----------|---------------|
| Serveur | Linux (Ubuntu 22.04+) |
| RAM | 4 GB minimum |
| CPU | 2 vCPUs minimum |
| Stockage | 20 GB minimum |
| Python | 3.11+ |
| Node.js | 18 LTS+ |

### 10.3 Variables d'environnement production

```env
# Backend
DATABASE_URL=postgresql://user:password@db.supabase.co:5432/postgres
DEV_MODE=false
GROQ_API_KEY=gsk_xxx

# Frontend
NEXT_PUBLIC_SUPABASE_URL=https://xxx.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=eyJxxx
SUPABASE_SERVICE_ROLE_KEY=eyJxxx
NEXT_PUBLIC_SUPPLIER_API_URL=https://api.votre-domaine.com
```

### 10.4 Lancement en production

```bash
# Backend avec Gunicorn
pip install gunicorn
gunicorn backend.main:app -w 4 -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000

# Frontend
cd apps/web
pnpm build
pnpm start
```

### 10.5 Surveillance

- **Health check** : `GET /health` — vérifie la connexion DB
- **Logs** : les logs FastAPI affichent toutes les requêtes
- **Swagger UI** : `http://api-url/docs` — documentation interactive

---

*Documentation générée pour SIGMAXIS v5.0.0 — Juin 2026*  
*ENSAM Casablanca — Projet IA de Gestion des Performances Fournisseurs*
