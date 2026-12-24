#!/usr/bin/env bash
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

stop_pid() {
  local file="$1"
  if [ ! -f "$file" ]; then
    return
  fi
  local pid
  pid="$(cat "$file")"
  if [ -n "$pid" ]; then
    kill "$pid" 2>/dev/null || true
    pkill -P "$pid" 2>/dev/null || true
    sleep 1
    kill -9 "$pid" 2>/dev/null || true
  fi
  rm -f "$file"
}

stop_pid "$ROOT/deploy/run/uniapp.pid"
stop_pid "$ROOT/deploy/run/frontend.pid"
stop_pid "$ROOT/deploy/run/backend.pid"
stop_pid "$ROOT/deploy/run/metastore.pid"

if [ -n "${NGINX_BIN:-}" ]; then
  "$NGINX_BIN" -s stop || true
fi

if [ -n "${HADOOP_HOME:-}" ] && [ -x "$HADOOP_HOME/sbin/stop-yarn.sh" ]; then
  "$HADOOP_HOME/sbin/stop-yarn.sh" || true
  "$HADOOP_HOME/sbin/stop-dfs.sh" || true
else
  echo "跳过 Hadoop 停止：未设置 HADOOP_HOME"
fi

echo "已发送停止信号"
