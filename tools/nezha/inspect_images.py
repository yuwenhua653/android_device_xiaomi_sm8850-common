# SPDX-License-Identifier: Apache-2.0
import ctypes,ctypes.util,gzip,hashlib,json,struct
from os import environ
from pathlib import Path
import argparse
parser=argparse.ArgumentParser(description="Inspect the known LOS boot v4 images; no flashing.")
parser.add_argument("work",type=Path,help="Directory containing images/boot.img, init_boot.img and vendor_boot.img")
root=parser.parse_args().work.resolve()
out=root/'unpacked';out.mkdir(exist_ok=True)
def align(n,p):return (n+p-1)//p*p
def decomp(b):
 if b[:2]==b'\x1f\x8b':return gzip.decompress(b)
 if b[:4]==b'\x02\x21\x4c\x18':
  lib=ctypes.CDLL(environ.get('LZ4_LIBRARY') or ctypes.util.find_library('lz4'));lib.LZ4_decompress_safe.argtypes=[ctypes.c_char_p,ctypes.c_void_p,ctypes.c_int,ctypes.c_int];lib.LZ4_decompress_safe.restype=ctypes.c_int
  pos=4;parts=[]
  while pos+4<=len(b):
   n=struct.unpack_from('<I',b,pos)[0];pos+=4
   if n==0:break
   assert pos+n<=len(b)
   dst=ctypes.create_string_buffer(8*1024*1024)
   count=lib.LZ4_decompress_safe(b[pos:pos+n],dst,n,len(dst));assert count>=0
   parts.append(dst.raw[:count]);pos+=n
  return b''.join(parts)
 if b.startswith(b'070701'):return b
 raise ValueError('Unsupported ramdisk '+b[:8].hex())
def cpio(b,d):
 d.mkdir(parents=True,exist_ok=True);pos=0;listing=[]
 while pos+110<=len(b):
  if b[pos:pos+6] not in (b'070701',b'070702'):
   if not b[pos:].strip(b'\0'):break
   raise ValueError('Bad CPIO')
  h=[int(b[pos+6+i*8:pos+14+i*8],16) for i in range(13)];mode=h[1];size=h[6];ns=h[11]
  name=b[pos+110:pos+110+ns-1].decode();pos=align(pos+110+ns,4);data=b[pos:pos+size];pos=align(pos+size,4)
  if name=='TRAILER!!!':break
  p=Path(name);assert not p.is_absolute() and '..' not in p.parts
  listing.append({'path':name,'mode':oct(mode),'size':size})
  dest=d/p
  if mode & 0o170000==0o100000:dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(data)
  elif mode & 0o170000==0o120000:listing[-1]['symlink_target']=data.decode(errors='replace')
 (d/'cpio-index.json').write_text(json.dumps(listing,indent=2))
info={}
for n in ['boot','init_boot','vendor_boot']:
 b=(root/'images'/f'{n}.img').read_bytes();d=out/n;d.mkdir(exist_ok=True)
 r={'sha256':hashlib.sha256(b).hexdigest(),'image_size':len(b)}
 if b[:8]==b'ANDROID!':
  ks,rs,os,hs=struct.unpack_from('<4I',b,8);v=struct.unpack_from('<I',b,40)[0];assert v in [3,4]
  r.update(header_version=v,kernel_size=ks,ramdisk_size=rs,os_version_raw=os,header_size=hs,cmdline=b[44:1580].split(b'\0')[0].decode())
  if ks:(d/'kernel').write_bytes(b[4096:4096+ks])
  if rs:cpio(decomp(b[4096+align(ks,4096):4096+align(ks,4096)+rs]),d/'ramdisk')
 else:
  assert b[:8]==b'VNDRBOOT'
  v,p,ka,ra,rs=struct.unpack_from('<5I',b,8);hs,ds=struct.unpack_from('<2I',b,2096)
  ts,tn,tes,cs=struct.unpack_from('<4I',b,2112);assert v==4
  r.update(header_version=v,page_size=p,ramdisk_size=rs,header_size=hs,dtb_size=ds,cmdline=b[28:2076].split(b'\0')[0].decode(),ramdisk_entries=tn)
  ro=align(hs,p);do=ro+align(rs,p);to=do+align(ds,p);co=to+align(ts,p)
  (d/'dtb').write_bytes(b[do:do+ds]);(d/'bootconfig').write_bytes(b[co:co+cs]);r['bootconfig']=b[co:co+cs].decode(errors='replace')
  r['fragments']=[]
  for i in range(tn):
   ent=b[to+i*tes:to+(i+1)*tes];sz,off,typ=struct.unpack_from('<3I',ent);name=ent[12:44].split(b'\0')[0].decode()
   r['fragments'].append(dict(size=sz,offset=off,type=typ,name=name))
   cpio(decomp(b[ro+off:ro+off+sz]),d/f'ramdisk-{i}')
 info[n]=r
(root/'boot-evidence.json').write_text(json.dumps(info,indent=2));print(json.dumps(info,indent=2))
