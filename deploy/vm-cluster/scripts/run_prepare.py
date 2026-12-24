# -*- coding: utf-8 -*-
"""并行在 3 个节点上执行 apt 安装与目录准备。"""
import sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, r'E:\vmware-csgo\scripts')
import cluster_ops

tasks = [
    ('master', cluster_ops.NODES['master'], True),
    ('slave1', cluster_ops.NODES['slave1'], False),
    ('slave2', cluster_ops.NODES['slave2'], False),
]
with ThreadPoolExecutor(max_workers=3) as pool:
    futs = {pool.submit(cluster_ops.prepare, role, host, is_master): role for role, host, is_master in tasks}
    for fut in futs:
        role = futs[fut]
        try:
            fut.result()
            print('DONE', role, flush=True)
        except SystemExit as exc:
            print('FAILED', role, exc, flush=True)
