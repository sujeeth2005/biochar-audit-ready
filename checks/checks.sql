-- Data-quality checks for the biochar chain: batch -> delivery -> farmer.
-- Each block starts with "-- name: <check_id>" and returns:
--   record_type, record_id, officer_id, detail
-- Thresholds come from the settings table so ops can tune them without code changes.

-- name: yield_out_of_range
SELECT 'batch' AS record_type, b.batch_id AS record_id, NULL AS officer_id,
       printf('Yield %.0f%% (%d kg char from %d kg cob); expected %.0f-%.0f%%',
              100.0 * b.biochar_kg / b.feedstock_kg, b.biochar_kg, b.feedstock_kg,
              100 * (SELECT v FROM settings WHERE k = 'yield_min'),
              100 * (SELECT v FROM settings WHERE k = 'yield_max')) AS detail
FROM batches b
WHERE 1.0 * b.biochar_kg / b.feedstock_kg < (SELECT v FROM settings WHERE k = 'yield_min')
   OR 1.0 * b.biochar_kg / b.feedstock_kg > (SELECT v FROM settings WHERE k = 'yield_max');

-- name: kiln_temp_out_of_range
SELECT 'batch', b.batch_id, NULL,
       printf('Peak temperature %d C; expected %d-%d C', b.peak_temp_c,
              (SELECT v FROM settings WHERE k = 'temp_min'), (SELECT v FROM settings WHERE k = 'temp_max'))
FROM batches b
WHERE b.peak_temp_c < (SELECT v FROM settings WHERE k = 'temp_min')
   OR b.peak_temp_c > (SELECT v FROM settings WHERE k = 'temp_max');

-- name: batch_overdrawn
SELECT 'batch', b.batch_id, NULL,
       printf('%d kg delivered from a batch that made %d kg (%d deliveries)',
              SUM(d.biochar_kg), b.biochar_kg, COUNT(*))
FROM batches b JOIN deliveries d ON d.batch_id = b.batch_id
GROUP BY b.batch_id
HAVING SUM(d.biochar_kg) > b.biochar_kg;

-- name: duplicate_farmer
SELECT 'farmer', f.farmer_id, NULL,
       printf('Same phone as %s (%s, %s); registered later', first.farmer_id, first.name, first.village)
FROM farmers f
JOIN farmers first
  ON first.phone = f.phone
 AND first.farmer_id <> f.farmer_id
 AND (first.registered_on < f.registered_on
      OR (first.registered_on = f.registered_on AND first.farmer_id < f.farmer_id));

-- name: gps_outside_area
SELECT 'delivery', d.delivery_id, d.officer_id,
       printf('GPS %.4f, %.4f is outside the project area', d.gps_lat, d.gps_lon)
FROM deliveries d
WHERE d.gps_lat NOT BETWEEN (SELECT v FROM settings WHERE k = 'lat_min') AND (SELECT v FROM settings WHERE k = 'lat_max')
   OR d.gps_lon NOT BETWEEN (SELECT v FROM settings WHERE k = 'lon_min') AND (SELECT v FROM settings WHERE k = 'lon_max');

-- name: missing_photo
SELECT 'delivery', d.delivery_id, d.officer_id, 'No photo of biochar applied in the field'
FROM deliveries d
WHERE d.photo_id IS NULL OR TRIM(d.photo_id) = '';

-- name: missing_consent
SELECT 'delivery', d.delivery_id, d.officer_id, 'Farmer consent form not signed'
FROM deliveries d
WHERE d.consent_signed <> 'Y';

-- name: application_rate_outlier
SELECT 'delivery', d.delivery_id, d.officer_id,
       printf('%.0f kg/acre (%d kg on %.2f acres); limit %d kg/acre',
              d.biochar_kg / d.plot_acres, d.biochar_kg, d.plot_acres,
              (SELECT v FROM settings WHERE k = 'max_kg_per_acre'))
FROM deliveries d
WHERE d.biochar_kg / d.plot_acres > (SELECT v FROM settings WHERE k = 'max_kg_per_acre');

-- name: delivery_before_production
SELECT 'delivery', d.delivery_id, d.officer_id,
       printf('Delivered %s but batch %s finished %s', d.delivered_ts, b.batch_id, b.end_ts)
FROM deliveries d JOIN batches b ON b.batch_id = d.batch_id
WHERE d.delivered_ts < b.end_ts;

-- name: impossible_travel
-- Same officer, consecutive deliveries, implied speed too high.
-- Rows already flagged for bad GPS are left out so one bad point does not create two flags.
WITH ok AS (
  SELECT * FROM deliveries
  WHERE gps_lat BETWEEN (SELECT v FROM settings WHERE k = 'lat_min') AND (SELECT v FROM settings WHERE k = 'lat_max')
    AND gps_lon BETWEEN (SELECT v FROM settings WHERE k = 'lon_min') AND (SELECT v FROM settings WHERE k = 'lon_max')
),
seq AS (
  SELECT *,
         LAG(delivery_id)  OVER w AS prev_id,
         LAG(delivered_ts) OVER w AS prev_ts,
         LAG(gps_lat)      OVER w AS prev_lat,
         LAG(gps_lon)      OVER w AS prev_lon
  FROM ok
  WINDOW w AS (PARTITION BY officer_id, substr(delivered_ts, 1, 10) ORDER BY delivered_ts)
),
speed AS (
  SELECT *, km(prev_lat, prev_lon, gps_lat, gps_lon) AS dist_km,
         (julianday(delivered_ts) - julianday(prev_ts)) * 24 AS hours
  FROM seq WHERE prev_id IS NOT NULL
)
SELECT 'delivery', delivery_id, officer_id,
       printf('%.0f km from %s in %.0f min (%.0f km/h)', dist_km, prev_id, hours * 60,
              dist_km / MAX(hours, 0.01))
FROM speed
WHERE dist_km > 5
  AND dist_km / MAX(hours, 0.01) > (SELECT v FROM settings WHERE k = 'max_speed_kmh');
