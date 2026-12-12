#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Create a new read-only-by-convention directory view for extract-utils; never move the dump."""
import argparse
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__);p.add_argument('dump',type=Path);p.add_argument('view',type=Path);a=p.parse_args()
if a.view.exists():p.error('View already exists; choose a new directory')
parts={}
for name in ['vendor','odm','system','system_ext','product']:
 source=(a.dump/name).resolve()
 if name=='system' and (source/'system').is_dir():source=source/'system'
 if not source.is_dir():p.error('Missing partition directory: '+name)
 parts[name]=source
# Validate every source before creating the view.
a.view.mkdir(parents=True)
for name,source in parts.items():(a.view/name).symlink_to(source,target_is_directory=True)
print(a.view.resolve())
