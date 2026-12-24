network:
  version: 2
  ethernets:
    __IFACE__:
      dhcp4: false
      addresses: [192.168.29.12/24]
      routes:
        - to: default
          via: 192.168.29.2
      nameservers:
        addresses: [192.168.29.2, 223.5.5.5]
