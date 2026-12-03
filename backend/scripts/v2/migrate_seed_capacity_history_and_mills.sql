-- Seeds item_capacity with (1) the Hot Metal / Crude Steel / Saleable Steel
-- capacities the Parliament Annexure-II page held in parl_annexures_history.json
-- (FY 2012-13 to 2025-26, one entry from April of each FY whose figure changed;
-- a fractional figure is the workbook's FY average and is kept as is) and
-- (2) each mill's installed capacity, until now hard-coded in abp_mills.py /
-- mills_performance.py (BSP RSM 850->500, BSP PM 1300->1000, DSP SM 150->0 from
-- 2026-04). A multi-item mill's capacity sits on its first item.
-- Re-runnable: an existing (plant, item, month) entry gets the value below.
-- Apply: mysql -h 127.0.0.1 -P 3307 -u <user> -p mis_reports_v2 < this file

UPDATE data_version SET n = n + 1;

INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'ASP' AS plant_code, item_id, '2012-04' AS effective_month, 234.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2012-13' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Total Crude Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'ASP' AS plant_code, item_id, '2012-04' AS effective_month, 184.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2012-13' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Saleable Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSL' AS plant_code, item_id, '2012-04' AS effective_month, 4585.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2012-13' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Hot Metal') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSL' AS plant_code, item_id, '2017-04' AS effective_month, 5243.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2017-18' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Hot Metal') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSL' AS plant_code, item_id, '2018-04' AS effective_month, 5000.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2018-19' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Hot Metal') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSL' AS plant_code, item_id, '2021-04' AS effective_month, 4700.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2021-22' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Hot Metal') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSL' AS plant_code, item_id, '2024-04' AS effective_month, 5200.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2024-25' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Hot Metal') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSL' AS plant_code, item_id, '2012-04' AS effective_month, 4360.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2012-13' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Total Crude Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSL' AS plant_code, item_id, '2017-04' AS effective_month, 4610.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2017-18' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Total Crude Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSL' AS plant_code, item_id, '2018-04' AS effective_month, 4600.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2018-19' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Total Crude Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSL' AS plant_code, item_id, '2024-04' AS effective_month, 4610.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2024-25' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Total Crude Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSL' AS plant_code, item_id, '2012-04' AS effective_month, 3780.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2012-13' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Saleable Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSL' AS plant_code, item_id, '2017-04' AS effective_month, 4180.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2017-18' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Saleable Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSP' AS plant_code, item_id, '2012-04' AS effective_month, 4080.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2012-13' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Hot Metal') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSP' AS plant_code, item_id, '2015-04' AS effective_month, 4700.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2015-16' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Hot Metal') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSP' AS plant_code, item_id, '2017-04' AS effective_month, 5390.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2017-18' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Hot Metal') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSP' AS plant_code, item_id, '2018-04' AS effective_month, 7300.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2018-19' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Hot Metal') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSP' AS plant_code, item_id, '2021-04' AS effective_month, 6450.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2021-22' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Hot Metal') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSP' AS plant_code, item_id, '2024-04' AS effective_month, 6769.506849 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2024-25' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Hot Metal') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSP' AS plant_code, item_id, '2025-04' AS effective_month, 6275.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2025-26' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Hot Metal') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSP' AS plant_code, item_id, '2012-04' AS effective_month, 3925.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2012-13' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Total Crude Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSP' AS plant_code, item_id, '2017-04' AS effective_month, 5500.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2017-18' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Total Crude Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSP' AS plant_code, item_id, '2018-04' AS effective_month, 6000.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2018-19' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Total Crude Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSP' AS plant_code, item_id, '2024-04' AS effective_month, 6800.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2024-25' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Total Crude Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSP' AS plant_code, item_id, '2012-04' AS effective_month, 3153.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2012-13' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Saleable Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSP' AS plant_code, item_id, '2017-04' AS effective_month, 4945.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2017-18' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Saleable Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSP' AS plant_code, item_id, '2018-04' AS effective_month, 5622.857143 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2018-19' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Saleable Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSP' AS plant_code, item_id, '2021-04' AS effective_month, 5400.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2021-22' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Saleable Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSP' AS plant_code, item_id, '2024-04' AS effective_month, 6360.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2024-25' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Saleable Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'DSP' AS plant_code, item_id, '2012-04' AS effective_month, 2088.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2012-13' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Hot Metal') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'DSP' AS plant_code, item_id, '2017-04' AS effective_month, 2400.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2017-18' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Hot Metal') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'DSP' AS plant_code, item_id, '2018-04' AS effective_month, 2450.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2018-19' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Hot Metal') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'DSP' AS plant_code, item_id, '2012-04' AS effective_month, 1802.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2012-13' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Total Crude Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'DSP' AS plant_code, item_id, '2017-04' AS effective_month, 2200.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2017-18' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Total Crude Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'DSP' AS plant_code, item_id, '2012-04' AS effective_month, 1586.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2012-13' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Saleable Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'DSP' AS plant_code, item_id, '2017-04' AS effective_month, 2120.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2017-18' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Saleable Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'ISP' AS plant_code, item_id, '2012-04' AS effective_month, 850.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2012-13' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Hot Metal') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'ISP' AS plant_code, item_id, '2015-04' AS effective_month, 2765.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2015-16' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Hot Metal') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'ISP' AS plant_code, item_id, '2017-04' AS effective_month, 2700.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2017-18' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Hot Metal') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'ISP' AS plant_code, item_id, '2012-04' AS effective_month, 500.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2012-13' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Total Crude Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'ISP' AS plant_code, item_id, '2015-04' AS effective_month, 2500.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2015-16' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Total Crude Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'ISP' AS plant_code, item_id, '2012-04' AS effective_month, 424.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2012-13' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Saleable Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'ISP' AS plant_code, item_id, '2015-04' AS effective_month, 2390.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2015-16' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Saleable Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'RSP' AS plant_code, item_id, '2012-04' AS effective_month, 2000.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2012-13' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Hot Metal') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'RSP' AS plant_code, item_id, '2015-04' AS effective_month, 4100.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2015-16' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Hot Metal') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'RSP' AS plant_code, item_id, '2017-04' AS effective_month, 3485.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2017-18' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Hot Metal') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'RSP' AS plant_code, item_id, '2018-04' AS effective_month, 4200.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2018-19' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Hot Metal') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'RSP' AS plant_code, item_id, '2021-04' AS effective_month, 4000.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2021-22' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Hot Metal') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'RSP' AS plant_code, item_id, '2024-04' AS effective_month, 3788.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2024-25' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Hot Metal') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'RSP' AS plant_code, item_id, '2012-04' AS effective_month, 1900.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2012-13' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Total Crude Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'RSP' AS plant_code, item_id, '2015-04' AS effective_month, 3707.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2015-16' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Total Crude Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'RSP' AS plant_code, item_id, '2017-04' AS effective_month, 3800.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2017-18' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Total Crude Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'RSP' AS plant_code, item_id, '2012-04' AS effective_month, 1671.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2012-13' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Saleable Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'RSP' AS plant_code, item_id, '2015-04' AS effective_month, 3536.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2015-16' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Saleable Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'RSP' AS plant_code, item_id, '2017-04' AS effective_month, 3610.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2017-18' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Saleable Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'RSP' AS plant_code, item_id, '2021-04' AS effective_month, 3520.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2021-22' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Saleable Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'SSP' AS plant_code, item_id, '2012-04' AS effective_month, 180.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2012-13' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Total Crude Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'SSP' AS plant_code, item_id, '2012-04' AS effective_month, 175.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2012-13' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Saleable Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'SSP' AS plant_code, item_id, '2015-04' AS effective_month, 340.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2015-16' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Saleable Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'VISL' AS plant_code, item_id, '2012-04' AS effective_month, 216.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2012-13' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Hot Metal') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'VISL' AS plant_code, item_id, '2021-04' AS effective_month, 0.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2021-22' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Hot Metal') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'VISL' AS plant_code, item_id, '2012-04' AS effective_month, 118.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2012-13' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Total Crude Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'VISL' AS plant_code, item_id, '2021-04' AS effective_month, 0.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2021-22' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Total Crude Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'VISL' AS plant_code, item_id, '2012-04' AS effective_month, 98.28 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2012-13' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Saleable Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'VISL' AS plant_code, item_id, '2018-04' AS effective_month, 98.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2018-19' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Saleable Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'VISL' AS plant_code, item_id, '2021-04' AS effective_month, 0.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2021-22' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Saleable Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'VISL' AS plant_code, item_id, '2025-04' AS effective_month, 98.0 AS annual_capacity, 'Parliament Annexure-II capacity, FY 2025-26' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'Saleable Steel') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSP' AS plant_code, item_id, '2000-04' AS effective_month, 550 AS annual_capacity, 'Mill WRM' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'WIRERODS') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSP' AS plant_code, item_id, '2000-04' AS effective_month, 750 AS annual_capacity, 'Mill MM' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'MM') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSP' AS plant_code, item_id, '2000-04' AS effective_month, 1300 AS annual_capacity, 'Mill PM' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'PLATEMILL') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSP' AS plant_code, item_id, '2026-04' AS effective_month, 1000 AS annual_capacity, 'Mill PM: capacity revised 1300 to 1000' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'PLATEMILL') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSP' AS plant_code, item_id, '2000-04' AS effective_month, 900 AS annual_capacity, 'Mill BRM' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'BARS&RODMILL') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSP' AS plant_code, item_id, '2000-04' AS effective_month, 850 AS annual_capacity, 'Mill RSM' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'RSM_RAIL') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSP' AS plant_code, item_id, '2026-04' AS effective_month, 500 AS annual_capacity, 'Mill RSM: capacity revised 850 to 500' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'RSM_RAIL') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSP' AS plant_code, item_id, '2000-04' AS effective_month, 1200 AS annual_capacity, 'Mill URM' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'URM_RAIL') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'DSP' AS plant_code, item_id, '2000-04' AS effective_month, 360 AS annual_capacity, 'Mill MM' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'MM') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'DSP' AS plant_code, item_id, '2000-04' AS effective_month, 150 AS annual_capacity, 'Mill SM(150)' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'SM') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'DSP' AS plant_code, item_id, '2026-04' AS effective_month, 0 AS annual_capacity, 'Mill SM(150): decommissioned' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'SM') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'DSP' AS plant_code, item_id, '2000-04' AS effective_month, 1000 AS annual_capacity, 'Mill MSM' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'MSM') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'DSP' AS plant_code, item_id, '2000-04' AS effective_month, 32 AS annual_capacity, 'Mill WAP' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'WAP') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'RSP' AS plant_code, item_id, '2000-04' AS effective_month, 2940 AS annual_capacity, 'Mill HSM-2 total HR Coils' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'HSM-2 Total HR Coil') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'RSP' AS plant_code, item_id, '2000-04' AS effective_month, 2681 AS annual_capacity, 'Mill HSM-2(Coils/Plts/shts)' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'HSM-2 HR Coil (Sale)') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'RSP' AS plant_code, item_id, '2000-04' AS effective_month, 920 AS annual_capacity, 'Mill NPM' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'NPM Plate') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'RSP' AS plant_code, item_id, '2000-04' AS effective_month, 500 AS annual_capacity, 'Mill PM' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'OPM Plate') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'RSP' AS plant_code, item_id, '2000-04' AS effective_month, 75 AS annual_capacity, 'Mill ERW' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'ERW Pipes') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'RSP' AS plant_code, item_id, '2000-04' AS effective_month, 55 AS annual_capacity, 'Mill SW' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'SW Pipes') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'RSP' AS plant_code, item_id, '2000-04' AS effective_month, 75 AS annual_capacity, 'Mill CRNO' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'CRNO Coils') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSL' AS plant_code, item_id, '2000-04' AS effective_month, 4500 AS annual_capacity, 'Mill HSM' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'HSM Total HR Coil') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSL' AS plant_code, item_id, '2000-04' AS effective_month, 1200 AS annual_capacity, 'Mill CRM-1&2' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'CR(1&2) Total Saleable') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'BSL' AS plant_code, item_id, '2000-04' AS effective_month, 1200 AS annual_capacity, 'Mill CRM-3' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'CR III Total Saleable') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'ISP' AS plant_code, item_id, '2000-04' AS effective_month, 550 AS annual_capacity, 'Mill WRM' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'WRMILL') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'ISP' AS plant_code, item_id, '2000-04' AS effective_month, 900 AS annual_capacity, 'Mill Bar Mill' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'BARMILL') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
INSERT INTO item_capacity (plant_code, item_id, effective_month, annual_capacity, reason, created_by, created_at)
SELECT * FROM (SELECT 'ISP' AS plant_code, item_id, '2000-04' AS effective_month, 850 AS annual_capacity, 'Mill USM' AS reason, 'migration' AS created_by, NOW(6) AS created_at FROM item WHERE item_name = 'USMILL') AS new
ON DUPLICATE KEY UPDATE annual_capacity = new.annual_capacity, reason = new.reason;
