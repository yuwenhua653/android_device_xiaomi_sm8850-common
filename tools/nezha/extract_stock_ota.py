#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Extract selected full-OTA partitions from a local Xiaomi ZIP; never flash.

Supports the observed payload v2 REPLACE / REPLACE_BZ / REPLACE_XZ operations.
Schema: LineageOS/android_system_update_engine update_metadata.proto.
Operation and complete partition SHA-256 hashes are verified. This is not an
OEM signature verifier, and it does not claim to validate the whole ZIP CRC.
"""
import argparse
import bz2
import collections
import hashlib
import json
import lzma
import struct
import zipfile
from pathlib import Path


def fields(data):
    pos = 0
    result = collections.defaultdict(list)

    def varint():
        nonlocal pos
        value = 0
        for shift in range(0, 70, 7):
            if pos >= len(data):
                raise ValueError('Truncated protobuf')
            byte = data[pos]
            pos += 1
            value |= (byte & 127) << shift
            if byte < 128:
                return value
        raise ValueError('Invalid varint')

    while pos < len(data):
        key = varint()
        tag, wire = key >> 3, key & 7
        if not tag:
            raise ValueError('Invalid field number')
        if wire == 0:
            value = varint()
        elif wire in (1, 2, 5):
            size = varint() if wire == 2 else (8 if wire == 1 else 4)
            value = data[pos:pos + size]
            pos += size
            if pos > len(data):
                raise ValueError('Truncated protobuf value')
        else:
            raise ValueError(f'Unsupported protobuf wire type: {wire}')
        result[tag].append(value)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ota', type=Path)
    parser.add_argument('output', type=Path, help='New output directory')
    parser.add_argument('--partitions', nargs='+', default=[
        'boot', 'init_boot', 'vendor_boot', 'dtbo', 'system_dlkm', 'vendor_dlkm'])
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Output already exists; choose a new directory.')
    # C2: Refuse any other stock revision before producing migration inputs.
    with args.ota.open('rb') as stream:
        if hashlib.file_digest(stream, 'md5').hexdigest() != '5d0985edfa844d226ed595df9590bbde':
            parser.error('Expected the verified OS4.0.7.0.XPACNXM full OTA.')
    with zipfile.ZipFile(args.ota) as archive:
        payload = archive.getinfo('payload.bin')
        if payload.compress_type != zipfile.ZIP_STORED or payload.flag_bits & 1:
            parser.error('Expected an unencrypted, ZIP_STORED payload.bin.')
        metadata = archive.read('META-INF/com/android/metadata').decode()
    if 'pre-device=nezha' not in metadata.splitlines():
        parser.error('OTA metadata does not identify nezha.')
    with args.ota.open('rb') as source:
        source.seek(payload.header_offset)
        local = source.read(30)
        if local[:4] != b'PK\x03\x04':
            raise ValueError('Invalid ZIP local header')
        name_size, extra_size = struct.unpack_from('<HH', local, 26)
        payload_start = payload.header_offset + 30 + name_size + extra_size
        source.seek(payload_start)
        magic, version, manifest_size, signature_size = struct.unpack('>4sQQI', source.read(24))
        if magic != b'CrAU' or version != 2 or manifest_size > 64 * 1024 * 1024:
            raise ValueError('Unsupported payload header')
        manifest = fields(source.read(manifest_size))
        data_start = payload_start + 24 + manifest_size + signature_size
        block_size = manifest.get(3, [4096])[0]
        partitions = {}
        for raw in manifest[13]:
            p = fields(raw)
            name = p[1][0].decode()
            if not name or any(c not in 'abcdefghijklmnopqrstuvwxyz0123456789_-' for c in name):
                raise ValueError('Unsafe partition name')
            partitions[name] = p
        missing = set(args.partitions) - partitions.keys()
        if missing:
            parser.error('Missing partitions: ' + ', '.join(sorted(missing)))
        args.output.mkdir(parents=True)
        (args.output/'ota-metadata.txt').write_text(metadata)
        report = {}
        for name in dict.fromkeys(args.partitions):
            partition = partitions[name]
            new_info = fields(partition[7][0])
            size, expected = new_info[1][0], new_info[2][0]
            temp = args.output/(name + '.img.partial')
            with temp.open('wb') as dest:
                dest.truncate(size)
                for raw in partition[8]:
                    op = fields(raw)
                    kind = op[1][0]
                    if kind not in (0, 1, 8):
                        raise ValueError(f'{name}: unsupported operation {kind}')
                    offset, length = op.get(2, [0])[0], op.get(3, [0])[0]
                    if length > 64 * 1024 * 1024 or data_start + offset + length > payload_start + payload.file_size:
                        raise ValueError('Invalid operation data range')
                    source.seek(data_start + offset)
                    blob = source.read(length)
                    if len(blob) != length or hashlib.sha256(blob).digest() != op[8][0]:
                        raise ValueError(f'{name}: operation hash mismatch')
                    extents = [fields(x) for x in op[6]]
                    total = sum(e[2][0] * block_size for e in extents)
                    if total > 64 * 1024 * 1024:
                        raise ValueError('Operation exceeds supported decoded size')
                    if kind == 8:
                        decoder = lzma.LZMADecompressor()
                        blob = decoder.decompress(blob, max_length=total + 1)
                        if not decoder.eof:
                            raise ValueError('Invalid XZ operation size')
                    elif kind == 1:
                        decoder = bz2.BZ2Decompressor()
                        blob = decoder.decompress(blob, max_length=total + 1)
                        if not decoder.eof:
                            raise ValueError('Invalid BZ2 operation size')
                    if len(blob) != total:
                        raise ValueError('Decoded size does not match extents')
                    consumed = 0
                    for e in extents:
                        start, count = e[1][0] * block_size, e[2][0] * block_size
                        if start + count > size:
                            raise ValueError('Extent outside partition')
                        dest.seek(start)
                        dest.write(blob[consumed:consumed + count])
                        consumed += count
            with temp.open('rb') as image:
                actual = hashlib.file_digest(image, 'sha256').digest()
            if actual != expected:
                raise ValueError(f'{name}: final partition hash mismatch')
            temp.rename(args.output/(name + '.img'))
            report[name] = {'size': size, 'sha256': actual.hex()}
            (args.output/'verified-partitions.json').write_text(json.dumps(report, indent=2))
            print(f'{name}: SHA-256 verified', flush=True)


if __name__ == '__main__':
    main()
