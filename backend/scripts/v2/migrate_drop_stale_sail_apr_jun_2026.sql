-- migrate_drop_stale_sail_apr_jun_2026.sql -- 2026-12-17
-- Removes the stored SAIL-level Total Crude Steel / Saleable Steel actuals for
-- 2026-04..2026-06. They were rounded figures from an early upload and had
-- drifted 20-30 '000 T below the live sum of the 8 plants (e.g. Apr crude
-- steel 1594 vs 1615.3). Reports that prefer a stored SAIL row over the plant
-- sum (page7_13.py, page_production_trend.py) showed the stale figure; with
-- the rows gone they use the live sum, as get_sail_production_actual does.
-- Only the actual is removed: the SAIL plan values, the Hot Metal rows (0.3
-- apart) and the Pig Iron rows (SAIL figure is deliberately above the plant
-- sum) are left alone. Same effect as repo.production.delete('actual', ...).
-- Run once on each machine's mis_reports_v2; re-running does nothing.
UPDATE data_version SET n = n + 1;

DELETE pm FROM production_monthly pm JOIN item i ON i.item_id = pm.item_id
WHERE pm.plant_code = 'SAIL' AND pm.report_month IN ('2026-04', '2026-05', '2026-06')
  AND i.item_name IN ('Total Crude Steel', 'Saleable Steel')
  AND pm.has_actual = 1 AND pm.has_abp = 0 AND pm.has_mou = 0;

UPDATE production_monthly pm JOIN item i ON i.item_id = pm.item_id
SET pm.actual = NULL, pm.has_actual = 0
WHERE pm.plant_code = 'SAIL' AND pm.report_month IN ('2026-04', '2026-05', '2026-06')
  AND i.item_name IN ('Total Crude Steel', 'Saleable Steel')
  AND pm.has_actual = 1;
