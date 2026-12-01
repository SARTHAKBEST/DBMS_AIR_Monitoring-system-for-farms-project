-- Farm Air Monitor database (SQLite)
-- 3 tables:
--   devices        -> one row per ESP32 box (the "who")
--   readings       -> one row every time an ESP32 sends numbers (the "what" and "when")
--   ai_query_log   -> one row every time the AI assistant tries a SQL query (the "audit trail")

CREATE TABLE IF NOT EXISTS devices (
  device_id      TEXT PRIMARY KEY,               -- e.g. 'esp32-farm-01'
  location       TEXT NOT NULL,                  -- e.g. 'Greenhouse'
  first_seen     TEXT NOT NULL,                  -- 'YYYY-MM-DD HH:MM:SS' laptop local time
  last_seen      TEXT NOT NULL,
  co_clean_raw   INTEGER CHECK (co_clean_raw  BETWEEN 0 AND 4095),  -- MQ-7 value in fresh air (calibration)
  gas_clean_raw  INTEGER CHECK (gas_clean_raw BETWEEN 0 AND 4095),  -- MQ-135/MQ-2 value in fresh air
  calibrated_at  TEXT
);

CREATE TABLE IF NOT EXISTS readings (
  reading_id     INTEGER PRIMARY KEY AUTOINCREMENT,
  device_id      TEXT NOT NULL REFERENCES devices(device_id) ON DELETE CASCADE,
  recorded_at    TEXT NOT NULL,                  -- 'YYYY-MM-DD HH:MM:SS' laptop local time
  temperature_c  REAL    CHECK (temperature_c BETWEEN -40 AND 80),
  humidity_pct   REAL    CHECK (humidity_pct  BETWEEN 0 AND 100),
  co_raw         INTEGER CHECK (co_raw  BETWEEN 0 AND 4095),        -- MQ-7 analog number (0-4095)
  gas_raw        INTEGER CHECK (gas_raw BETWEEN 0 AND 4095),        -- MQ-135/MQ-2 analog number (0-4095)
  co_level_pct   INTEGER CHECK (co_level_pct  BETWEEN 0 AND 100),   -- how far above fresh air, 0-100 %
  gas_level_pct  INTEGER CHECK (gas_level_pct BETWEEN 0 AND 100),
  air_score      INTEGER CHECK (air_score BETWEEN 0 AND 500),       -- 0 = clean ... 500 = very bad (estimate, not official AQI)
  status         TEXT NOT NULL CHECK (status IN ('WARMING_UP','GOOD','MODERATE','POOR','DANGER'))
);

CREATE INDEX IF NOT EXISTS idx_readings_device_time ON readings(device_id, recorded_at);
CREATE INDEX IF NOT EXISTS idx_readings_time ON readings(recorded_at);

CREATE TABLE IF NOT EXISTS ai_query_log (
  query_id       INTEGER PRIMARY KEY AUTOINCREMENT,
  asked_at       TEXT NOT NULL,
  question       TEXT NOT NULL,
  attempt        INTEGER NOT NULL DEFAULT 1,
  generated_sql  TEXT,
  outcome        TEXT NOT NULL CHECK (outcome IN ('ok','blocked','error','ai_unavailable')),
  detail         TEXT
);
