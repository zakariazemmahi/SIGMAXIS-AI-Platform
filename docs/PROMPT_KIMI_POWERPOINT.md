# 🎯 Prompt Kimi AI — Présentation PowerPoint SIGMAXIS

## Prompt à copier-coller dans Kimi AI (https://kimi.ai)

---

```
Crée une présentation PowerPoint professionnelle et visuellement impressionnante pour le projet académique SIGMAXIS.

## Contexte du projet
- **Nom** : SIGMAXIS AI Platform
- **Établissement** : ENSAM Casablanca (École Nationale Supérieure des Arts et Métiers)
- **Contexte** : Projet de fin d'études — Développement d'une plateforme IA de gestion des performances fournisseurs
- **Stack technique** : FastAPI (Python) · PostgreSQL (Supabase) · Next.js 15 · RandomForest/XGBoost · SHAP · Recharts

## Structure de la présentation (15-18 diapositives)

### Diapositive 1 — Page de titre
- Titre : "SIGMAXIS AI Platform"
- Sous-titre : "Plateforme Intelligente de Gestion des Performances Fournisseurs"
- Logo et branding professionnel
- Noms des membres de l'équipe
- Date : Juin 2026 — ENSAM Casablanca
- Design : fond sombre avec accent bleu électrique / violet

### Diapositive 2 — Sommaire
- Plan de présentation visuel avec icônes
- 6 grandes sections : Contexte → Problématique → Solution → Architecture → Démo → Bilan

### Diapositive 3 — Contexte & Enjeux
- Le défi de la gestion fournisseurs dans l'industrie
- Statistiques clés : 67% des retards impactent la production, coût moyen d'un défaut qualité : 5-15× son coût de prévention
- Visuel : schéma chaîne d'approvisionnement

### Diapositive 4 — Problématique
- 3 problèmes majeurs identifiés :
  1. Manque de visibilité temps réel sur les KPIs fournisseurs
  2. Absence de prédiction anticipée des risques (retards & défauts)
  3. Réactivité insuffisante face aux dérives qualité
- Visuel : icônes problèmes avec couleurs rouge/orange

### Diapositive 5 — Notre Solution : SIGMAXIS
- Vue d'ensemble de la plateforme
- 4 piliers : KPIs · IA Prédictive · Alertes Automatiques · Actions Correctives
- Schéma circulaire des fonctionnalités
- Résultats attendus : +15% OTD, -40% PPM, détection précoce des dérives

### Diapositive 6 — Architecture Technique
- Schéma d'architecture 3 tiers :
  → Frontend Next.js 15 (React, TypeScript, Recharts)
  → Backend FastAPI Python (112 routes REST, RBAC)
  → Base de données PostgreSQL via Supabase (10 tables, migrations)
- Flèches et connexions visuelles entre les composants
- Logos des technologies utilisées

### Diapositive 7 — Moteur IA & Machine Learning
- Deux modèles ML :
  1. RandomForest → Prédiction de retards (probabilité par fournisseur)
  2. XGBoost → Prédiction des défauts qualité (PPM prédit)
- Explicabilité SHAP : "Pourquoi ce fournisseur est-il à risque ?"
- Graphique de features importance
- Métriques : précision, recall, F1-score

### Diapositive 8 — Fonctionnalités Clés (1/2)
- 📊 KPI Dashboard : OTD, PPM, Score de risque, Classification ABC
- 🤖 Prédictions IA : RandomForest + XGBoost + SHAP
- 🔔 Alertes automatiques : détection dérives qualité
- Screenshots ou mockups de l'interface

### Diapositive 9 — Fonctionnalités Clés (2/2)
- ✅ Actions correctives : Kanban workflow
- ⚡ PFMEA intelligent : RPN auto-calculé
- 📥 Import CSV avec Data Quality Gate (LLM-assisted)
- 🔀 Engineering Change Notices (ECN) : timeline
- Screenshots de l'interface

### Diapositive 10 — Démonstration Live
- Capture d'écran du dashboard principal SIGMAXIS
- Capture de la vue Prédictions IA avec graphique SHAP
- Capture du tableau PFMEA
- Titre : "Application disponible sur : http://localhost:3000/sigmaxis"

### Diapositive 11 — Modèle de Données
- Schéma simplifié des 10 tables principales
- Relations entre entités (ERD simplifié)
- Données gérées : fournisseurs, commandes, KPIs, incidents, alertes, actions, PFMEA, ECN

### Diapositive 12 — Système RBAC (Sécurité)
- 3 rôles : Viewer (lecture) → Analyst (opérationnel) → Admin (complet)
- Tableau des permissions par rôle
- Authentification Supabase (JWT)

### Diapositive 13 — Tests & Qualité
- Tests end-to-end (test_e2e.py)
- Tests unitaires par module
- Couverture des endpoints API
- Data Quality Gate : contrôles automatiques sur les imports

### Diapositive 14 — Résultats & KPIs Projet
- Métriques techniques :
  → 112 endpoints REST documentés (Swagger)
  → 10 modèles de données
  → 8 modules fonctionnels
  → 3 algorithmes ML intégrés
- Tableau comparatif avant/après SIGMAXIS

### Diapositive 15 — Difficultés & Solutions
- Challenges rencontrés :
  1. Intégration SHAP avec le frontend React
  2. Gestion du multi-workspace avec isolation des données
  3. Performance des prédictions ML en temps réel
- Solutions apportées pour chaque challenge

### Diapositive 16 — Perspectives & Évolutions
- Intégration ERP (SAP, Oracle)
- Connecteur SharePoint / Power BI
- Application mobile React Native
- Notifications temps réel (WebSockets)
- Tableau de bord géographique (carte fournisseurs)

### Diapositive 17 — Conclusion
- Récapitulatif des objectifs atteints
- Valeur ajoutée pour l'industrie
- Remerciements (encadrant, ENSAM)
- QR Code vers l'application ou le dépôt

### Diapositive 18 — Questions & Réponses
- Titre : "Merci pour votre attention"
- Contact de l'équipe
- Visuel : logo SIGMAXIS + ENSAM

## Style & Design

**Palette de couleurs** :
- Fond principal : #0F1629 (bleu nuit profond)
- Accent primaire : #3B82F6 (bleu électrique)
- Accent secondaire : #8B5CF6 (violet)
- Texte principal : #FFFFFF
- Texte secondaire : #94A3B8
- Succès / vert : #10B981
- Danger / rouge : #EF4444

**Typography** :
- Titres : Inter Bold ou Poppins Bold
- Corps : Inter Regular
- Données/codes : JetBrains Mono

**Style visuel** :
- Design moderne et épuré (dark mode)
- Effets glassmorphism pour les cartes
- Graphiques avec dégradés bleu/violet
- Icônes Emoji pour les sections
- Animations subtiles entre les diapositives
- Logos technologies en pied de page (FastAPI, Next.js, Python, Supabase)

**Dimensions** : Format 16:9 (1920×1080)

Génère une présentation qui démontre la maîtrise technique du projet et impressionne le jury académique. Le ton doit être professionnel mais accessible.
```

---

## 💡 Conseils pour utiliser ce prompt avec Kimi AI

1. **Accédez à Kimi AI** : https://kimi.ai (compte gratuit)
2. **Copiez le prompt** ci-dessus en entier
3. **Collez-le dans la conversation** Kimi AI
4. **Demandez ensuite** : "Génère le fichier PowerPoint en format .pptx"
5. **Personnalisez** en ajoutant vos captures d'écran réelles de l'application

## 🔧 Alternatives si Kimi n'est pas disponible

| Outil | URL | Notes |
|-------|-----|-------|
| **Gamma AI** | gamma.app | Excellent pour présentations auto |
| **Beautiful.ai** | beautiful.ai | Templates premium |
| **Tome AI** | tome.app | Narration visuelle |
| **Canva AI** | canva.com | Templates PowerPoint |
| **ChatGPT + code-interpreter** | chat.openai.com | Génère le .pptx via python-pptx |

## 📋 Éléments à inclure manuellement

Après génération, ajoutez :
- [ ] Captures d'écran réelles de votre application
- [ ] Noms complets des membres de l'équipe
- [ ] Nom de l'encadrant
- [ ] Métriques réelles (nombre de fournisseurs testés, accuracy des modèles ML, etc.)
- [ ] Logo ENSAM (disponible sur le site de l'école)
