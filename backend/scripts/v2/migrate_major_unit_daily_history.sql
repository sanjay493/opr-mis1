-- migrate_major_unit_daily_history.sql -- 2026-12-05
-- Adds major_unit_daily_history: the Daily records replaced by a newer one, so a
-- report for an earlier month shows the Daily best as it stood then.
-- schema_v2.sql has the same table. Run once on mis_reports_v2.
CREATE TABLE major_unit_daily_history (
    plant_code      VARCHAR(8)   NOT NULL,
    unit_id         SMALLINT     NOT NULL,
    record_date     VARCHAR(10)  NOT NULL,
    unit_of_measure VARCHAR(16)  NULL,
    value           DOUBLE       NULL,
    remarks         TEXT         NULL,
    updated_by      VARCHAR(190) NULL,
    archived_at     DATETIME(6)  NULL,
    PRIMARY KEY (plant_code, unit_id, record_date),
    CONSTRAINT fk_major_unit_hist_plant FOREIGN KEY (plant_code) REFERENCES plant (plant_code),
    CONSTRAINT fk_major_unit_hist_unit  FOREIGN KEY (plant_code, unit_id) REFERENCES plant_unit (plant_code, unit_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

