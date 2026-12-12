#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Reproduce prebuilt inputs from the verified stock407 images; never flash."""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('images', type=Path, help='Directory containing extracted stock407 partition images')
p.add_argument('output', type=Path, help='New directory for nezha-kernel inputs')
a = p.parse_args()
images, output = a.images.resolve(), a.output.resolve()
tools_dir = Path(__file__).resolve().parent
expected = json.loads((tools_dir / 'stock407-sha256.json').read_text())
names = ['boot.img', 'init_boot.img', 'vendor_boot.img', 'dtbo.img',
         'system_dlkm.img', 'vendor_dlkm.img']
if output.exists():
    p.error('Output already exists; select a new directory.')
if not shutil.which('fsck.erofs'):
    p.error('fsck.erofs from erofs-utils is required for stock DLKM images.')
for name in names:
    with (images/name).open('rb') as f:
        digest = hashlib.file_digest(f, 'sha256').hexdigest()
    if digest != expected[name]:
        p.error(f'{name}: does not match the verified stock407 partition hashes.')

output.parent.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory(prefix='nezha-prebuilts-', dir=output.parent) as tmp:
    work = Path(tmp)
    (work/'images').symlink_to(images, target_is_directory=True)
    subprocess.run([sys.executable, str(tools_dir / 'inspect_images.py'), str(work)], check=True)
    result = work/'result'
    result.mkdir()
    (result/'dtb').mkdir()
    shutil.copy2(work/'unpacked/boot/kernel', result/'kernel')
    shutil.copy2(work/'unpacked/vendor_boot/dtb', result/'dtb/dtb.img')
    shutil.copy2(images/'dtbo.img', result/'dtbo.img')
    shutil.copytree(work/'unpacked/vendor_boot/ramdisk-0/lib/modules', result/'vendor_ramdisk')
    for name in ['system_dlkm', 'vendor_dlkm']:
        dest = work/name
        dest.mkdir()
        subprocess.run(['fsck.erofs', '--extract=' + str(dest), '--no-preserve-owner',
                        str(images/(name+'.img'))], check=True, capture_output=True, text=True)
        modules = dest/'lib/modules'
        if not list(modules.rglob('*.ko')) or not list(modules.rglob('modules.load')):
            raise RuntimeError(f'{name}: module extraction was incomplete')
        shutil.copytree(modules, result/name, symlinks=True)
    # Module counts exclude duplicate files in flatten/.
    for folder, count in [('vendor_ramdisk', 471), ('vendor_dlkm', 404), ('system_dlkm', 103)]:
        found = len(list((result/folder).rglob('*.ko')))
        if found != count:
            raise RuntimeError(f'{folder}: expected {count} modules, got {found}')
    (result/'README.txt').write_text(
        'Prebuilts extracted from stock407; image hashes verified against OTA manifest.\n'
        'Matching kernel headers are NOT included or reconstructed.\n'
        'Not a flashable package. See the bring-up README.\n')
    result.rename(output)
print(f'Prepared stock407 prebuilts: {output}')
