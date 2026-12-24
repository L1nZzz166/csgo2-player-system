-- ODS -> DWD，以及可选的 DWD -> DWS。
-- 执行前：hive -f warehouse/hive_ddl.sql
-- 若 ODS 仍为空，先把落地 CSV 灌进 ORC：
--   INSERT OVERWRITE TABLE csgo_dw.ods_match_raw SELECT * FROM csgo_dw.stg_match_csv;
-- Spark 作业 spark-jobs/clean_dwd.py 实现同一套 R1-R8，便于本地无 Hive 时复核。

USE csgo_dw;

SET hive.exec.dynamic.partition=true;
SET hive.exec.dynamic.partition.mode=nonstrict;

WITH text_clean AS (
  -- R6 文本非法字符与空白：控制字符去掉，连续空白压成一个空格，空串与 null 文本视为空
  SELECT
    match_id,
    series_id,
    event_name,
    event_tier,
    stage,
    region,
    team1_name,
    team2_name,
    team1_score,
    team2_score,
    winner,
    map_name,
    map_no,
    best_of,
    start_time,
    duration_min,
    viewers,
    stars,
    source,
    source_url
  FROM (
    SELECT
      NULLIF(TRIM(REGEXP_REPLACE(REGEXP_REPLACE(match_id, '\\p{Cntrl}', ''), '\\s+', ' ')), '') AS match_id,
      NULLIF(TRIM(REGEXP_REPLACE(REGEXP_REPLACE(series_id, '\\p{Cntrl}', ''), '\\s+', ' ')), '') AS series_id,
      NULLIF(TRIM(REGEXP_REPLACE(REGEXP_REPLACE(event_name, '\\p{Cntrl}', ''), '\\s+', ' ')), '') AS event_name,
      NULLIF(TRIM(REGEXP_REPLACE(REGEXP_REPLACE(event_tier, '\\p{Cntrl}', ''), '\\s+', ' ')), '') AS event_tier,
      NULLIF(TRIM(REGEXP_REPLACE(REGEXP_REPLACE(stage, '\\p{Cntrl}', ''), '\\s+', ' ')), '') AS stage,
      NULLIF(TRIM(REGEXP_REPLACE(REGEXP_REPLACE(region, '\\p{Cntrl}', ''), '\\s+', ' ')), '') AS region,
      NULLIF(TRIM(REGEXP_REPLACE(REGEXP_REPLACE(team1_name, '\\p{Cntrl}', ''), '\\s+', ' ')), '') AS team1_name,
      NULLIF(TRIM(REGEXP_REPLACE(REGEXP_REPLACE(team2_name, '\\p{Cntrl}', ''), '\\s+', ' ')), '') AS team2_name,
      NULLIF(TRIM(REGEXP_REPLACE(team1_score, '\\p{Cntrl}', '')), '') AS team1_score,
      NULLIF(TRIM(REGEXP_REPLACE(team2_score, '\\p{Cntrl}', '')), '') AS team2_score,
      NULLIF(TRIM(REGEXP_REPLACE(REGEXP_REPLACE(winner, '\\p{Cntrl}', ''), '\\s+', ' ')), '') AS winner,
      NULLIF(TRIM(REGEXP_REPLACE(REGEXP_REPLACE(map_name, '\\p{Cntrl}', ''), '\\s+', ' ')), '') AS map_name,
      NULLIF(TRIM(map_no), '') AS map_no,
      NULLIF(TRIM(best_of), '') AS best_of,
      NULLIF(TRIM(start_time), '') AS start_time,
      NULLIF(TRIM(duration_min), '') AS duration_min,
      NULLIF(TRIM(viewers), '') AS viewers,
      NULLIF(TRIM(stars), '') AS stars,
      NULLIF(TRIM(source), '') AS source,
      NULLIF(TRIM(REGEXP_REPLACE(source_url, '\\s+', '')), '') AS source_url
    FROM ods_match_raw
  ) s
),
dedup AS (
  -- R1 完全重复 / 主键去重：同一 match_id 只留开赛时间最新的一条
  SELECT * FROM (
    SELECT
      t.*,
      ROW_NUMBER() OVER (PARTITION BY match_id ORDER BY start_time DESC) AS rn
    FROM text_clean t
    WHERE match_id IS NOT NULL
  ) x
  WHERE rn = 1
),
typed AS (
  -- R2 关键字段：match_id、两队、可解析时间缺一不可，在外层过滤
  -- R3 时间统一为 yyyy-MM-dd HH:mm:ss；10 位 unix、斜杠日期、缺秒都会换算
  -- R4 比分与观众负值截断为 0，观众超过 500 万截断，回合分超过 50 截断
  -- R5 时长大于 300 视为秒并换算成分钟，换算后仍超过 240 分钟则截断
  SELECT
    match_id,
    series_id,
    event_name,
    CASE
      WHEN UPPER(event_tier) IN ('S', 'A', 'B') THEN UPPER(event_tier)
      ELSE 'B'
    END AS event_tier,
    COALESCE(LOWER(stage), 'unknown') AS stage,
    CASE
      WHEN LOWER(region) IN ('eu', 'europe', '欧洲') THEN 'EU'
      WHEN LOWER(region) IN ('na', 'north america', '北美') THEN 'NA'
      WHEN LOWER(region) IN ('sa', 'south america', '南美') THEN 'SA'
      WHEN LOWER(region) IN ('cn', 'china', '中国') THEN 'CN'
      WHEN LOWER(region) IN ('cis', '独联体') THEN 'CIS'
      WHEN LOWER(region) IN ('apac', 'asia pacific') THEN 'APAC'
      WHEN LOWER(region) IN ('as', 'asia', '亚洲') THEN 'AS'
      WHEN LOWER(region) IN ('am', 'americas', '美洲') THEN 'AM'
      ELSE 'UNK'
    END AS region,
    team1_name,
    team2_name,
    CASE
      WHEN score1 IS NULL THEN NULL
      WHEN score1 < 0 THEN 0
      WHEN score1 > 50 THEN 50
      ELSE score1
    END AS team1_score,
    CASE
      WHEN score2 IS NULL THEN NULL
      WHEN score2 < 0 THEN 0
      WHEN score2 > 50 THEN 50
      ELSE score2
    END AS team2_score,
    winner,
    map_name,
    CASE WHEN map_no_num IS NULL OR map_no_num < 1 THEN 1 ELSE map_no_num END AS map_no,
    best_of_num,
    start_time_std AS start_time,
    CASE
      WHEN duration_num IS NULL THEN NULL
      WHEN duration_num < 0 THEN 0
      WHEN duration_fixed > 240 THEN 240
      ELSE duration_fixed
    END AS duration_min,
    CASE
      WHEN viewers_num IS NULL THEN NULL
      WHEN viewers_num < 0 THEN 0
      WHEN viewers_num > 5000000 THEN 5000000
      ELSE viewers_num
    END AS viewers,
    CASE
      WHEN stars_num IS NULL THEN 0
      WHEN stars_num < 0 THEN 0
      WHEN stars_num > 5 THEN 5
      ELSE stars_num
    END AS stars,
    COALESCE(source, 'unknown') AS source,
    source_url,
    SUBSTR(start_time_std, 1, 10) AS dt
  FROM (
    SELECT
      d.*,
      CASE
        WHEN start_time RLIKE '^[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}$' THEN start_time
        WHEN start_time RLIKE '^[0-9]{4}/[0-9]{2}/[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}$' THEN REGEXP_REPLACE(start_time, '/', '-')
        WHEN start_time RLIKE '^[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}$' THEN CONCAT(start_time, ':00')
        WHEN start_time RLIKE '^[0-9]{4}/[0-9]{2}/[0-9]{2} [0-9]{2}:[0-9]{2}$' THEN CONCAT(REGEXP_REPLACE(start_time, '/', '-'), ':00')
        WHEN start_time RLIKE '^[0-9]{4}-[0-9]{2}-[0-9]{2}$' THEN CONCAT(start_time, ' 00:00:00')
        WHEN start_time RLIKE '^[0-9]{10}$' THEN FROM_UNIXTIME(CAST(start_time AS BIGINT), 'yyyy-MM-dd HH:mm:ss')
        ELSE NULL
      END AS start_time_std,
      CAST(REGEXP_EXTRACT(team1_score, '-?[0-9]+', 0) AS INT) AS score1,
      CAST(REGEXP_EXTRACT(team2_score, '-?[0-9]+', 0) AS INT) AS score2,
      CAST(REGEXP_EXTRACT(map_no, '-?[0-9]+', 0) AS INT) AS map_no_num,
      CAST(REGEXP_EXTRACT(best_of, '[0-9]+', 0) AS INT) AS best_of_num,
      CAST(REGEXP_EXTRACT(duration_min, '-?[0-9]+', 0) AS INT) AS duration_num,
      CAST(REGEXP_EXTRACT(viewers, '-?[0-9]+', 0) AS INT) AS viewers_num,
      CAST(REGEXP_EXTRACT(stars, '-?[0-9]+', 0) AS INT) AS stars_num,
      CASE
        WHEN CAST(REGEXP_EXTRACT(duration_min, '-?[0-9]+', 0) AS INT) > 300
          THEN CAST(ROUND(CAST(REGEXP_EXTRACT(duration_min, '-?[0-9]+', 0) AS INT) / 60) AS INT)
        ELSE CAST(REGEXP_EXTRACT(duration_min, '-?[0-9]+', 0) AS INT)
      END AS duration_fixed
    FROM dedup d
  ) n
  -- R2 + R3：关键字段或时间无法解析则丢弃
  WHERE team1_name IS NOT NULL
    AND team2_name IS NOT NULL
    AND start_time_std IS NOT NULL
),
normalized AS (
  -- R7 地图名、赛区粗细映射。空地图记为 Series，表示这条是系列赛总分而不是单图
  SELECT
    match_id,
    series_id,
    COALESCE(event_name, 'Unknown Event') AS event_name,
    event_tier,
    stage,
    region,
    CASE
      WHEN region IN ('EU', 'CIS') THEN 'EU'
      WHEN region IN ('NA', 'SA', 'AM') THEN 'AM'
      WHEN region IN ('CN', 'APAC', 'AS') THEN 'AS'
      ELSE 'UNK'
    END AS area,
    team1_name,
    team2_name,
    team1_score,
    team2_score,
    winner,
    CASE
      WHEN map_key IN ('', 'series') THEN 'Series'
      WHEN map_key IN ('mirage') THEN 'Mirage'
      WHEN map_key IN ('inferno') THEN 'Inferno'
      WHEN map_key IN ('nuke') THEN 'Nuke'
      WHEN map_key IN ('ancient') THEN 'Ancient'
      WHEN map_key IN ('anubis') THEN 'Anubis'
      WHEN map_key IN ('dust2', 'dustii') THEN 'Dust2'
      WHEN map_key IN ('train') THEN 'Train'
      WHEN map_key IN ('overpass') THEN 'Overpass'
      ELSE map_name
    END AS map_name,
    map_no,
    -- R8 赛制只保留 1/3/5，其他回落到 BO3
    CASE WHEN best_of_num IN (1, 3, 5) THEN best_of_num ELSE 3 END AS best_of,
    start_time,
    duration_min,
    viewers,
    stars,
    source,
    source_url,
    dt
  FROM (
    SELECT
      t.*,
      REGEXP_REPLACE(REGEXP_REPLACE(LOWER(COALESCE(map_name, '')), '^de[_\\- ]*', ''), '[ _\\-]', '') AS map_key
    FROM typed t
  ) m
),
winner_fixed AS (
  -- R8 胜者必须是两队之一；不一致时按高分回填；仍无法判定则丢弃
  SELECT
    match_id, series_id, event_name, event_tier, stage, region, area,
    team1_name, team2_name, team1_score, team2_score,
    CASE
      WHEN winner IN (team1_name, team2_name) THEN winner
      WHEN team1_score IS NOT NULL AND team2_score IS NOT NULL AND team1_score > team2_score THEN team1_name
      WHEN team1_score IS NOT NULL AND team2_score IS NOT NULL AND team2_score > team1_score THEN team2_name
      ELSE NULL
    END AS winner,
    map_name, map_no, best_of, start_time, duration_min, viewers, stars, source, source_url, dt
  FROM normalized
)
INSERT OVERWRITE TABLE dwd_match_detail PARTITION (dt)
SELECT
  match_id, series_id, event_name, event_tier, stage, region, area,
  team1_name, team2_name, team1_score, team2_score, winner,
  map_name, map_no, best_of, start_time, duration_min, viewers, stars,
  source, source_url, dt
FROM winner_fixed
WHERE winner IS NOT NULL;

-- DWS：一场比赛拆成两队各一行，再按战队和日期汇总。
WITH sides AS (
  SELECT team1_name AS team_name, region, area, winner, team1_score AS rounds_for,
         team2_score AS rounds_against, viewers, duration_min, dt
  FROM dwd_match_detail
  UNION ALL
  SELECT team2_name, region, area, winner, team2_score, team1_score, viewers, duration_min, dt
  FROM dwd_match_detail
)
INSERT OVERWRITE TABLE dws_team_day PARTITION (dt)
SELECT
  team_name,
  MIN(region) AS region,
  MIN(area) AS area,
  COUNT(1) AS map_cnt,
  SUM(CASE WHEN winner = team_name THEN 1 ELSE 0 END) AS win_cnt,
  SUM(CASE WHEN winner <> team_name THEN 1 ELSE 0 END) AS lose_cnt,
  SUM(COALESCE(rounds_for, 0)) AS rounds_for,
  SUM(COALESCE(rounds_against, 0)) AS rounds_against,
  AVG(viewers) AS avg_viewers,
  SUM(COALESCE(duration_min, 0)) AS sum_duration_min,
  dt
FROM sides
GROUP BY team_name, dt;
