# -*- coding: utf-8 -*-
"""把刚装好的 Ubuntu 节点改成静态 IP + 主机名，并写 hosts/关闭 cloud-init 网络覆盖。"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vmctl

CONFIG_ROOT = Path(r"E:\vmware-csgo\configs")
ROLES = {
    "master": ("192.168.29.10", "csgo-master"),
    "slave1": ("192.168.29.11", "csgo-slave1"),
    "slave2": ("192.168.29.12", "csgo-slave2"),
}


def sudo(host, cmd, timeout=120):
    return vmctl.run_remote(host, cmd, sudo=True, timeout=timeout)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("current_ip")
    ap.add_argument("role", choices=list(ROLES))
    ap.add_argument("--skip-reboot", action="store_true")
    args = ap.parse_args()
    target_ip, hostname = ROLES[args.role]

    # 探测网卡名
    code, out, err = vmctl.run_remote(args.current_ip, "ip -o -4 route show default | awk '{print $5}' | head -1")
    iface = out.strip()
    print("current", args.current_ip, "iface", iface, "->", hostname, target_ip)
    if not iface:
        code, out, err = vmctl.run_remote(args.current_ip, "ls /sys/class/net | grep -v lo | head -1")
        iface = out.strip()
    assert iface, "cannot detect interface"

    netplan = (CONFIG_ROOT / args.role / "netplan.tpl").read_text(encoding="utf-8").replace("__IFACE__", iface)
    hosts = (CONFIG_ROOT / args.role / "hosts").read_text(encoding="utf-8")
    # write temp files then sudo install
    tmp = "/tmp/_csgo_%d" % int(time.time())
    vmctl.put_text(args.current_ip, netplan, tmp + ".netplan")
    vmctl.put_text(args.current_ip, hosts, tmp + ".hosts")
    cmds = [
        f"hostnamectl set-hostname {hostname}",
        f"echo {hostname} > /etc/hostname",
        f"install -m 644 {tmp}.hosts /etc/hosts",
        "mkdir -p /etc/cloud/cloud.cfg.d && echo 'network: {config: disabled}' > /etc/cloud/cloud.cfg.d/99-disable-network-config.cfg",
        "rm -f /etc/netplan/*.yaml",
        f"install -m 600 {tmp}.netplan /etc/netplan/01-csgo-static.yaml",
        "netplan generate",
        "rm -f %s.netplan %s.hosts" % (tmp, tmp),
        # 克隆出的节点共享 machine-id 会导致 DHCP 拿到同一个 IP，这里重新生成
        "rm -f /etc/machine-id /var/lib/dbus/machine-id && systemd-machine-id-setup",
        "rm -f /etc/ssh/ssh_host_* && ssh-keygen -A",
        # 确保 sudoers 免密（late-commands 正常时已存在，幂等兜底）
        "grep -q '^csgo ALL=(ALL) NOPASSWD:ALL' /etc/sudoers.d/csgo 2>/dev/null || { echo 'csgo ALL=(ALL) NOPASSWD:ALL' > /etc/sudoers.d/csgo; chmod 440 /etc/sudoers.d/csgo; }",
    ]
    for cmd in cmds:
        code, out, err = sudo(args.current_ip, cmd)
        if code != 0:
            print("CMD FAIL:", cmd, code, out[-300:], err[-300:])
    if args.skip_reboot:
        sudo(args.current_ip, "netplan apply", timeout=30)
        return
    print("rebooting...")
    try:
        vmctl.run_remote(args.current_ip, "sleep 1; reboot", sudo=True, timeout=10)
    except Exception as exc:
        print("reboot call:", type(exc).__name__)
    deadline = time.time() + 180
    while time.time() < deadline:
        time.sleep(5)
        try:
            code, out, err = vmctl.run_remote(target_ip, "hostname; hostname -I")
            print("READY", target_ip, out.strip().replace("\n", " | "))
            return
        except Exception as exc:
            print(time.strftime("%H:%M:%S"), "waiting", target_ip, type(exc).__name__)
    raise SystemExit("node did not come back on " + target_ip)


if __name__ == "__main__":
    main()
