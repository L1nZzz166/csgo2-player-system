#!/usr/bin/env bash
# 三节点集群一键启动（在 csgo-master 上执行，无需 root；MySQL/Nginx 用 sudo）
set -u
source /etc/profile.d/my_env.sh
echo "[1/5] MySQL & Nginx"
sudo systemctl start mysql nginx
echo "[2/5] HDFS & YARN"
start-dfs.sh >/tmp/start-dfs.log 2>&1
start-yarn.sh >/tmp/start-yarn.log 2>&1
echo "[3/5] Hive Metastore"
if ! pgrep -f "org.apache.hadoop.hive.metastore.HiveMetaStore" >/dev/null; then
  setsid nohup /home/csgo/start-metastore.sh > /opt/data/logs/hive/metastore.log 2>&1 < /dev/null &
  sleep 8
fi
echo "[4/5] Django (gunicorn)"
if ! pgrep -f "gunicorn config.wsgi" >/dev/null; then
  setsid nohup /home/csgo/run_backend.sh > /home/csgo/backend.log 2>&1 < /dev/null &
  sleep 3
fi
echo "[5/5] 状态"
jps | grep -E "NameNode|ResourceManager|RunJar" | awk '{print "  master:", $2}'
ssh csgo-slave1 "jps | grep -E 'DataNode|NodeManager' | awk '{print \"  slave1:\", \$2}'"
ssh csgo-slave2 "jps | grep -E 'DataNode|NodeManager' | awk '{print \"  slave2:\", \$2}'"
echo "Web  http://192.168.29.10/  H5 http://192.168.29.10/h5/  HDFS http://192.168.29.10:9870  YARN http://192.168.29.10:8088"
