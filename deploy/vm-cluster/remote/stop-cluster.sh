#!/usr/bin/env bash
# 三节点集群一键停止（不关闭虚拟机）
set -u
source /etc/profile.d/my_env.sh
pkill -f "gunicorn config.wsgi" 2>/dev/null || true
pkill -f "org.apache.hadoop.hive.metastore.HiveMetaStore" 2>/dev/null || true
stop-yarn.sh >/tmp/stop-yarn.log 2>&1 || true
stop-dfs.sh >/tmp/stop-dfs.log 2>&1 || true
echo "集群已停止（MySQL/Nginx 仍由 systemd 管理）"
