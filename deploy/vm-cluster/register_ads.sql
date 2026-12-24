USE csgo_dw;
CREATE EXTERNAL TABLE IF NOT EXISTS ads_overview (
  map_cnt BIGINT,
  series_cnt BIGINT,
  total_duration_min BIGINT,
  viewer_exposure BIGINT,
  avg_excitement DOUBLE,
  weighted_viewer_exposure DOUBLE,
  team_cnt INT
) STORED AS PARQUET LOCATION '/user/csgo/warehouse/ads/overview';
CREATE EXTERNAL TABLE IF NOT EXISTS ads_structure_region (
  area STRING,
  region STRING,
  map_cnt BIGINT,
  ratio DOUBLE
) STORED AS PARQUET LOCATION '/user/csgo/warehouse/ads/structure_region';
CREATE EXTERNAL TABLE IF NOT EXISTS ads_structure_map (
  map_name STRING,
  map_cnt BIGINT,
  ratio DOUBLE
) STORED AS PARQUET LOCATION '/user/csgo/warehouse/ads/structure_map';
CREATE EXTERNAL TABLE IF NOT EXISTS ads_month_trend (
  month_start DATE,
  map_cnt BIGINT,
  series_cnt BIGINT,
  viewer_sum BIGINT,
  prev_month_cnt BIGINT,
  prev_year_cnt BIGINT,
  mom_rate DOUBLE,
  yoy_rate DOUBLE
) STORED AS PARQUET LOCATION '/user/csgo/warehouse/ads/month_trend';
CREATE EXTERNAL TABLE IF NOT EXISTS ads_distribution (
  viewer_percentiles ARRAY<INT>,
  duration_percentiles ARRAY<INT>,
  map_cnt BIGINT
) STORED AS PARQUET LOCATION '/user/csgo/warehouse/ads/distribution';
CREATE EXTERNAL TABLE IF NOT EXISTS ads_distribution_region (
  region STRING,
  viewer_p50 INT,
  map_cnt BIGINT
) STORED AS PARQUET LOCATION '/user/csgo/warehouse/ads/distribution_region';
CREATE EXTERNAL TABLE IF NOT EXISTS ads_conversion_map (
  team_name STRING,
  map_name STRING,
  maps BIGINT,
  wins BIGINT,
  win_rate DOUBLE
) STORED AS PARQUET LOCATION '/user/csgo/warehouse/ads/conversion_map';
CREATE EXTERNAL TABLE IF NOT EXISTS ads_relation (
  viewer_duration_corr DOUBLE,
  stars_viewer_corr DOUBLE
) STORED AS PARQUET LOCATION '/user/csgo/warehouse/ads/relation';
CREATE EXTERNAL TABLE IF NOT EXISTS ads_retention (
  month_date DATE,
  prev_active_teams BIGINT,
  retained_teams BIGINT,
  retention_rate DOUBLE
) STORED AS PARQUET LOCATION '/user/csgo/warehouse/ads/retention';
CREATE EXTERNAL TABLE IF NOT EXISTS ads_rematch_gap (
  team_name STRING,
  avg_days_to_next DOUBLE,
  intervals BIGINT
) STORED AS PARQUET LOCATION '/user/csgo/warehouse/ads/rematch_gap';
CREATE EXTERNAL TABLE IF NOT EXISTS ads_topn (
  rank_no INT,
  team_name STRING,
  region STRING,
  area STRING,
  map_cnt BIGINT,
  win_cnt BIGINT,
  win_rate DOUBLE,
  avg_viewers DOUBLE,
  excitement_avg DOUBLE,
  points DOUBLE,
  stat_date DATE
) STORED AS PARQUET LOCATION '/user/csgo/warehouse/ads/topn';
CREATE EXTERNAL TABLE IF NOT EXISTS ads_bottomn (
  team_name STRING,
  region STRING,
  area STRING,
  map_cnt BIGINT,
  win_cnt BIGINT,
  lose_cnt BIGINT,
  rounds_for BIGINT,
  rounds_against BIGINT,
  avg_viewers DOUBLE,
  sum_duration_min BIGINT,
  excitement_avg DOUBLE,
  win_rate DOUBLE,
  points DOUBLE,
  bottom_rank INT
) STORED AS PARQUET LOCATION '/user/csgo/warehouse/ads/bottomn';
CREATE EXTERNAL TABLE IF NOT EXISTS ads_team_ranking (
  rank_no INT,
  team_name STRING,
  region STRING,
  area STRING,
  map_cnt BIGINT,
  win_cnt BIGINT,
  win_rate DOUBLE,
  avg_viewers DOUBLE,
  excitement_avg DOUBLE,
  points DOUBLE,
  stat_date DATE
) STORED AS PARQUET LOCATION '/user/csgo/warehouse/ads/team_ranking';
CREATE EXTERNAL TABLE IF NOT EXISTS ads_dws_team_day (
  team_name STRING,
  region STRING,
  area STRING,
  map_cnt BIGINT,
  win_cnt BIGINT,
  lose_cnt BIGINT,
  rounds_for BIGINT,
  rounds_against BIGINT,
  avg_viewers DOUBLE,
  sum_duration_min BIGINT) PARTITIONED BY (dt STRING) STORED AS PARQUET LOCATION '/user/csgo/warehouse/ads/dws_team_day';
MSCK REPAIR TABLE ads_dws_team_day;
TRUNCATE TABLE ads_team_ranking;
INSERT INTO TABLE ads_team_ranking SELECT * FROM ads_team_ranking;
TRUNCATE TABLE dws_team_day;
INSERT INTO TABLE dws_team_day PARTITION (dt) SELECT team_name, region, area, map_cnt, win_cnt, lose_cnt, rounds_for, rounds_against, avg_viewers, sum_duration_min, dt FROM ads_dws_team_day;
