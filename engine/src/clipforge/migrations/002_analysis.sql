CREATE TABLE IF NOT EXISTS analysis_runs (
  id TEXT PRIMARY KEY,
  asset_id TEXT NOT NULL REFERENCES assets(id) ON DELETE CASCADE,
  job_id TEXT NOT NULL UNIQUE REFERENCES jobs(id),
  source_fingerprint TEXT NOT NULL,
  config_hash TEXT NOT NULL,
  model_manifest_json TEXT NOT NULL,
  feature_schema_version INTEGER NOT NULL,
  status TEXT NOT NULL CHECK(status IN ('running','complete','failed')),
  UNIQUE(asset_id, config_hash, source_fingerprint, job_id)
);

CREATE TABLE IF NOT EXISTS transcript_segments (
  id TEXT PRIMARY KEY,
  run_id TEXT NOT NULL REFERENCES analysis_runs(id) ON DELETE CASCADE,
  start_ms INTEGER NOT NULL CHECK(start_ms >= 0),
  end_ms INTEGER NOT NULL CHECK(end_ms > start_ms),
  text TEXT NOT NULL,
  words_json TEXT,
  confidence REAL CHECK(confidence IS NULL OR (confidence BETWEEN 0 AND 1))
);

CREATE INDEX IF NOT EXISTS transcript_time_idx ON transcript_segments(run_id, start_ms);

CREATE TABLE IF NOT EXISTS feature_windows (
  run_id TEXT NOT NULL REFERENCES analysis_runs(id) ON DELETE CASCADE,
  start_ms INTEGER NOT NULL CHECK(start_ms >= 0),
  end_ms INTEGER NOT NULL CHECK(end_ms > start_ms),
  signals_json TEXT NOT NULL,
  PRIMARY KEY(run_id, start_ms)
);

CREATE TABLE IF NOT EXISTS registered_models (
  id TEXT PRIMARY KEY,
  kind TEXT NOT NULL CHECK(kind IN ('faster-whisper')),
  revision TEXT NOT NULL,
  local_path TEXT NOT NULL,
  created_at TEXT NOT NULL,
  UNIQUE(kind, revision)
);
