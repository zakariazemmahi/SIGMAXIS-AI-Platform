-- ============================================
-- SIGMAXIS AI Platform — Schema Migration v2
-- ============================================
-- Run this migration to extend the database with
-- all tables required by the Cahier des Charges.
--
-- NOTE: SQLAlchemy's Base.metadata.create_all()
-- handles this automatically. This SQL is provided
-- for manual Supabase/PostgreSQL deployment.
-- ============================================

-- 1. Extend suppliers table
ALTER TABLE suppliers ADD COLUMN IF NOT EXISTS category VARCHAR(100);
ALTER TABLE suppliers ADD COLUMN IF NOT EXISTS contact_name VARCHAR(200);
ALTER TABLE suppliers ADD COLUMN IF NOT EXISTS contact_email VARCHAR(200);

-- 2. Components table
CREATE TABLE IF NOT EXISTS components (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    code VARCHAR(100) NOT NULL UNIQUE,
    name VARCHAR(255) NOT NULL,
    description TEXT,
    current_design_version VARCHAR(50),
    category VARCHAR(100),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_components_code ON components(code);

-- 3. Design versions (Engineering Change)
CREATE TABLE IF NOT EXISTS design_versions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    component_id UUID NOT NULL REFERENCES components(id) ON DELETE CASCADE,
    version_code VARCHAR(50) NOT NULL,
    ecn_number VARCHAR(100),
    effective_date DATE NOT NULL,
    description TEXT,
    change_type VARCHAR(50),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(component_id, version_code)
);
CREATE INDEX IF NOT EXISTS idx_design_versions_component ON design_versions(component_id);

-- 4. Delivery records
CREATE TABLE IF NOT EXISTS delivery_records (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    supplier_id UUID NOT NULL REFERENCES suppliers(id) ON DELETE CASCADE,
    component_id UUID REFERENCES components(id) ON DELETE SET NULL,
    design_version_id UUID REFERENCES design_versions(id) ON DELETE SET NULL,
    workspace_id UUID REFERENCES workspaces(id) ON DELETE SET NULL,
    order_reference VARCHAR(100),
    planned_date DATE NOT NULL,
    actual_date DATE,
    qty_planned INTEGER NOT NULL DEFAULT 1,
    qty_delivered INTEGER,
    status VARCHAR(20) DEFAULT 'pending',
    delay_days INTEGER,
    period VARCHAR(20),
    cause_category VARCHAR(50),
    cause_text TEXT,
    import_batch_id UUID,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_delivery_supplier ON delivery_records(supplier_id);
CREATE INDEX IF NOT EXISTS idx_delivery_workspace ON delivery_records(workspace_id);
CREATE INDEX IF NOT EXISTS idx_delivery_planned ON delivery_records(planned_date);

-- 5. Defect incidents
CREATE TABLE IF NOT EXISTS defect_incidents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    supplier_id UUID NOT NULL REFERENCES suppliers(id) ON DELETE CASCADE,
    component_id UUID REFERENCES components(id) ON DELETE SET NULL,
    design_version_id UUID REFERENCES design_versions(id) ON DELETE SET NULL,
    workspace_id UUID REFERENCES workspaces(id) ON DELETE SET NULL,
    delivery_record_id UUID REFERENCES delivery_records(id) ON DELETE SET NULL,
    defect_type VARCHAR(100),
    defect_code VARCHAR(50),
    severity VARCHAR(20) DEFAULT 'minor',
    qty_defective INTEGER DEFAULT 1,
    qty_inspected INTEGER,
    ppm FLOAT,
    cause_category VARCHAR(50),
    cause_text TEXT,
    detection_method VARCHAR(100),
    containment_action TEXT,
    period VARCHAR(20),
    is_recurrence BOOLEAN DEFAULT FALSE,
    import_batch_id UUID,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_defect_supplier ON defect_incidents(supplier_id);
CREATE INDEX IF NOT EXISTS idx_defect_workspace ON defect_incidents(workspace_id);

-- 6. Import logs (traceability)
CREATE TABLE IF NOT EXISTS import_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    workspace_id UUID REFERENCES workspaces(id) ON DELETE SET NULL,
    user_id UUID,
    filename VARCHAR(255) NOT NULL,
    mode VARCHAR(20) NOT NULL,
    row_count INTEGER DEFAULT 0,
    rows_inserted INTEGER DEFAULT 0,
    rows_skipped INTEGER DEFAULT 0,
    rows_with_errors INTEGER DEFAULT 0,
    anomalies_detected INTEGER DEFAULT 0,
    quality_report JSON,
    dataset_version INTEGER DEFAULT 1,
    status VARCHAR(20) DEFAULT 'completed',
    started_at TIMESTAMPTZ DEFAULT NOW(),
    completed_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS idx_import_workspace ON import_logs(workspace_id);

-- 7. KPI definitions (configurable)
CREATE TABLE IF NOT EXISTS kpi_definitions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(100) NOT NULL UNIQUE,
    display_name VARCHAR(200),
    description TEXT,
    category VARCHAR(50),
    formula_type VARCHAR(50) NOT NULL,
    formula TEXT,
    aggregation_rule VARCHAR(50),
    target_field VARCHAR(100),
    unit VARCHAR(20) DEFAULT '%',
    decimal_places INTEGER DEFAULT 2,
    threshold_warning FLOAT,
    threshold_critical FLOAT,
    is_system BOOLEAN DEFAULT FALSE,
    is_enabled BOOLEAN DEFAULT TRUE,
    created_by UUID,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 8. Alerts
CREATE TABLE IF NOT EXISTS alerts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    workspace_id UUID REFERENCES workspaces(id) ON DELETE SET NULL,
    supplier_id UUID REFERENCES suppliers(id) ON DELETE SET NULL,
    kpi_name VARCHAR(100),
    alert_type VARCHAR(50),
    severity VARCHAR(20),
    title VARCHAR(255) NOT NULL,
    message TEXT,
    current_value FLOAT,
    threshold_value FLOAT,
    is_read BOOLEAN DEFAULT FALSE,
    is_dismissed BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_alerts_workspace ON alerts(workspace_id);

-- 9. Corrective actions
CREATE TABLE IF NOT EXISTS corrective_actions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    workspace_id UUID REFERENCES workspaces(id) ON DELETE SET NULL,
    supplier_id UUID NOT NULL REFERENCES suppliers(id) ON DELETE CASCADE,
    defect_incident_id UUID REFERENCES defect_incidents(id) ON DELETE SET NULL,
    alert_id UUID REFERENCES alerts(id) ON DELETE SET NULL,
    title VARCHAR(255) NOT NULL,
    description TEXT,
    action_type VARCHAR(50),
    assigned_to VARCHAR(255),
    assigned_email VARCHAR(255),
    status VARCHAR(30) DEFAULT 'open',
    priority VARCHAR(20) DEFAULT 'medium',
    due_date DATE,
    created_by UUID,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    assigned_at TIMESTAMPTZ,
    started_at TIMESTAMPTZ,
    reviewed_at TIMESTAMPTZ,
    closed_at TIMESTAMPTZ,
    closed_by UUID,
    closure_notes TEXT
);
CREATE INDEX IF NOT EXISTS idx_actions_supplier ON corrective_actions(supplier_id);
CREATE INDEX IF NOT EXISTS idx_actions_status ON corrective_actions(status);

-- 10. Corrective action history (audit trail)
CREATE TABLE IF NOT EXISTS corrective_action_history (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    action_id UUID NOT NULL REFERENCES corrective_actions(id) ON DELETE CASCADE,
    changed_by UUID,
    field_changed VARCHAR(100),
    old_value TEXT,
    new_value TEXT,
    comment TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_action_history ON corrective_action_history(action_id);

-- 11. PFMEA records
CREATE TABLE IF NOT EXISTS pfmea_records (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    component_id UUID REFERENCES components(id) ON DELETE SET NULL,
    workspace_id UUID REFERENCES workspaces(id) ON DELETE SET NULL,
    process_step VARCHAR(255),
    failure_mode VARCHAR(255),
    failure_effect TEXT,
    severity_score INTEGER CHECK (severity_score BETWEEN 1 AND 10),
    occurrence_score INTEGER CHECK (occurrence_score BETWEEN 1 AND 10),
    detection_score INTEGER CHECK (detection_score BETWEEN 1 AND 10),
    rpn INTEGER,
    current_controls TEXT,
    recommended_action TEXT,
    auto_updated BOOLEAN DEFAULT FALSE,
    last_auto_update TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 12. Seed built-in KPI definitions
INSERT INTO kpi_definitions (name, display_name, description, category, formula_type, unit, is_system)
VALUES
    ('otd_rate', 'Taux OTD', 'On-Time Delivery rate — percentage of deliveries on time', 'delivery', 'built_in', '%', TRUE),
    ('avg_delay_days', 'Retard moyen (jours)', 'Average delay in days across all deliveries', 'delivery', 'built_in', 'jours', TRUE),
    ('max_delay_days', 'Retard max (jours)', 'Maximum delay in days', 'delivery', 'built_in', 'jours', TRUE),
    ('ppm_rate', 'PPM', 'Parts Per Million defect rate', 'quality', 'built_in', 'PPM', TRUE),
    ('incident_count', 'Nombre d''incidents', 'Total count of defect incidents per period', 'quality', 'built_in', '', TRUE),
    ('ncr_rate', 'Taux NCR', 'Non-Conformance Rate', 'quality', 'built_in', '%', TRUE),
    ('lead_time_variance', 'Écart lead time', 'Variance between real vs planned lead time', 'delivery', 'built_in', 'jours', TRUE),
    ('defect_recurrence', 'Récurrence défauts', 'Same defect + same root cause recurrence rate', 'quality', 'built_in', '%', TRUE)
ON CONFLICT (name) DO NOTHING;

-- ============================================
-- MIGRATION COMPLETE
-- ============================================
