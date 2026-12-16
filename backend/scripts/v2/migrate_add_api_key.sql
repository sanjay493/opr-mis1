-- migrate_add_api_key.sql -- 2026-12-15
-- Adds api_key: keys that outside systems send (X-API-Key header) to read
-- /api/plant-month-data. Only the SHA-256 hex of each key is stored.
-- Applied to mis_reports_v2. schema_v2.sql has the same table. New, empty
-- table only: no data changes, so no data_version bump. Run once on each
-- machine's mis_reports_v2.
CREATE TABLE IF NOT EXISTS api_key (
    key_id     INT          NOT NULL AUTO_INCREMENT,
    name       VARCHAR(190) NOT NULL,
    key_prefix CHAR(8)      NOT NULL,
    key_hash   CHAR(64)     NOT NULL,
    created_by VARCHAR(190) NULL,
    created_at DATETIME(6)  NOT NULL,
    PRIMARY KEY (key_id),
    -- repo.ops.api_key_exists
    UNIQUE KEY uq_api_key_hash (key_hash)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
