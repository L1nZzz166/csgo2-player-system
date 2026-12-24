#!/usr/bin/env bash
# Git Bash / Linux 一键启动。缺哪个组件就跳过，不让后面的服务起不来。
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$ROOT/deploy/run" "$ROOT/deploy/logs"

echo "[1/4] Hadoop"
if [ -n "${HADOOP_HOME:-}" ] && [ -x "$HADOOP_HOME/sbin/start-dfs.sh" ]; then
  "$HADOOP_HOME/sbin/start-dfs.sh"
  "$HADOOP_HOME/sbin/start-yarn.sh"
else
  echo "跳过 HDFS/YARN：未设置 HADOOP_HOME"
fi

echo "[2/4] Hive Metastore"
if [ -n "${HIVE_HOME:-}" ] && command -v hive >/dev/null 2>&1; then
  nohup hive --service metastore >"$ROOT/deploy/logs/metastore.log" 2>&1 &
  echo $! >"$ROOT/deploy/run/metastore.pid"
else
  echo "跳过 Hive：未找到 hive 命令"
fi

echo "[3/4] Django"
if [ -f "$ROOT/backend/manage.py" ]; then
  if [ -x "$ROOT/backend/.venv/bin/python" ]; then
    PY="$ROOT/backend/.venv/bin/python"
  else
    PY="python"
  fi
  (
    cd "$ROOT/backend" || exit 1
    nohup "$PY" manage.py runserver 0.0.0.0:8000 >"$ROOT/deploy/logs/backend.log" 2>&1 &
    echo $! >"$ROOT/deploy/run/backend.pid"
  )
else
  echo "跳过后端：还没有 backend/manage.py"
fi

echo "[4/4] Web 与 H5"
if [ -f "$ROOT/frontend/package.json" ]; then
  (
    cd "$ROOT/frontend" || exit 1
    nohup npm run dev >"$ROOT/deploy/logs/frontend.log" 2>&1 &
    echo $! >"$ROOT/deploy/run/frontend.pid"
  )
else
  echo "跳过 Vue：还没有 frontend/package.json"
fi
if [ -f "$ROOT/uniapp/package.json" ]; then
  (
    cd "$ROOT/uniapp" || exit 1
    nohup npm run dev:h5 >"$ROOT/deploy/logs/uniapp.log" 2>&1 &
    echo $! >"$ROOT/deploy/run/uniapp.pid"
  )
fi

if [ -n "${NGINX_BIN:-}" ]; then
  "$NGINX_BIN" -c "$ROOT/deploy/nginx.conf"
fi

echo "Web http://127.0.0.1:5173"
echo "API http://127.0.0.1:8000"
echo "H5  http://127.0.0.1:5174"
echo "日志在 deploy/logs"
