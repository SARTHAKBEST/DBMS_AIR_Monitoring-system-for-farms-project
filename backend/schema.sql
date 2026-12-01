-- Farm Air Monitor database (SQLite)
-- 3 tables + 1 view:
--   devices        -> one row per ESP32 box (the "who")
--   readings       -> one row every time an ESP32 sends numbers (the "what" and "when")
--   ai_query_log   -> one row every time the AI assistant tries a SQL query (the "audit trail")
--   area_air_quality (VIEW) -> AQI-style summary per area

CREATE TABLE IF NOT EXISTS devices (
  device_id      TEXT PRIMARY KEY,               -- e.g. 'esp32-farm-01'
  location       TEXT NOT NULL,                  -- e.g. 'North wheat field'
  area_type      TEXT NOT NULL DEFAULT 'farm'
                 CHECK (area_type IN ('farm','greenhouse','cattle_shed','vehicle_area','storage','other')),
  first_seen     TEXT NOT NULL,                  -- 'YYYY-MM-DD HH:MM:SS' laptop local time
  last_seen      TEXT NOT NULL,
  co_clean_raw   INTEGER CHECK (co_clean_raw  BETWEEN 0 AND 4095),  -- MQ-7 value in fresh air (calibration)
  gas_clean_raw  INTEGER CHECK (gas_clean_raw BETWEEN 0 AND 4095),  -- MQ-135/MQ-2 value in fresh air
  calibrated_at  TEXT,
  last_ip        TEXT                            -- ESP32's Wi-Fi address -> its local test page http://last_ip/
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

-- VIEW = a saved SELECT. One row per area with its AQI-style estimate (great for "compare areas" questions).
CREATE VIEW IF NOT EXISTS area_air_quality AS
SELECT d.device_id, d.location AS area, d.area_type,
       COUNT(r.reading_id)               AS readings,
       ROUND(AVG(r.air_score), 0)        AS avg_aqi_estimate,
       MAX(r.air_score)                  AS worst_aqi_estimate,
       ROUND(AVG(r.temperature_c), 1)    AS avg_temperature_c,
       ROUND(AVG(r.humidity_pct), 1)     AS avg_humidity_pct,
       SUM(CASE WHEN r.status IN ('POOR','DANGER') THEN 1 ELSE 0 END) AS bad_air_readings,
       MAX(r.recorded_at)                AS last_reading
FROM devices d LEFT JOIN readings r ON r.device_id = d.device_id
GROUP BY d.device_id, d.location, d.area_type;

CREATE TABLE IF NOT EXISTS ai_query_log (
  query_id       INTEGER PRIMARY KEY AUTOINCREMENT,
  asked_at       TEXT NOT NULL,
  question       TEXT NOT NULL,
  attempt        INTEGER NOT NULL DEFAULT 1,
  generated_sql  TEXT,
  outcome        TEXT NOT NULL CHECK (outcome IN ('ok','blocked','error','ai_unavailable')),
  detail         TEXT
);
