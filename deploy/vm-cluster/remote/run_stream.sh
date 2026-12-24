#!/usr/bin/env bash
source /etc/profile.d/my_env.sh
cd /home/csgo/csgo-arena
exec spark-submit --master yarn --deploy-mode client --num-executors 2 --executor-cores 1 --executor-memory 768m --driver-memory 512m streaming/stream_socket.py --source socket --host 127.0.0.1 --port 9999 --checkpoint hdfs://csgo-master:9000/user/csgo/ck/match_stream --output console --timeout 640
