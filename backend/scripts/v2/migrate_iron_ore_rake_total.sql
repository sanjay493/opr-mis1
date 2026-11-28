-- migrate_iron_ore_rake_total.sql -- 2026-11-28
-- iron_ore_rake keeps total rakes only: lump_rakes + fines_rakes become one
-- column `rakes` (= their sum, so every stored total and every page figure
-- stays the same). schema_v2.sql has the same table. Applied to
-- mis_reports_v2. Run once, after migrate_iron_ore_rake_monthly.sql.
ALTER TABLE iron_ore_rake ADD COLUMN rakes DOUBLE NOT NULL DEFAULT 0 AFTER dest;
UPDATE iron_ore_rake SET rakes = lump_rakes + fines_rakes;
ALTER TABLE iron_ore_rake DROP COLUMN lump_rakes, DROP COLUMN fines_rakes, ALTER COLUMN rakes DROP DEFAULT;
UPDATE data_version SET n = n + 1;
