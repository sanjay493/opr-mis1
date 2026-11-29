-- migrate_add_ss_ipt_actual.sql -- 2026-11-29
-- Adds special_steel_ipt_actual: monthly actuals ('000 T) for the Special
-- Steel Plants IPT requirement table that ipt_monthly does not hold. A row
-- here overrides the ipt_monthly-derived figure for that month and route.
-- schema_v2.sql has the same table. New, empty table: no data_version bump.
-- Run once on each machine's mis_reports_v2.
CREATE TABLE IF NOT EXISTS special_steel_ipt_actual (
    report_month    CHAR(7)     NOT NULL,
    item            VARCHAR(64) NOT NULL,
    from_plant_code VARCHAR(8)  NOT NULL,
    to_plant_code   VARCHAR(8)  NOT NULL,
    actual_kt       DOUBLE      NOT NULL,
    -- repo.special_steel.get_ss_ipt_actuals, save_ss_ipt_actuals
    PRIMARY KEY (report_month, item, from_plant_code, to_plant_code),
    CONSTRAINT fk_ss_ipt_act_month FOREIGN KEY (report_month) REFERENCES cal_month (report_month),
    CONSTRAINT fk_ss_ipt_act_from  FOREIGN KEY (from_plant_code) REFERENCES plant (plant_code),
    CONSTRAINT fk_ss_ipt_act_to    FOREIGN KEY (to_plant_code) REFERENCES plant (plant_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
