-- migrate_capacity_type.sql -- 2026-12-03
-- Adds item_capacity.capacity_type: 'operating' (rated capacity: CU%, page 4,
-- Parliament, Production Loss; every existing entry) or 'installed' (design
-- capacity: ABP Production Projection's Installed column, ABP Mills and
-- Mills Performance). The unique key gains the type, so a plant/item/month can
-- hold one figure of each. Seeds installed entries:
--   * every mill item's entries (mills hold both types; same figures),
--   * Finished Steel's entries (copied from operating, to be reviewed),
--   * Hot Metal / Crude Steel / Saleable Steel per plant from 2000-04, the
--     figures abp_projection_config.json held (that file is removed).
-- Applied to mis_reports_v2. schema_v2.sql has the same column and key.
-- Run once on each machine's mis_reports_v2, after
-- migrate_seed_capacity_history_and_mills.sql.

ALTER TABLE item_capacity
  ADD COLUMN capacity_type ENUM('operating','installed') NOT NULL DEFAULT 'operating' AFTER item_id,
  DROP INDEX uq_item_capacity,
  ADD UNIQUE KEY uq_item_capacity (plant_code, item_id, capacity_type, effective_month);

UPDATE data_version SET n = n + 1;

-- mills and Finished Steel: an installed copy of each operating entry
INSERT INTO item_capacity (plant_code, item_id, capacity_type, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (
  SELECT ic.plant_code, ic.item_id, 'installed' AS capacity_type, ic.effective_month, ic.annual_capacity,
         ic.reason, 'migration' AS created_by, NOW(6) AS created_at
  FROM item_capacity ic JOIN item i ON i.item_id = ic.item_id
  WHERE ic.capacity_type = 'operating'
    AND i.item_name NOT IN ('Hot Metal', 'Total Crude Steel', 'Saleable Steel', 'Total Sinter')
) AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;

-- Hot Metal / Crude Steel / Saleable Steel installed capacity (was abp_projection_config.json)
INSERT INTO item_capacity (plant_code, item_id, capacity_type, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSP' AS plant_code, item_id, 'installed' AS capacity_type, '2000-04' AS effective_month, 7220 AS annual_capacity, 'Installed capacity, from abp_projection_config.json' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Hot Metal') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, capacity_type, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'DSP' AS plant_code, item_id, 'installed' AS capacity_type, '2000-04' AS effective_month, 2450 AS annual_capacity, 'Installed capacity, from abp_projection_config.json' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Hot Metal') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, capacity_type, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'RSP' AS plant_code, item_id, 'installed' AS capacity_type, '2000-04' AS effective_month, 4500 AS annual_capacity, 'Installed capacity, from abp_projection_config.json' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Hot Metal') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, capacity_type, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSL' AS plant_code, item_id, 'installed' AS capacity_type, '2000-04' AS effective_month, 5200 AS annual_capacity, 'Installed capacity, from abp_projection_config.json' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Hot Metal') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, capacity_type, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'ISP' AS plant_code, item_id, 'installed' AS capacity_type, '2000-04' AS effective_month, 2700 AS annual_capacity, 'Installed capacity, from abp_projection_config.json' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Hot Metal') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, capacity_type, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'VISL' AS plant_code, item_id, 'installed' AS capacity_type, '2000-04' AS effective_month, 216 AS annual_capacity, 'Installed capacity, from abp_projection_config.json' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Hot Metal') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, capacity_type, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSP' AS plant_code, item_id, 'installed' AS capacity_type, '2000-04' AS effective_month, 6800 AS annual_capacity, 'Installed capacity, from abp_projection_config.json' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Total Crude Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, capacity_type, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'DSP' AS plant_code, item_id, 'installed' AS capacity_type, '2000-04' AS effective_month, 2200 AS annual_capacity, 'Installed capacity, from abp_projection_config.json' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Total Crude Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, capacity_type, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'RSP' AS plant_code, item_id, 'installed' AS capacity_type, '2000-04' AS effective_month, 3800 AS annual_capacity, 'Installed capacity, from abp_projection_config.json' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Total Crude Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, capacity_type, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSL' AS plant_code, item_id, 'installed' AS capacity_type, '2000-04' AS effective_month, 4610 AS annual_capacity, 'Installed capacity, from abp_projection_config.json' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Total Crude Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, capacity_type, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'ISP' AS plant_code, item_id, 'installed' AS capacity_type, '2000-04' AS effective_month, 2500 AS annual_capacity, 'Installed capacity, from abp_projection_config.json' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Total Crude Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, capacity_type, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'ASP' AS plant_code, item_id, 'installed' AS capacity_type, '2000-04' AS effective_month, 234 AS annual_capacity, 'Installed capacity, from abp_projection_config.json' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Total Crude Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, capacity_type, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'SSP' AS plant_code, item_id, 'installed' AS capacity_type, '2000-04' AS effective_month, 180 AS annual_capacity, 'Installed capacity, from abp_projection_config.json' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Total Crude Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, capacity_type, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'VISL' AS plant_code, item_id, 'installed' AS capacity_type, '2000-04' AS effective_month, 118 AS annual_capacity, 'Installed capacity, from abp_projection_config.json' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Total Crude Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, capacity_type, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSP' AS plant_code, item_id, 'installed' AS capacity_type, '2000-04' AS effective_month, 6360 AS annual_capacity, 'Installed capacity, from abp_projection_config.json' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Saleable Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, capacity_type, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'DSP' AS plant_code, item_id, 'installed' AS capacity_type, '2000-04' AS effective_month, 2120 AS annual_capacity, 'Installed capacity, from abp_projection_config.json' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Saleable Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, capacity_type, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'RSP' AS plant_code, item_id, 'installed' AS capacity_type, '2000-04' AS effective_month, 4306 AS annual_capacity, 'Installed capacity, from abp_projection_config.json' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Saleable Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, capacity_type, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSL' AS plant_code, item_id, 'installed' AS capacity_type, '2000-04' AS effective_month, 4180 AS annual_capacity, 'Installed capacity, from abp_projection_config.json' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Saleable Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, capacity_type, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'ISP' AS plant_code, item_id, 'installed' AS capacity_type, '2000-04' AS effective_month, 2390 AS annual_capacity, 'Installed capacity, from abp_projection_config.json' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Saleable Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, capacity_type, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'ASP' AS plant_code, item_id, 'installed' AS capacity_type, '2000-04' AS effective_month, 184 AS annual_capacity, 'Installed capacity, from abp_projection_config.json' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Saleable Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, capacity_type, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'SSP' AS plant_code, item_id, 'installed' AS capacity_type, '2000-04' AS effective_month, 340 AS annual_capacity, 'Installed capacity, from abp_projection_config.json' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Saleable Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, capacity_type, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'VISL' AS plant_code, item_id, 'installed' AS capacity_type, '2000-04' AS effective_month, 98 AS annual_capacity, 'Installed capacity, from abp_projection_config.json' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Saleable Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
