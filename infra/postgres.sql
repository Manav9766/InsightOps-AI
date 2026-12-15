-- Run only in the dedicated InsightOps project, as its database administrator.
-- No permissions on application data are granted to the public Data API roles.
BEGIN;
CREATE SCHEMA IF NOT EXISTS insightops;
REVOKE ALL ON SCHEMA insightops FROM PUBLIC;
CREATE TABLE IF NOT EXISTS insightops.analysis_history (
    analysis_id text PRIMARY KEY,
    dataset_id text NOT NULL,
    question text NOT NULL,
    analysis_type text NOT NULL,
    evaluation_status text NOT NULL CHECK (evaluation_status = 'passed'),
    created_at text NOT NULL,
    analysis_json text NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_analysis_history_dataset
    ON insightops.analysis_history (dataset_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_analysis_history_recent
    ON insightops.analysis_history (created_at DESC, analysis_id DESC);
CREATE TABLE IF NOT EXISTS insightops.saved_reports (
    report_id text PRIMARY KEY,
    analysis_id text NOT NULL REFERENCES insightops.analysis_history(analysis_id),
    dataset_id text NOT NULL,
    question text NOT NULL,
    title text NOT NULL,
    insight_status text NOT NULL,
    review_status text NOT NULL,
    created_at text NOT NULL,
    report_json text NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_saved_reports_analysis
    ON insightops.saved_reports (analysis_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_saved_reports_recent
    ON insightops.saved_reports (created_at DESC, report_id DESC);
ALTER TABLE insightops.analysis_history ENABLE ROW LEVEL SECURITY;
ALTER TABLE insightops.saved_reports ENABLE ROW LEVEL SECURITY;
COMMIT;
