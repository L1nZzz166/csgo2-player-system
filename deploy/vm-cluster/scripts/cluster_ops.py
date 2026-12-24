# -*- coding: utf-8 -*-
"""3 节点集群节点准备、软件安装与启动。"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vmctl

ROOT = Path(r"E:\vmware-csgo")
CONFIGS = ROOT / "configs"
DOWNLOADS = ROOT / "downloads"
NODES = {"master": "192.168.29.10", "slave1": "192.168.29.11", "slave2": "192.168.29.12"}
HOME = "/home/csgo"


def sudo(host, cmd, timeout=1800):
    return vmctl.run_remote(host, cmd, sudo=True, timeout=timeout)


def sh(host, cmd, timeout=600):
    return vmctl.run_remote(host, cmd, timeout=timeout)


def check(code, out, err, label):
    if code != 0:
        print(f"[FAIL] {label} rc={code}\n--- out ---\n{out[-1200:]}\n--- err ---\n{err[-1200:]}")
        raise SystemExit(1)
    print(f"[ OK ] {label}")


def sudo_write(host, content: str, remote: str, mode: str = "644"):
    tmp = f"/tmp/csgo_cfg_{os.getpid()}_{abs(hash(remote)) % 100000}"
    vmctl.put_text(host, content, tmp)
    code, out, err = sudo(host, f"install -m {mode} {tmp} {remote} && rm -f {tmp}")
    check(code, out, err, f"write {remote}")


def prepare(role, host, is_master=False):
    pkgs = "python3-requests python3-yaml python3-pymysql netcat-openbsd"
    if is_master:
        pkgs += " mysql-server"
    cmd = (
        "export DEBIAN_FRONTEND=noninteractive; "
        "apt-get update -qq >/tmp/apt_update.log 2>&1 && "
        f"apt-get install -y -qq {pkgs} >/tmp/apt_install.log 2>&1 && "
        "mkdir -p /opt/module /opt/data/logs/{hadoop,hive,spark} /opt/data/pids "
        "/opt/data/hadoop/{tmp,nn,dn,yarn/local,yarn/logs} /opt/data/hive/tmp /opt/data/spark-events && "
        "chown -R csgo:csgo /opt/module /opt/data"
    )
    code, out, err = sudo(host, cmd, timeout=1200)
    if code != 0:
        # show apt logs
        _, log, _ = sudo(host, "tail -30 /tmp/apt_update.log /tmp/apt_install.log 2>/dev/null")
        print(log)
    check(code, out, err, f"{role} apt install + dirs")


def extract_archive(host, role, filename, target_dir, strip=1):
    remote_archive = f"/tmp/{filename}"
    local = DOWNLOADS / filename
    if not local.exists():
        raise SystemExit(f"missing archive {local}")
    # check if already uploaded/extracted
    code, out, _ = sh(host, f"test -d {target_dir}/bin && echo EXISTS || echo MISSING")
    if "EXISTS" in out:
        print(f"[skip] {role} {target_dir} exists")
        return
    size = local.stat().st_size
    code, out, _ = sh(host, f"stat -c %s {remote_archive} 2>/dev/null || echo 0")
    have = int(out.strip() or 0)
    if have != size:
        t0 = time.time()
        vmctl.put(host, local, remote_archive)
        print(f"[put] {role} {filename} {size/1048576:.0f}MB in {time.time()-t0:.1f}s")
    cmd = f"mkdir -p {target_dir} && tar -xzf {remote_archive} -C {target_dir} --strip-components={strip}"
    code, out, err = sh(host, cmd, timeout=900)
    check(code, out, err, f"{role} extract {filename} -> {target_dir}")
    if not target_dir.startswith("/opt/module"):
        os.remove_placeholder = None


def install_hadoop_configs(role, host):
    conf_remote = "/opt/module/hadoop-3.3.6/etc/hadoop"
    for f in (CONFIGS / role / "hadoop").iterdir():
        vmctl.put(host, f, f"{conf_remote}/{f.name}")
    profile = (CONFIGS / role / "profile.sh").read_text(encoding="utf-8")
    sudo_write(host, profile, "/etc/profile.d/my_env.sh", "644")
    print(f"[ OK ] {role} hadoop configs + profile")


def install_master_hive_spark(host):
    # hive config
    hive_conf = "/opt/module/hive-3.1.3/conf"
    for f in (CONFIGS / "master" / "hive").iterdir():
        vmctl.put(host, f, f"{hive_conf}/{f.name}")
    spark_conf = "/opt/module/spark-3.5.3/conf"
    for f in (CONFIGS / "master" / "spark").iterdir():
        vmctl.put(host, f, f"{spark_conf}/{f.name}")
    # mysql connector
    jar_local = DOWNLOADS / "mysql-connector-j-8.0.33.jar"
    vmctl.put(host, jar_local, "/opt/module/mysql-connector-j-8.0.33.jar")
    cmd = (
        "cp -f /opt/module/mysql-connector-j-8.0.33.jar /opt/module/hive-3.1.3/lib/ && "
        "cp -f /opt/module/mysql-connector-j-8.0.33.jar /opt/module/spark-3.5.3/jars/ && "
        "rm -f /opt/module/hive-3.1.3/lib/log4j-slf4j-impl-*.jar && "
        "HGUAVA=$(ls /opt/module/hadoop-3.3.6/share/hadoop/common/lib/guava-*.jar | head -1); "
        "HG=$(basename $HGUAVA); "
        "for g in /opt/module/hive-3.1.3/lib/guava-*.jar; do [ -e \"$g\" ] && [ \"$(basename $g)\" != \"$HG\" ] && rm -f \"$g\"; done; "
        "cp -f $HGUAVA /opt/module/hive-3.1.3/lib/ && "
        "chmod +x /opt/module/hive-3.1.3/bin/* /opt/module/spark-3.5.3/bin/* 2>/dev/null || true"
    )
    code, out, err = sh(host, cmd)
    check(code, out, err, "master hive/spark/guava/mysql jar setup")
