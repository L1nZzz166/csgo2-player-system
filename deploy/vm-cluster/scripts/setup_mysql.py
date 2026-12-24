# -*- coding: utf-8 -*-
import sys, time
sys.path.insert(0, r'E:\vmware-csgo\scripts')
import cluster_ops, vmctl

host = cluster_ops.NODES['master']
# tuning config
cnf = """[mysqld]
bind-address = 127.0.0.1
innodb_buffer_pool_size = 256M
performance_schema = OFF
max_connections = 50
skip-log-bin
"""
cluster_ops.sudo_write(host, cnf, "/etc/mysql/conf.d/csgo.cnf", "644")

code, out, err = cluster_ops.sudo(host, "systemctl enable mysql >/dev/null 2>&1; systemctl restart mysql; sleep 3; systemctl is-active mysql")
print("mysql service:", out.strip(), err.strip())
if out.strip() != "active":
    print(cluster_ops.sudo(host, "journalctl -u mysql -n 30 --no-pager")[1])
    raise SystemExit(1)

sql = """ALTER USER 'root'@'localhost' IDENTIFIED WITH mysql_native_password BY 'CHANGE_ME_STRONG_PASSWORD';
CREATE USER IF NOT EXISTS 'root'@'%' IDENTIFIED WITH mysql_native_password BY 'CHANGE_ME_STRONG_PASSWORD';
ALTER USER 'root'@'%' IDENTIFIED WITH mysql_native_password BY 'CHANGE_ME_STRONG_PASSWORD';
GRANT ALL PRIVILEGES ON *.* TO 'root'@'%' WITH GRANT OPTION;
CREATE DATABASE IF NOT EXISTS hive_meta CHARACTER SET latin1 COLLATE latin1_bin;
CREATE DATABASE IF NOT EXISTS csgo_dw CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci;
CREATE USER IF NOT EXISTS 'csgo'@'%' IDENTIFIED WITH mysql_native_password BY 'CHANGE_ME_STRONG_PASSWORD';
CREATE USER IF NOT EXISTS 'csgo'@'localhost' IDENTIFIED WITH mysql_native_password BY 'CHANGE_ME_STRONG_PASSWORD';
GRANT ALL PRIVILEGES ON *.* TO 'csgo'@'%' WITH GRANT OPTION;
GRANT ALL PRIVILEGES ON *.* TO 'csgo'@'localhost' WITH GRANT OPTION;
FLUSH PRIVILEGES;
"""
vmctl.put_text(host, sql, '/tmp/init_mysql.sql')
code, out, err = cluster_ops.sudo(host, "mysql -uroot < /tmp/init_mysql.sql")
print("init sql rc", code, out, err)
if code != 0:
    raise SystemExit(1)
code, out, err = cluster_ops.sudo(host, "mysql -uroot -pCHANGE_ME_STRONG_PASSWORD -e 'SHOW DATABASES;'")
print(out, err)
