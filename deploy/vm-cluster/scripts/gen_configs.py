# -*- coding: utf-8 -*-
import os
from pathlib import Path

MYSQL_PWD = os.environ.get('MYSQL_PASSWORD')
if not MYSQL_PWD:
    raise SystemExit('请先设置环境变量 MYSQL_PASSWORD（写入 OEM/集群配置用，仓库不保存明文口令）')
BASE = Path(r'E:\vmware-csgo\configs')
for p in list(BASE.glob('*')):
    if p.is_dir():
        for f in list(p.rglob('*')):
            if f.is_file():
                f.unlink()
        for d in sorted([x for x in p.rglob('*') if x.is_dir()], key=lambda x: -len(str(x))):
            d.rmdir()
        p.rmdir()

NODES = {
    'master': {'ip': '192.168.29.10', 'host': 'csgo-master'},
    'slave1': {'ip': '192.168.29.11', 'host': 'csgo-slave1'},
    'slave2': {'ip': '192.168.29.12', 'host': 'csgo-slave2'},
}
HOSTS = "127.0.0.1 localhost\n127.0.1.1 csgo-master\n192.168.29.10 csgo-master\n192.168.29.11 csgo-slave1\n192.168.29.12 csgo-slave2\n"
JDK = '/opt/module/jdk'
HADOOP_HOME = '/opt/module/hadoop-3.3.6'
HIVE_HOME = '/opt/module/hive-3.1.3'
SPARK_HOME = '/opt/module/spark-3.5.3'
DATA = '/opt/data'
# MYSQL_PWD 从环境变量 MYSQL_PASSWORD 读取（上面已校验非空）

core_site = f'''<?xml version="1.0" encoding="UTF-8"?>
<configuration>
  <property><name>fs.defaultFS</name><value>hdfs://csgo-master:9000</value></property>
  <property><name>hadoop.tmp.dir</name><value>{DATA}/hadoop/tmp</value></property>
  <property><name>hadoop.proxyuser.csgo.hosts</name><value>*</value></property>
  <property><name>hadoop.proxyuser.csgo.groups</name><value>*</value></property>
  <property><name>fs.trash.interval</name><value>0</value></property>
</configuration>
'''
hdfs_site = f'''<?xml version="1.0" encoding="UTF-8"?>
<configuration>
  <property><name>dfs.replication</name><value>2</value></property>
  <property><name>dfs.namenode.name.dir</name><value>file://{DATA}/hadoop/nn</value></property>
  <property><name>dfs.datanode.data.dir</name><value>file://{DATA}/hadoop/dn</value></property>
  <property><name>dfs.namenode.http-address</name><value>0.0.0.0:9870</value></property>
  <property><name>dfs.namenode.secondary.http-address</name><value>0.0.0.0:9868</value></property>
  <property><name>dfs.permissions.enabled</name><value>false</value></property>
  <property><name>dfs.namenode.datanode.registration.ip-hostname-check</name><value>false</value></property>
  <property><name>dfs.namenode.handler.count</name><value>10</value></property>
</configuration>
'''
def yarn_site(hostname):
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<configuration>
  <property><name>yarn.resourcemanager.hostname</name><value>csgo-master</value></property>
  <property><name>yarn.resourcemanager.address</name><value>csgo-master:8032</value></property>
  <property><name>yarn.resourcemanager.scheduler.address</name><value>csgo-master:8030</value></property>
  <property><name>yarn.resourcemanager.resource-tracker.address</name><value>csgo-master:8031</value></property>
  <property><name>yarn.resourcemanager.admin.address</name><value>csgo-master:8033</value></property>
  <property><name>yarn.resourcemanager.webapp.address</name><value>0.0.0.0:8088</value></property>
  <property><name>yarn.nodemanager.hostname</name><value>{hostname}</value></property>
  <property><name>yarn.nodemanager.webapp.address</name><value>0.0.0.0:8042</value></property>
  <property><name>yarn.nodemanager.aux-services</name><value>mapreduce_shuffle</value></property>
  <property><name>yarn.nodemanager.aux-services.mapreduce_shuffle.class</name><value>org.apache.hadoop.mapred.ShuffleHandler</value></property>
  <property><name>yarn.nodemanager.resource.memory-mb</name><value>2560</value></property>
  <property><name>yarn.nodemanager.resource.cpu-vcores</name><value>4</value></property>
  <property><name>yarn.scheduler.minimum-allocation-mb</name><value>256</value></property>
  <property><name>yarn.scheduler.maximum-allocation-mb</name><value>2304</value></property>
  <property><name>yarn.nodemanager.vmem-check-enabled</name><value>false</value></property>
  <property><name>yarn.nodemanager.pmem-check-enabled</name><value>false</value></property>
  <property><name>yarn.nodemanager.disk-health-checker.min-healthy-disks</name><value>0.0</value></property>
  <property><name>yarn.nodemanager.local-dirs</name><value>{DATA}/hadoop/yarn/local</value></property>
  <property><name>yarn.nodemanager.log-dirs</name><value>{DATA}/hadoop/yarn/logs</value></property>
  <property><name>yarn.application.classpath</name><value>{HADOOP_HOME}/etc/hadoop,{HADOOP_HOME}/share/hadoop/common/*,{HADOOP_HOME}/share/hadoop/common/lib/*,{HADOOP_HOME}/share/hadoop/hdfs/*,{HADOOP_HOME}/share/hadoop/hdfs/lib/*,{HADOOP_HOME}/share/hadoop/yarn/*,{HADOOP_HOME}/share/hadoop/yarn/lib/*,{HADOOP_HOME}/share/hadoop/mapreduce/*,{HADOOP_HOME}/share/hadoop/mapreduce/lib/*</value></property>
</configuration>
'''
capacity = '''<?xml version="1.0"?>
<configuration>
  <property><name>yarn.scheduler.capacity.maximum-applications</name><value>10000</value></property>
  <property><name>yarn.scheduler.capacity.maximum-am-resource-percent</name><value>0.5</value></property>
  <property><name>yarn.scheduler.capacity.resource-calculator</name><value>org.apache.hadoop.yarn.util.resource.DominantResourceCalculator</value></property>
</configuration>
'''
mapred_site = f'''<?xml version="1.0" encoding="UTF-8"?>
<configuration>
  <property><name>mapreduce.framework.name</name><value>yarn</value></property>
  <property><name>yarn.app.mapreduce.am.env</name><value>HADOOP_MAPRED_HOME={HADOOP_HOME}</value></property>
  <property><name>mapreduce.map.env</name><value>HADOOP_MAPRED_HOME={HADOOP_HOME}</value></property>
  <property><name>mapreduce.reduce.env</name><value>HADOOP_MAPRED_HOME={HADOOP_HOME}</value></property>
  <property><name>mapreduce.application.classpath</name><value>{HADOOP_HOME}/share/hadoop/mapreduce/*,{HADOOP_HOME}/share/hadoop/mapreduce/lib/*,{HADOOP_HOME}/share/hadoop/common/*,{HADOOP_HOME}/share/hadoop/common/lib/*,{HADOOP_HOME}/share/hadoop/hdfs/*,{HADOOP_HOME}/share/hadoop/hdfs/lib/*,{HADOOP_HOME}/share/hadoop/yarn/*,{HADOOP_HOME}/share/hadoop/yarn/lib/*</value></property>
</configuration>
'''
hadoop_env = f'''export JAVA_HOME={JDK}
export HADOOP_HOME={HADOOP_HOME}
export HADOOP_CONF_DIR={HADOOP_HOME}/etc/hadoop
export HADOOP_LOG_DIR={DATA}/logs/hadoop
export HADOOP_PID_DIR={DATA}/pids
export HDFS_NAMENODE_USER=csgo
export HDFS_DATANODE_USER=csgo
export HDFS_SECONDARYNAMENODE_USER=csgo
export YARN_RESOURCEMANAGER_USER=csgo
export YARN_NODEMANAGER_USER=csgo
export HADOOP_HEAPSIZE_MAX=512m
export HDFS_NAMENODE_OPTS="-Xmx512m"
export HDFS_DATANODE_OPTS="-Xmx384m"
export HDFS_SECONDARYNAMENODE_OPTS="-Xmx256m"
export YARN_RESOURCEMANAGER_OPTS="-Xmx384m"
export YARN_NODEMANAGER_OPTS="-Xmx256m"
'''
profile = f'''# CS：GO2玩家系统 3 节点环境变量
export JAVA_HOME={JDK}
export HADOOP_HOME={HADOOP_HOME}
export HADOOP_CONF_DIR={HADOOP_HOME}/etc/hadoop
export HADOOP_LOG_DIR={DATA}/logs/hadoop
export HADOOP_PID_DIR={DATA}/pids
export HIVE_HOME={HIVE_HOME}
export HIVE_CONF_DIR={HIVE_HOME}/conf
export SPARK_HOME={SPARK_HOME}
export SPARK_CONF_DIR={SPARK_HOME}/conf
export PYSPARK_PYTHON=/usr/bin/python3
export PYSPARK_DRIVER_PYTHON=/usr/bin/python3
export PATH={JDK}/bin:{HADOOP_HOME}/bin:{HADOOP_HOME}/sbin:{HIVE_HOME}/bin:{SPARK_HOME}/bin:$PATH
'''
spark_env = f'''export JAVA_HOME={JDK}
export HADOOP_HOME={HADOOP_HOME}
export HADOOP_CONF_DIR={HADOOP_HOME}/etc/hadoop
export YARN_CONF_DIR={HADOOP_HOME}/etc/hadoop
export SPARK_HOME={SPARK_HOME}
export SPARK_CONF_DIR={SPARK_HOME}/conf
export SPARK_LOG_DIR={DATA}/logs/spark
export SPARK_PID_DIR={DATA}/pids
export PYSPARK_PYTHON=/usr/bin/python3
export PYSPARK_DRIVER_PYTHON=/usr/bin/python3
'''
spark_defaults = f'''spark.master yarn
spark.submit.deployMode client
spark.driver.memory 768m
spark.driver.memoryOverhead 256m
spark.executor.memory 1g
spark.executor.memoryOverhead 384m
spark.executor.cores 1
spark.executor.instances 2
spark.yarn.am.memory 512m
spark.yarn.am.cores 1
spark.sql.shuffle.partitions 8
spark.sql.adaptive.enabled true
spark.sql.adaptive.coalescePartitions.enabled true
spark.serializer org.apache.spark.serializer.KryoSerializer
spark.sql.sources.partitionOverwriteMode dynamic
spark.eventLog.enabled false
spark.hadoop.fs.defaultFS hdfs://csgo-master:9000
spark.sql.hive.metastore.version 3.1.3
spark.sql.hive.metastore.jars path
spark.sql.hive.metastore.jars.path file://{HIVE_HOME}/lib/*.jar
'''
hive_site = f'''<?xml version="1.0" encoding="UTF-8"?>
<configuration>
  <property><name>javax.jdo.option.ConnectionURL</name><value>jdbc:mysql://csgo-master:3306/hive_meta?createDatabaseIfNotExist=true&amp;useSSL=false&amp;allowPublicKeyRetrieval=true&amp;characterEncoding=UTF-8&amp;serverTimezone=Asia/Shanghai</value></property>
  <property><name>javax.jdo.option.ConnectionDriverName</name><value>com.mysql.cj.jdbc.Driver</value></property>
  <property><name>javax.jdo.option.ConnectionUserName</name><value>root</value></property>
  <property><name>javax.jdo.option.ConnectionPassword</name><value>{MYSQL_PWD}</value></property>
  <property><name>hive.metastore.warehouse.dir</name><value>/user/hive/warehouse</value></property>
  <property><name>hive.exec.scratchdir</name><value>/user/hive/tmp</value></property>
  <property><name>hive.exec.local.scratchdir</name><value>{DATA}/hive/tmp</value></property>
  <property><name>hive.metastore.schema.verification</name><value>false</value></property>
  <property><name>datanucleus.schema.autoCreateAll</name><value>true</value></property>
  <property><name>hive.metastore.event.db.notification.api.auth</name><value>false</value></property>
  <property><name>hive.metastore.uris</name><value>thrift://csgo-master:9083</value></property>
  <property><name>hive.server2.thrift.port</name><value>10000</value></property>
  <property><name>hive.server2.enable.doAs</name><value>false</value></property>
  <property><name>hive.exec.mode.local.auto</name><value>false</value></property>
  <property><name>hive.exec.dynamic.partition</name><value>true</value></property>
  <property><name>hive.exec.dynamic.partition.mode</name><value>nonstrict</value></property>
  <property><name>hive.cli.print.header</name><value>true</value></property>
  <property><name>hive.cli.print.current.db</name><value>true</value></property>
</configuration>
'''
hive_env = f'''export JAVA_HOME={JDK}
export HADOOP_HOME={HADOOP_HOME}
export HIVE_HOME={HIVE_HOME}
export HIVE_CONF_DIR={HIVE_HOME}/conf
export HIVE_AUX_JARS_PATH={HIVE_HOME}/lib
export HADOOP_HEAPSIZE=512
export HIVE_METASTORE_OPTS="-Xmx512m"
export HADOOP_CLIENT_OPTS="-Xmx512m $HADOOP_CLIENT_OPTS"
'''
netplan_tpl = '''network:
  version: 2
  ethernets:
    {iface}:
      dhcp4: false
      addresses: [{ip}/24]
      routes:
        - to: default
          via: 192.168.29.2
      nameservers:
        addresses: [192.168.29.2, 223.5.5.5]
'''
for key, info in NODES.items():
    d = BASE / key / 'hadoop'
    d.mkdir(parents=True, exist_ok=True)
    (BASE / key / 'hosts').write_text(HOSTS, encoding='utf-8')
    (BASE / key / 'profile.sh').write_text(profile, encoding='utf-8')
    (BASE / key / 'netplan.tpl').write_text(netplan_tpl.replace('{iface}', '__IFACE__').replace('{ip}', info['ip']), encoding='utf-8')
    (d / 'core-site.xml').write_text(core_site, encoding='utf-8')
    (d / 'hdfs-site.xml').write_text(hdfs_site, encoding='utf-8')
    (d / 'yarn-site.xml').write_text(yarn_site(info['host']), encoding='utf-8')
    (d / 'capacity-scheduler.xml').write_text(capacity, encoding='utf-8')
    (d / 'mapred-site.xml').write_text(mapred_site, encoding='utf-8')
    (d / 'hadoop-env.sh').write_text(hadoop_env, encoding='utf-8')
    if key == 'master':
        (d / 'workers').write_text('csgo-slave1\ncsgo-slave2\n', encoding='utf-8')
        m = BASE / key / 'hive'
        m.mkdir(exist_ok=True)
        (m / 'hive-site.xml').write_text(hive_site, encoding='utf-8')
        (m / 'hive-env.sh').write_text(hive_env, encoding='utf-8')
        s = BASE / key / 'spark'
        s.mkdir(exist_ok=True)
        (s / 'spark-env.sh').write_text(spark_env, encoding='utf-8')
        (s / 'spark-defaults.conf').write_text(spark_defaults, encoding='utf-8')
        (s / 'hive-site.xml').write_text(hive_site, encoding='utf-8')
print('configs generated at', BASE)
