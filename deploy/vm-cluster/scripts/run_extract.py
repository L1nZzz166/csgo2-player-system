# -*- coding: utf-8 -*-
import sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, r'E:\vmware-csgo\scripts')
import cluster_ops

def node_job(role):
    host = cluster_ops.NODES[role]
    cluster_ops.extract_archive(host, role, 'jdk8.tar.gz', '/opt/module/jdk', 1)
    cluster_ops.extract_archive(host, role, 'hadoop-3.3.6.tar.gz', '/opt/module/hadoop-3.3.6', 1)
    if role == 'master':
        cluster_ops.extract_archive(host, role, 'apache-hive-3.1.3-bin.tar.gz', '/opt/module/hive-3.1.3', 1)
        cluster_ops.extract_archive(host, role, 'spark-3.5.3-bin-hadoop3.tgz', '/opt/module/spark-3.5.3', 1)
    print('EXTRACT_DONE', role, flush=True)

with ThreadPoolExecutor(max_workers=3) as pool:
    futs = [pool.submit(node_job, r) for r in ('master', 'slave1', 'slave2')]
    for f in futs:
        try:
            f.result()
        except SystemExit as e:
            print('FAILED', e, flush=True)
