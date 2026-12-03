-- migrate_add_worklog_job_skip.sql -- 2026-12-03
-- Adds worklog_job_skip: jobs guessed from the Daily Work Log that the user
-- marked "not required" for a month (To-Do page, Likely This Month tab).
-- Applied to mis_reports_v2. schema_v2.sql has the same table. New, empty
-- table only: no data changes, so no data_version bump. Run once on each
-- machine's mis_reports_v2.
CREATE TABLE IF NOT EXISTS worklog_job_skip (
    report_month CHAR(7)     NOT NULL,
    job_key      CHAR(64)    NOT NULL,
    job_label    TEXT        NOT NULL,
    created_at   DATETIME(6) NOT NULL,
    PRIMARY KEY (report_month, job_key),
    CONSTRAINT fk_worklog_job_skip_month FOREIGN KEY (report_month) REFERENCES cal_month (report_month)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
