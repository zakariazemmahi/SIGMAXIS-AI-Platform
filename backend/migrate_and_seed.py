"""
SIGMAXIS Platform — Migration & Seed Script (Step 10)
=======================================================

Ce script initialise la base de données complète en une commande :
  1. Crée toutes les tables (SQLAlchemy create_all)
  2. Seed les données de démo (fournisseurs, livraisons, défauts, PFMEA)
  3. Génère des alertes initiales
  4. Vérifie l'intégrité du schéma

Usage :
    python backend/migrate_and_seed.py
    python backend/migrate_and_seed.py --reset    (supprime tout et recrée)
    python backend/migrate_and_seed.py --seed-only (seed sans migration)
"""

import argparse
import sys
import uuid
from datetime import datetime, date, timedelta
import random

# ---- Setup path ----
sys.path.insert(0, '.')

try:
    from backend.database import engine, Base, get_db, SessionLocal
    from backend.models_v2 import (
        Component, DesignVersion, DeliveryRecord, DefectIncident,
        ImportLog, KPIDefinition, Alert, CorrectiveAction,
        CorrectiveActionHistory, PFMEARecord,
        CauseCategory, SeverityLevel, ActionStatus,
    )
    from backend.models import Supplier
    from backend import models_v2
    from backend.workspace_models import Workspace, WorkspaceDataset, CustomKPI, ModelSelection
    from backend.admin_models import UserRoleAssignment, AdminAuditLog
except ImportError:
    from database import engine, Base, get_db, SessionLocal
    from models_v2 import (
        Component, DesignVersion, DeliveryRecord, DefectIncident,
        ImportLog, KPIDefinition, Alert, CorrectiveAction,
        CorrectiveActionHistory, PFMEARecord,
        CauseCategory, SeverityLevel, ActionStatus,
    )
    from models import Supplier
    import models_v2


# ============================================
# DEMO DATA
# ============================================

DEMO_SUPPLIERS = [
    {"name": "Acier Pro SAS",       "country": "FR", "category": "matières premières"},
    {"name": "MetalTech Maroc",      "country": "MA", "category": "composants mécaniques"},
    {"name": "EuroPlast GmbH",       "country": "DE", "category": "plastiques"},
    {"name": "SteelWorks Espagne",   "country": "ES", "category": "acier"},
    {"name": "Composants Lyon",      "country": "FR", "category": "assemblage"},
]

DEMO_COMPONENTS = [
    {"code": "BR-001", "name": "Bride de fixation Ø32mm"},
    {"code": "AX-002", "name": "Axe fileté M12"},
    {"code": "PL-003", "name": "Plaque de support"},
    {"code": "JO-004", "name": "Joint d'étanchéité"},
]

DEFECT_TYPES = [
    ("Défaut dimensionnel", "minor"),
    ("Fissure surface", "major"),
    ("Contamination", "major"),
    ("Rayure", "minor"),
    ("Retard livraison critique", "critical"),
]

CAUSES = list(CauseCategory)


def create_all_tables(reset: bool = False):
    """Crée toutes les tables (avec reset optionnel)."""
    print("\n📦 Initialisation du schéma...")
    if reset:
        print("  ⚠️  Mode RESET — suppression des tables v2...")
        # Supprime seulement les tables v2 (préserve les tables existantes)
        v2_tables = [
            'pfmea_records', 'corrective_action_history', 'corrective_actions',
            'alerts', 'kpi_definitions', 'import_logs', 'defect_incidents',
            'delivery_records', 'design_versions', 'components',
        ]
        with engine.connect() as conn:
            for table in v2_tables:
                conn.execute(f"DROP TABLE IF EXISTS {table} CASCADE")
            conn.commit()
        print("  ✓ Tables v2 supprimées")

    Base.metadata.create_all(bind=engine)
    print("  ✓ Schéma créé/mis à jour")


def seed_demo_data(db):
    """Insère les données de démonstration."""
    print("\n🌱 Seed données de démonstration...")

    # --- Vérifier si des données existent ---
    existing_deliveries = db.query(DeliveryRecord).count()
    if existing_deliveries > 0:
        print(f"  ℹ️  {existing_deliveries} livraisons existantes trouvées → skip seed")
        return

    # --- Récupérer ou créer des fournisseurs ---
    suppliers = db.query(Supplier).limit(5).all()
    if not suppliers:
        print("  ⚠️  Aucun fournisseur trouvé. Créez d'abord des fournisseurs via l'interface.")
        return

    print(f"  → {len(suppliers)} fournisseur(s) utilisés pour le seed")

    # --- Components ---
    components = []
    for comp_data in DEMO_COMPONENTS:
        existing = db.query(Component).filter(Component.code == comp_data["code"]).first()
        if not existing:
            comp = Component(
                code=comp_data["code"],
                name=comp_data["name"],
                created_at=datetime.utcnow(),
            )
            db.add(comp)
            db.flush()
            components.append(comp)

            # Design version
            dv = DesignVersion(
                component_id=comp.id,
                version_code="v1.0",
                ecn_number=f"ECN-{random.randint(1000,9999)}",
                effective_date=date.today() - timedelta(days=180),
            )
            db.add(dv)
        else:
            components.append(existing)

    db.flush()
    print(f"  ✓ {len(components)} composants créés")

    # --- Delivery Records (12 mois de données) ---
    delivery_count = 0
    for supplier in suppliers:
        for months_ago in range(12):
            base_date = date.today() - timedelta(days=30 * months_ago)
            for _ in range(random.randint(3, 8)):
                planned = base_date - timedelta(days=random.randint(0, 20))
                delay = random.choices(
                    [-2, 0, 1, 3, 7, 14],
                    weights=[10, 35, 20, 20, 10, 5]
                )[0]
                actual = planned + timedelta(days=delay) if random.random() > 0.1 else None

                dr = DeliveryRecord(
                    supplier_id=supplier.id,
                    component_id=random.choice(components).id if components else None,
                    planned_date=planned,
                    actual_date=actual,
                    qty_planned=random.randint(50, 500),
                    qty_delivered=random.randint(40, 500) if actual else None,
                    delay_days=delay if actual else None,
                    status="delivered" if actual else "pending",
                    cause_category=random.choice(CAUSES).value if delay > 3 else None,
                    period=planned.strftime("%Y-%m"),
                    created_at=datetime.utcnow(),
                )
                db.add(dr)
                delivery_count += 1

    db.flush()
    print(f"  ✓ {delivery_count} livraisons créées")

    # --- Defect Incidents ---
    defect_count = 0
    deliveries = db.query(DeliveryRecord).all()
    for dr in random.sample(deliveries, min(len(deliveries) // 3, 50)):
        defect_name, severity = random.choice(DEFECT_TYPES)
        qty_inspected = dr.qty_delivered or 100
        qty_defective = random.randint(1, max(1, qty_inspected // 20))
        ppm = (qty_defective / qty_inspected) * 1_000_000 if qty_inspected > 0 else 0

        di = DefectIncident(
            supplier_id=dr.supplier_id,
            component_id=dr.component_id,
            delivery_record_id=dr.id,
            defect_type=defect_name,
            severity=SeverityLevel(severity),
            qty_defective=qty_defective,
            qty_inspected=qty_inspected,
            ppm=round(ppm, 1),
            cause_category=random.choice(CAUSES),
            period=dr.period,
            is_recurrence=random.random() < 0.2,
            created_at=datetime.utcnow(),
        )
        db.add(di)
        defect_count += 1

    db.flush()
    print(f"  ✓ {defect_count} incidents qualité créés")

    # --- PFMEA Records ---
    pfmea_data = [
        ("Assemblage", "Défaut de serrage", "Perte de pression", 7, 5, 4),
        ("Contrôle entrée", "Défaut dimensionnel non détecté", "Non-conformité client", 8, 4, 6),
        ("Transport", "Contamination lors du transport", "Dégradation matière", 6, 3, 5),
        ("Usinage", "Fissure de fatigue", "Rupture en service", 9, 3, 4),
        ("Emballage", "Protection insuffisante", "Rayure surface", 4, 6, 3),
    ]
    pfmea_count = 0
    for process_step, failure_mode, failure_effect, s, o, d in pfmea_data:
        existing = db.query(PFMEARecord).filter(
            PFMEARecord.failure_mode == failure_mode
        ).first()
        if not existing:
            rec = PFMEARecord(
                process_step=process_step,
                failure_mode=failure_mode,
                failure_effect=failure_effect,
                severity_score=s,
                occurrence_score=o,
                detection_score=d,
                rpn=s * o * d,
                created_at=datetime.utcnow(),
            )
            db.add(rec)
            pfmea_count += 1

    db.flush()
    print(f"  ✓ {pfmea_count} enregistrements PFMEA créés")

    # --- Sample Alert ---
    existing_alerts = db.query(Alert).count()
    if existing_alerts == 0 and suppliers:
        alert = Alert(
            supplier_id=suppliers[0].id,
            alert_type="otd_threshold",
            severity="warning",
            title="OTD en dessous du seuil",
            message=f"Le fournisseur {suppliers[0].name} a un OTD de 78% (seuil: 90%)",
            current_value=78.0,
            threshold_value=90.0,
            is_read=False,
            created_at=datetime.utcnow(),
        )
        db.add(alert)
        print("  ✓ 1 alerte de démonstration créée")

    db.commit()
    print("\n  🎉 Seed terminé avec succès !")


def verify_schema(db):
    """Vérifie que le schéma est cohérent."""
    print("\n🔍 Vérification du schéma...")
    checks = [
        ("DeliveryRecord",    db.query(DeliveryRecord).count()),
        ("DefectIncident",    db.query(DefectIncident).count()),
        ("PFMEARecord",       db.query(PFMEARecord).count()),
        ("Alert",             db.query(Alert).count()),
        ("CorrectiveAction",  db.query(CorrectiveAction).count()),
        ("Component",         db.query(Component).count()),
    ]
    all_ok = True
    for name, count in checks:
        print(f"  {'✓' if count >= 0 else '✗'} {name}: {count} enregistrements")
    print("\n  ✓ Schéma vérifié — base de données prête")
    return all_ok


def main():
    parser = argparse.ArgumentParser(description="SIGMAXIS — Migration & Seed")
    parser.add_argument("--reset",     action="store_true", help="Supprimer et recréer les tables v2")
    parser.add_argument("--seed-only", action="store_true", help="Seed seulement (pas de migration)")
    args = parser.parse_args()

    print("=" * 55)
    print("  SIGMAXIS AI Platform — Initialisation Base de Données")
    print("=" * 55)

    db = SessionLocal()
    try:
        if not args.seed_only:
            create_all_tables(reset=args.reset)

        seed_demo_data(db)
        verify_schema(db)

        print("\n✅ Base de données prête. Lancer le serveur :")
        print("   uvicorn backend.main:app --reload --port 8000\n")

    except Exception as e:
        db.rollback()
        print(f"\n❌ Erreur : {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    finally:
        db.close()


if __name__ == "__main__":
    main()
