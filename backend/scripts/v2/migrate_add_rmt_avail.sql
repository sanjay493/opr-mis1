-- migrate_add_rmt_avail.sql -- 2026-12-29
-- Adds rmt_avail_row: the typed cells of the RMT "Saleable Steel production plan
-- and availability" report (/data-entry/production-techno?tab=rmt-avail).
-- schema_v2.sql has the same table. New, empty table only: no data_version bump.
-- Run once on each machine's mis_reports_v2.
CREATE TABLE IF NOT EXISTS rmt_avail_row (
    report_month CHAR(7)      NOT NULL,
    row_key      VARCHAR(32)  NOT NULL,
    export_qty   DOUBLE       NULL,
    ps_ic        DOUBLE       NULL,
    stock        DOUBLE       NULL,
    app_typed    DOUBLE       NULL,
    op_typed     DOUBLE       NULL,
    remarks      TEXT         NULL,
    -- repo.misc.rmt_avail_manual, save_rmt_avail_manual
    PRIMARY KEY (report_month, row_key),
    CONSTRAINT fk_rmt_avail_month FOREIGN KEY (report_month) REFERENCES cal_month (report_month)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
