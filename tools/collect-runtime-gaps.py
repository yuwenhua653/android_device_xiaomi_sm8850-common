#!/usr/bin/env python3
"""Read-only Myron thermal/SPMI/BTF capture; defaults to verified su root.

Run on the computer: python3 collect-runtime-gaps.py --root su
Grant Shell (UID 2000) superuser access in KernelSU Next on the phone.
Does not change thermal policy. Use --root none explicitly for partial evidence.
"""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import shlex
import struct
import subprocess
import zipfile

CHECKS = {
    'identity': 'id; uname -a; getprop ro.build.fingerprint; getprop ro.boot.hardware',
    'thermal-properties': "getprop | grep -i thermal",
    'thermal-config-selection': r'''for prop in persist.vendor.aes_whitebox.encrypt ro.boot.hwversion ro.bootmode; do
printf '[%s]\n' "$prop"
getprop "$prop"
done
printf '\n[thermal mode]\n'
cat /data/vendor/thermal/thermal-global-mode
for p in /vendor/etc/thermal-map.conf /vendor/etc/thermal-odm-map.conf /odm/etc/thermal-odm-map.conf /vendor/etc/thermal-region-map.conf /odm/etc/thermal-region-map.conf /data/vendor/thermal/config/*map*.conf; do
printf '\n[%s]\n' "$p"
if [ -e "$p" ] || [ -L "$p" ]; then
ls -ldZ "$p"
readlink -f "$p"
[ ! -f "$p" ] || sha256sum "$p"
else
printf 'ABSENT\n'
fi
done''',
    'thermal-runtime-files': r'''printf '[capture time / uptime]\n'
date
cat /proc/uptime
for pid in $(pidof mi_thermald); do
printf '\n[running executable pid=%s]\n' "$pid"
readlink /proc/$pid/exe
sha256sum /proc/$pid/exe
printf '[command line]\n'
tr '\000' ' ' < /proc/$pid/cmdline
printf '\n'
done
for p in /vendor/bin/mi_thermald /system/vendor/bin/mi_thermald /vendor/etc/init/hw/init.mi_thermald.rc /vendor/etc/thermal-normal.conf /odm/etc/thermal-normal.conf /vendor/etc/thermal-decrypt /data/vendor/thermal/decrypt.txt; do
printf '\n[%s]\n' "$p"
if [ -e "$p" ] || [ -L "$p" ]; then
ls -ldZ "$p"
readlink -f "$p"
[ ! -f "$p" ] || sha256sum "$p"
else
printf 'ABSENT\n'
fi
done
if [ -f /vendor/etc/init/hw/init.mi_thermald.rc ]; then
printf '\n[installed thermal init service]\n'
cat /vendor/etc/init/hw/init.mi_thermald.rc
fi''',
    'thermal-nodes': r'''for p in /sys/class/thermal/thermal_message/*; do
[ -f "$p" ] || continue
ls -lZ "$p"
printf '\n[%s]\n' "$p"
cat "$p"
done''',
    'thermal-zones': r'''for z in /sys/class/thermal/thermal_zone*; do
printf '\n[%s]\n' "$z"
cat "$z/type" "$z/temp"
done''',
    'thermal-daemon': r'''ps -AZ | grep -E 'mi_thermald|thermal|vpp|dspservice'
for pid in $(pidof mi_thermald); do
cat /proc/$pid/status
ls -lZ /proc/$pid/fd
for t in /proc/$pid/task/*; do
printf '\n[%s]\n' "$t"
cat "$t/comm" "$t/wchan" "$t/stack"
done
done''',
    'thermal-reports': r'''for p in /data/vendor/thermal/thermal.dump /data/vendor/thermal/last_thermal.dump /data/vendor/thermal/report.dump; do
printf '\n[%s]\n' "$p"
head -c 2097152 "$p"
done
ls -lZ /data/vendor/thermal /data/vendor/thermal/config
for p in /odm/etc/thermal*.conf /vendor/etc/thermal*.conf /data/vendor/thermal/config/*.conf; do
[ -f "$p" ] && sha256sum "$p"
done''',
    'spmi-binding': r'''for p in /sys/bus/spmi/devices/*; do
printf '\n[%s]\n' "$p"
ls -l "$p/driver" "$p/of_node"
cat "$p/uevent"
for n in name compatible reg status; do
[ -f "$p/of_node/$n" ] && od -An -tx1 "$p/of_node/$n"
done
done
cat /sys/kernel/debug/devices_deferred''',
    'kernel': 'dmesg',
    'logcat': 'logcat -b all -d -v threadtime -t 12000',
    'modules': 'cat /proc/modules; ls -l /sys/kernel/btf',
    'thermal-hal': 'dumpsys thermalservice',
}


def device_command(adb, command, root, binary=False):
    args = adb + ['exec-out' if binary else 'shell']
    # adb joins shell arguments; send one properly quoted remote command.
    remote = 'sh -c ' + shlex.quote(command)
    if root == 'su':
        remote = 'su -c ' + shlex.quote(remote)
    return args + [remote]


def validate_btf(data):
    if len(data) < 24:
        return 'BTF header missing (permission or capture failure)'
    magic, version, flags, hdr, toff, tlen, soff, slen = struct.unpack_from('<HBBIIIII', data)
    if magic != 0xeb9f or version != 1 or flags or hdr < 24:
        return 'Not a supported little-endian BTF v1 file'
    if not slen or hdr + max(toff + tlen, soff + slen) != len(data):
        return 'BTF section bounds do not match captured bytes'
    if data[hdr + soff] != 0:
        return 'BTF string table does not start with NUL'
    return None


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--adb', default='adb')
    p.add_argument('--serial')
    p.add_argument('--root', choices=['none', 'adb', 'su'], default='su',
                   help='default: su (allow Shell in KernelSU Next); adb explicitly restarts adbd as root; none opts into partial evidence')
    p.add_argument('--output', type=Path, default=Path.cwd())
    p.add_argument('--bugreport', action='store_true',
                   help='also request an Android bugreport (no root; may take several minutes)')
    a = p.parse_args()
    adb = [a.adb] + (['-s', a.serial] if a.serial else [])
    subprocess.run(adb + ['get-state'], check=True, timeout=20)
    if a.root == 'adb':
        subprocess.run(adb + ['root'], check=True, timeout=30)
        subprocess.run(adb + ['wait-for-device'], check=True, timeout=45)
    if a.root != 'none':
        print('Checking root; unlock phone and allow Shell (UID 2000) in KernelSU Next if prompted. Waiting up to 60 seconds.', flush=True)
        try:
            r = subprocess.run(device_command(adb, 'id -u', a.root), capture_output=True, timeout=60)
        except subprocess.TimeoutExpired:
            raise SystemExit('Root authorization timed out; nothing captured. Allow Shell in the root manager and retry.')
        if r.returncode or r.stdout.strip() != b'0':
            detail = (r.stdout + r.stderr).decode(errors='replace').strip()
            raise SystemExit('Root unavailable; nothing captured. Allow Shell in the root manager and retry. Details: ' + detail)
        print('Root verified: uid=0. Starting capture.', flush=True)
    else:
        print('Explicit non-root mode: thermal/kernel/BTF evidence may be unavailable.', flush=True)
    a.output.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    output = a.output / ('myron-runtime-gaps-' + stamp + '.zip')
    report = {'root_mode': a.root, 'root_preflight_verified': a.root != 'none', 'checks': {}}
    with zipfile.ZipFile(output, 'x', compression=zipfile.ZIP_DEFLATED) as z:
        checks = [(k + '.txt', v, False) for k, v in CHECKS.items()]
        checks += [('vmlinux.btf', 'cat /sys/kernel/btf/vmlinux', True)]
        for name, command, binary in checks:
            print('Collecting:', name, flush=True)
            try:
                r = subprocess.run(device_command(adb, command, a.root, binary),
                                   capture_output=True, timeout=45)
                result = {'returncode': r.returncode, 'bytes': len(r.stdout),
                          'permission_denied': any(marker in (r.stdout + r.stderr).lower()
                                                   for marker in (b'permission denied',
                                                                  b'operation not permitted'))}
                error = validate_btf(r.stdout) if binary else None
                if binary and (r.returncode or error):
                    result['error'] = error or 'Device command failed'
                    z.writestr(name + '.error.txt', r.stderr + b'\n' + str(result).encode())
                else:
                    z.writestr(name, r.stdout)
                    result['sha256'] = hashlib.sha256(r.stdout).hexdigest()
                    if r.stderr:
                        z.writestr(name + '.stderr.txt', r.stderr)
                report['checks'][name] = result
            except subprocess.TimeoutExpired:
                report['checks'][name] = {'error': 'timeout after 45 seconds'}
        z.writestr('capture-status.json', json.dumps(report, indent=2))
    print('Saved:', output)
    if a.bugreport:
        bugreport = a.output / ('myron-bugreport-' + stamp + '.zip')
        print('Requesting Android bugreport; keep the phone connected.', flush=True)
        try:
            r = subprocess.run(adb + ['bugreport', str(bugreport)], timeout=600)
            if r.returncode or not bugreport.is_file() or not zipfile.is_zipfile(bugreport):
                print('Bugreport unavailable or incomplete; the partial capture above is preserved.')
            else:
                print('Saved:', bugreport)
        except subprocess.TimeoutExpired:
            print('Bugreport timed out; the partial capture above is preserved.')
    print('Review before sharing: logs may contain network/device identifiers. No automatic upload.')


if __name__ == '__main__':
    main()
