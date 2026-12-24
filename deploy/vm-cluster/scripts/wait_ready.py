# -*- coding: utf-8 -*-
import sys, time
sys.path.insert(0, r'E:\vmware-csgo\scripts')
import vmctl

host = sys.argv[1] if len(sys.argv) > 1 else '192.168.29.128'
deadline = time.time() + int(sys.argv[2]) if len(sys.argv) > 2 else time.time() + 900
while time.time() < deadline:
    try:
        code, out, err = vmctl.run_remote(host, "hostname; cat /etc/csgo-vm-ready 2>/dev/null || echo NO_MARKER; uptime -p", timeout=8)
        print(time.strftime('%H:%M:%S'), 'OK', host, out.strip().replace('\n', ' | '), flush=True)
        if 'autoinstall-finished' in out:
            print('READY', flush=True)
            break
    except Exception as exc:
        print(time.strftime('%H:%M:%S'), 'wait', host, type(exc).__name__, str(exc)[:60], flush=True)
    time.sleep(12)
