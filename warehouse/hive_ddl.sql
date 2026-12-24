-- CS：GO2玩家系统数仓。在集群上执行：
--   hdfs dfs -mkdir -p /user/csgo/landing/match
--   hdfs dfs -mkdir -p /user/csgo/warehouse/ods/ods_match_raw
--   hdfs dfs -put data/sample/matches.csv /user/csgo/landing/match/
--   hive -f warehouse/hive_ddl.sql
-- 原始 CSV 先进入外表 stg_match_csv，再由 etl_ods_to_dwd.sql 写入 ORC 的 ODS。

CREATE DATABASE IF NOT EXISTS csgo_dw
COMMENT 'CS：GO2玩家系统数据仓库'
LOCATION '/user/csgo/warehouse/csgo_dw.db';

USE csgo_dw;

-- 落地层：与 data/raw、data/sample 的 CSV 表头一致。外表，TEXT。
CREATE EXTERNAL TABLE IF NOT EXISTS stg_match_csv (
  match_id       STRING COMMENT '比赛地图记录 ID',
  series_id      STRING COMMENT '系列赛 ID',
  event_name     STRING COMMENT '赛事名称',
  event_tier     STRING COMMENT '赛事级别 S/A/B',
  stage          STRING COMMENT '阶段 group/playoff/swiss/grand_final',
  region         STRING COMMENT '细赛区 EU/NA/SA/CN/CIS/APAC',
  team1_name     STRING COMMENT '战队 1',
  team2_name     STRING COMMENT '战队 2',
  team1_score    STRING COMMENT '战队 1 回合分，贴源保留文本',
  team2_score    STRING COMMENT '战队 2 回合分，贴源保留文本',
  winner         STRING COMMENT '胜者',
  map_name       STRING COMMENT '地图；系列赛总分可记为 Series',
  map_no         STRING COMMENT '系列赛中的地图序号',
  best_of        STRING COMMENT 'BO1/BO3/BO5',
  start_time     STRING COMMENT '原始开赛时间',
  duration_min   STRING COMMENT '时长，清洗前可能是秒',
  viewers        STRING COMMENT '峰值观众',
  stars          STRING COMMENT '关注星级 0-5',
  source         STRING COMMENT 'hltv/open_dataset/sample_public/bulk_expand',
  source_url     STRING COMMENT '来源页'
)
COMMENT '比赛 CSV 落地外表'
ROW FORMAT DELIMITED
FIELDS TERMINATED BY ','
STORED AS TEXTFILE
LOCATION '/user/csgo/landing/match'
TBLPROPERTIES ('skip.header.line.count'='1');

-- ODS：贴源字段与 CSV 一致，存储改为 ORC。外表。
CREATE EXTERNAL TABLE IF NOT EXISTS ods_match_raw (
  match_id       STRING COMMENT '比赛地图记录 ID',
  series_id      STRING COMMENT '系列赛 ID',
  event_name     STRING COMMENT '赛事名称',
  event_tier     STRING COMMENT '赛事级别',
  stage          STRING COMMENT '阶段',
  region         STRING COMMENT '细赛区',
  team1_name     STRING COMMENT '战队 1',
  team2_name     STRING COMMENT '战队 2',
  team1_score    STRING COMMENT '贴源比分',
  team2_score    STRING COMMENT '贴源比分',
  winner         STRING COMMENT '胜者',
  map_name       STRING COMMENT '地图',
  map_no         STRING COMMENT '地图序号',
  best_of        STRING COMMENT '赛制',
  start_time     STRING COMMENT '原始时间',
  duration_min   STRING COMMENT '原始时长',
  viewers        STRING COMMENT '峰值观众',
  stars          STRING COMMENT '星级',
  source         STRING COMMENT '数据来源',
  source_url     STRING COMMENT '来源页'
)
COMMENT 'ODS 比赛贴源外表'
STORED AS ORC
LOCATION '/user/csgo/warehouse/ods/ods_match_raw'
TBLPROPERTIES ('orc.compress'='SNAPPY');

-- DWD：清洗后的地图明细。内表，Parquet，按 dt 分区。
CREATE TABLE IF NOT EXISTS dwd_match_detail (
  match_id       STRING COMMENT '主键',
  series_id      STRING COMMENT '系列赛 ID',
  event_name     STRING COMMENT '赛事名称',
  event_tier     STRING COMMENT 'S/A/B',
  stage          STRING COMMENT '阶段',
  region         STRING COMMENT '细赛区',
  area           STRING COMMENT '粗赛区 EU/AM/AS，对齐前端筛选',
  team1_name     STRING COMMENT '战队 1',
  team2_name     STRING COMMENT '战队 2',
  team1_score    INT    COMMENT '战队 1 回合分',
  team2_score    INT    COMMENT '战队 2 回合分',
  winner         STRING COMMENT '胜者，已与比分对齐',
  map_name       STRING COMMENT '标准地图名',
  map_no         INT    COMMENT '地图序号',
  best_of        INT    COMMENT '1/3/5',
  start_time     STRING COMMENT 'yyyy-MM-dd HH:mm:ss',
  duration_min   INT    COMMENT '分钟',
  viewers        INT    COMMENT '峰值观众',
  stars          INT    COMMENT '0-5',
  source         STRING COMMENT '数据来源',
  source_url     STRING COMMENT '来源页'
)
COMMENT 'DWD 比赛明细，一行一张地图'
PARTITIONED BY (dt STRING COMMENT '开赛日期 yyyy-MM-dd')
STORED AS PARQUET
TBLPROPERTIES ('parquet.compression'='SNAPPY');

-- DWS：战队-日期轻度汇总。内表，ORC，按 dt 分区。
CREATE TABLE IF NOT EXISTS dws_team_day (
  team_name        STRING COMMENT '战队',
  region           STRING COMMENT '细赛区',
  area             STRING COMMENT '粗赛区',
  map_cnt          INT    COMMENT '地图场次',
  win_cnt          INT    COMMENT '胜场',
  lose_cnt         INT    COMMENT '负场',
  rounds_for       INT    COMMENT '赢得回合',
  rounds_against   INT    COMMENT '丢失回合',
  avg_viewers      DOUBLE COMMENT '场均峰值观众',
  sum_duration_min INT    COMMENT '总时长分钟'
)
COMMENT 'DWS 战队日汇总，一场比赛两队各一行后再按天聚合'
PARTITIONED BY (dt STRING COMMENT '比赛日期')
STORED AS ORC
TBLPROPERTIES ('orc.compress'='SNAPPY');

-- ADS：战队榜，直接给排行接口。内表，ORC。
CREATE TABLE IF NOT EXISTS ads_team_ranking (
  rank_no         INT    COMMENT '名次，按胜场、胜率',
  team_name       STRING COMMENT '战队',
  region          STRING COMMENT '细赛区',
  area            STRING COMMENT '粗赛区',
  map_cnt         INT    COMMENT '地图场次',
  win_cnt         INT    COMMENT '胜场',
  win_rate        DOUBLE COMMENT '胜场/地图场次',
  avg_viewers     DOUBLE COMMENT '场均峰值观众',
  excitement_avg  DOUBLE COMMENT 'UDF 热度均值',
  points          DOUBLE COMMENT '展示积分，胜场*3 + 观众/1000',
  stat_date       STRING COMMENT '统计截止日期'
)
COMMENT 'ADS 战队排行'
STORED AS ORC
TBLPROPERTIES ('orc.compress'='SNAPPY');

-- 高关注比赛视图，服务直播看板。不是视频流。
CREATE VIEW IF NOT EXISTS view_match_live AS
SELECT
  match_id, series_id, event_name, region, area,
  team1_name, team2_name, team1_score, team2_score, winner,
  map_name, viewers, stars, start_time, dt
FROM dwd_match_detail
WHERE stars >= 4 OR viewers >= 50000;
