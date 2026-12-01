-- migrate_rake_despatch_month.sql -- 2026-12-02
-- Replaces rake_despatch_position (21 raw page-1 metrics per plant: empties,
-- made over, under loading, forecasts ...) with rake_despatch_month: per plant
-- and commodity, the month's rakes (CUMM.) and plan rakes/day. Copies the
-- figures that carry over (plan_avg_day, cumm, cumm_dmt, slag/coke/sinter
-- plan_avg_day and cumm), then drops the old table. schema_v2.sql has the same
-- table. Run once, after a backup. Applied to mis_reports_v2.

CREATE TABLE rake_despatch_month (
    report_month CHAR(7)     NOT NULL,
    plant_code   VARCHAR(8)  NOT NULL,
    commodity    VARCHAR(16) NOT NULL,
    plan_per_day DOUBLE      NULL,
    rakes        INT         NULL,
    PRIMARY KEY (report_month, plant_code, commodity),
    CONSTRAINT fk_rake_desp_mon_month FOREIGN KEY (report_month) REFERENCES cal_month (report_month),
    CONSTRAINT fk_rake_desp_mon_plant FOREIGN KEY (plant_code) REFERENCES plant (plant_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

INSERT INTO rake_despatch_month (report_month, plant_code, commodity, plan_per_day, rakes)
SELECT report_month, plant_code, c.commodity,
       MAX(CASE WHEN metric = c.plan_metric THEN value END),
       ROUND(MAX(CASE WHEN metric = c.cumm_metric THEN value END))
FROM rake_despatch_position
JOIN (SELECT 'IRON_STEEL' AS commodity, 'plan_avg_day' AS plan_metric, 'cumm' AS cumm_metric
      UNION ALL SELECT 'IRON_STEEL_DMT', '-', 'cumm_dmt'
      UNION ALL SELECT 'SLAG', 'slag_plan_avg_day', 'slag_cumm'
      UNION ALL SELECT 'COKE', 'coke_plan_avg_day', 'coke_cumm'
      UNION ALL SELECT 'SINTER', 'sinter_plan_avg_day', 'sinter_cumm') AS c
  ON metric IN (c.plan_metric, c.cumm_metric)
GROUP BY report_month, plant_code, c.commodity;

DROP TABLE rake_despatch_position;

UPDATE data_version SET n = n + 1;
