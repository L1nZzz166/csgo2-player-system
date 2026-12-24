"""按不低于每秒 5 条的速度灌 JSON 事件。

Spark 的 socket 源是客户端，所以本脚本在 socket 模式下充当服务端。
两条窗口聚合会各建一条连接，默认等待 2 个客户端。

  python streaming/producer.py --source file --output streaming/inbox --rate 6 --seconds 20
  python streaming/producer.py --source socket --port 9999 --rate 6 --seconds 600 --clients 2
"""

from __future__ import annotations

import argparse
import json
import socket
import time
from datetime import datetime, timedelta
from pathlib import Path


TEAMS = [
    ("Natus Vincere", "EU"),
    ("FaZe Clan", "EU"),
    ("Team Spirit", "CIS"),
    ("G2 Esports", "EU"),
    ("Team Liquid", "NA"),
    ("FURIA", "SA"),
    ("TYLOO", "CN"),
    ("The MongolZ", "APAC"),
]
MAPS = ["Mirage", "Inferno", "Nuke", "Ancient", "Anubis", "Dust2", "Train", "Overpass"]
TYPES = ["viewer_tick", "round_end", "map_start"]


def project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def resolve(value: str) -> Path:
    path = Path(value)
    if path.is_absolute():
        return path
    cwd = (Path.cwd() / path).resolve()
    if cwd.exists() or (Path.cwd() / "streaming").exists():
        return cwd
    return project_root() / path


def area_of(region: str) -> str:
    if region in {"EU", "CIS"}:
        return "EU"
    if region in {"NA", "SA", "AM"}:
        return "AM"
    if region in {"CN", "APAC", "AS"}:
        return "AS"
    return "UNK"


def make_event(index: int, now: datetime) -> dict:
    team1, region = TEAMS[index % len(TEAMS)]
    team2, _ = TEAMS[(index + 3) % len(TEAMS)]
    # 大部分事件使用当前时间；少量迟到，用来观察 watermark。
    if index % 15 == 0:
        event_time = now - timedelta(minutes=3)
    elif index % 7 == 0:
        event_time = now - timedelta(seconds=40)
    else:
        event_time = now
    return {
        "match_id": f"live_{index:08d}",
        "series_id": f"live_s{index // 3:06d}",
        "event_time": event_time.strftime("%Y-%m-%d %H:%M:%S"),
        "region": region,
        "area": area_of(region),
        "team1_name": team1,
        "team2_name": team2,
        "map_name": MAPS[index % len(MAPS)],
        "viewers": 20000 + (index * 137) % 180000,
        "stars": 3 + (index % 3),
        "event_type": TYPES[index % len(TYPES)],
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="向 socket 或目录灌比赛 JSON")
    parser.add_argument("--input", default="", help="保留与其他作业一致的参数，本脚本不读取输入")
    parser.add_argument("--output", default="streaming/inbox", help="file 模式的输出目录")
    parser.add_argument("--dt", default="", help="只生成这一天的事件时间；空表示当前时间")
    parser.add_argument("--source", choices=["socket", "file"], default="socket")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=9999)
    parser.add_argument("--rate", type=float, default=6, help="每秒条数，课程要求不低于 5")
    parser.add_argument("--seconds", type=int, default=30, help="持续秒数；验收 10 分钟请设 600")
    parser.add_argument("--clients", type=int, default=2, help="socket 模式等待的 Spark 连接数")
    parser.add_argument("--wait", type=int, default=120, help="等待 Spark 连上的最长时间")
    return parser


def run_file(args) -> int:
    folder = resolve(args.output)
    folder.mkdir(parents=True, exist_ok=True)
    rate = max(5.0, float(args.rate))
    period = 1.0 / rate
    total = max(1, int(args.seconds * rate))
    sent = 0
    batch = []
    next_flush = time.perf_counter() + 1
    print(f"[producer] file mode dir={folder} rate={rate}/s total={total}")
    while sent < total:
        now = datetime.now()
        if args.dt:
            now = datetime.strptime(args.dt + " " + now.strftime("%H:%M:%S"), "%Y-%m-%d %H:%M:%S")
        batch.append(json.dumps(make_event(sent, now), ensure_ascii=False))
        sent += 1
        time.sleep(period)
        if time.perf_counter() >= next_flush or sent == total:
            stamp = datetime.now().strftime("%Y%m%dT%H%M%S%f")
            path = folder / f"part-{stamp}.json"
            temporary = path.with_suffix(".tmp")
            temporary.write_text("\n".join(batch) + "\n", encoding="utf-8")
            temporary.replace(path)
            print(f"[producer] wrote {len(batch)} -> {path.name}")
            batch = []
            next_flush += 1
    print(f"[producer] done sent={sent}")
    return 0


def run_socket(args) -> int:
    rate = max(5.0, float(args.rate))
    period = 1.0 / rate
    total = max(1, int(args.seconds * rate))
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((args.host, args.port))
    server.listen(args.clients)
    server.settimeout(1)
    clients = []
    deadline = time.perf_counter() + args.wait
    print(f"[producer] socket {args.host}:{args.port} 等待 {args.clients} 个连接")
    try:
        while len(clients) < args.clients and time.perf_counter() < deadline:
            try:
                conn, addr = server.accept()
                conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                clients.append(conn)
                print(f"[producer] client {addr} ({len(clients)}/{args.clients})")
            except socket.timeout:
                continue
        if len(clients) < args.clients:
            print("[producer] 等待连接超时")
            return 1
        sent = 0
        while sent < total:
            now = datetime.now()
            if args.dt:
                now = datetime.strptime(args.dt + " " + now.strftime("%H:%M:%S"), "%Y-%m-%d %H:%M:%S")
            line = json.dumps(make_event(sent, now), ensure_ascii=False) + "\n"
            payload = line.encode("utf-8")
            alive = []
            for conn in clients:
                try:
                    conn.sendall(payload)
                    alive.append(conn)
                except OSError as exc:
                    print(f"[producer] 连接断开: {exc}")
            clients = alive
            if not clients:
                print("[producer] 没有存活连接")
                return 1
            sent += 1
            time.sleep(period)
        print(f"[producer] done sent={sent}")
        return 0
    finally:
        for conn in clients:
            conn.close()
        server.close()


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    if args.rate < 5:
        args.rate = 5
    if args.source == "file":
        return run_file(args)
    return run_socket(args)


if __name__ == "__main__":
    raise SystemExit(main())
