# C2: Preserve the confirmed libsdmclient repair when stock407 blobs are regenerated.
import hashlib
from pathlib import Path
import struct

BAD = '4794c3ff96184fcaa8b3d2763cc7d7d2a9941b8cf5b418315ece6765aed319f3'
FIXED = '248e752b73f1efe437a253d88b83b89a9e4031d792547277243264e1a14eb51b'


def repair_phdr(data):
    if data[:6] != b'\x7fELF\x02\x01':
        raise ValueError('C2: libsdmclient must be ELF64 LE')
    phoff = struct.unpack_from('<Q', data, 32)[0]
    entsize, count = struct.unpack_from('<HH', data, 54)
    if entsize != 56 or not count or phoff + count * entsize > len(data):
        raise ValueError('C2: invalid ELF program-header table')
    phdrs = [struct.unpack_from('<IIQQQQQQ', data, phoff + i * entsize)
             for i in range(count)]
    entries = [(i, p) for i, p in enumerate(phdrs) if p[0] == 6]
    loads = [p for p in phdrs if p[0] == 1 and p[2] <= phoff
             and phoff + count * entsize <= p[2] + p[5]]
    if len(entries) != 1 or len(loads) != 1:
        raise ValueError('C2: expected one mapped PT_PHDR')
    index, ph = entries[0]
    segment = loads[0]
    expected = (segment[3] + phoff - segment[2], segment[4] + phoff - segment[2])
    if ph[2] != phoff or ph[5] != count * entsize:
        raise ValueError('C2: unexpected PT_PHDR offset or size')
    if ph[3:5] == expected:
        return data
    if hashlib.sha256(data).hexdigest() != BAD:
        raise ValueError('C2: unreviewed malformed libsdmclient; preserve it for review')
    result = bytearray(data)
    struct.pack_into('<QQ', result, phoff + index * entsize + 16, *expected)
    result = bytes(result)
    if hashlib.sha256(result).hexdigest() != FIXED:
        raise ValueError('C2: repaired ELF differs from the boot-confirmed file')
    return result


def stock407_sdmclient_fixup(ctx, file, file_path, **kwargs):
    if file.dst != 'vendor/lib64/libsdmclient.so':
        return
    path = Path(file_path)
    before = path.read_bytes()
    after = repair_phdr(before)
    if after != before:
        path.write_bytes(after)
