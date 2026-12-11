-- migrate_add_rail_prod_despatch_monthly.sql -- 2026-12-11
-- Adds rail_prod_despatch_monthly: Rail Production & Dispatch (page 18.5)
-- entered month by month; the report sums an FY's months. FYs with no
-- monthly rows still show their rail_prod_despatch FY figure. schema_v2.sql
-- has the same table. New table only: no existing data changes.
CREATE TABLE IF NOT EXISTS rail_prod_despatch_monthly (
    report_month CHAR(7)     NOT NULL,
    metric       VARCHAR(32) NOT NULL,
    value        DOUBLE      NULL,
    note         VARCHAR(64) NULL,
    updated_at   DATETIME    NOT NULL,
    updated_by   VARCHAR(64) NULL,
    PRIMARY KEY (report_month, metric),
    CONSTRAINT fk_rail_prod_despatch_month FOREIGN KEY (report_month) REFERENCES cal_month (report_month)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
