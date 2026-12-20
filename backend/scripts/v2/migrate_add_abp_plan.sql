-- migrate_add_abp_plan.sql -- 2026-12-19
-- Adds abp_plan_version: the versions of each plant's ABP plan (/reports/abp?tab=abp-plan).
-- Applied to mis_reports_v2. schema_v2.sql has the same table. Run once, then
-- scripts/v2/seed_abp_plan_2027.py for the starting 2027-28 versions.
CREATE TABLE abp_plan_version (
    id           INT          NOT NULL AUTO_INCREMENT,
    plant_code   VARCHAR(8)   NOT NULL,
    fy           CHAR(7)      NOT NULL,
    name         VARCHAR(60)  NOT NULL,
    note         VARCHAR(500) NULL,
    inputs       JSON         NOT NULL,
    is_selected  TINYINT(1)   NOT NULL DEFAULT 0,
    created_by   VARCHAR(255) NULL,
    created_at   DATETIME(6)  NOT NULL,
    updated_by   VARCHAR(255) NULL,
    updated_at   DATETIME(6)  NOT NULL,
    -- 1 for the selected version, else NULL: at most one per plant and FY
    selected_key TINYINT(1)   AS (IF(is_selected = 1, 1, NULL)) STORED,
    PRIMARY KEY (id),
    -- repo.misc.create_abp_plan, abp_plan_rows
    UNIQUE KEY uq_abp_plan_name (plant_code, fy, name),
    UNIQUE KEY uq_abp_plan_selected (plant_code, fy, selected_key),
    -- repo.misc.abp_plan_rows, abp_plan_fys
    KEY idx_abp_plan_fy (fy),
    CONSTRAINT fk_abp_plan_plant FOREIGN KEY (plant_code) REFERENCES plant (plant_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
