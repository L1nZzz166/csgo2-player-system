# -*- coding: utf-8 -*-
"""Paramiko helpers for the local VMware 3-node lab."""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

import paramiko

DEFAULT_USER = os.environ.get("VM_USER", "csgo")
DEFAULT_PASS = os.environ.get("VM_PASSWORD", "")


def _password(password):
    value = password or os.environ.get("VM_PASSWORD") or DEFAULT_PASS
    if not value:
        raise RuntimeError("请先设置环境变量 VM_PASSWORD（或传入 password）；仓库不保存 SSH 明文口令")
    return value


def connect(host, user=DEFAULT_USER, password=DEFAULT_PASS, timeout=15):
    password = _password(password)
    cli = paramiko.SSHClient()
    cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    cli.connect(host, 22, user, password, timeout=timeout, look_for_keys=False, allow_agent=False)
    return cli


def run(cli, cmd, timeout=600, get_pty=False):
    stdin, stdout, stderr = cli.exec_command(cmd, timeout=timeout, get_pty=get_pty)
    out = stdout.read().decode("utf-8", "replace")
    err = stderr.read().decode("utf-8", "replace")
    code = stdout.channel.recv_exit_status()
    return code, out, err


def run_remote(host, cmd, sudo=False, timeout=600, user=DEFAULT_USER, password=DEFAULT_PASS):
    password = _password(password)
    cli = connect(host, user, password)
    try:
        if sudo:
            cmd = "echo %s | sudo -S bash -c %s" % (password, shell_quote(cmd))
        return run(cli, cmd, timeout=timeout)
    finally:
        cli.close()


def shell_quote(text):
    return "'" + str(text).replace("'", "'\"'\"'") + "'"


def put(host, local, remote, user=DEFAULT_USER, password=DEFAULT_PASS):
    cli = connect(host, user, password)
    try:
        sftp = cli.open_sftp()
        sftp.put(str(local), str(remote))
        sftp.close()
    finally:
        cli.close()


def put_text(host, text, remote, user=DEFAULT_USER, password=DEFAULT_PASS):
    cli = connect(host, user, password)
    try:
        sftp = cli.open_sftp()
        with sftp.open(str(remote), "w") as fh:
            fh.write(text)
        sftp.close()
    finally:
        cli.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("host")
    ap.add_argument("cmd")
    ap.add_argument("--sudo", action="store_true")
    ap.add_argument("--timeout", type=int, default=600)
    args = ap.parse_args()
    code, out, err = run_remote(args.host, args.cmd, sudo=args.sudo, timeout=args.timeout)
    print(out, end="")
    if err:
        print(err, file=sys.stderr, end="")
    sys.exit(code)


if __name__ == "__main__":
    main()
