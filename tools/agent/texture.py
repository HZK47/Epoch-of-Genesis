"""Create original 16x16 pixel-art starter textures; inspect PNG structure."""
import argparse
import json
from pathlib import Path
import struct
import zlib

ROOT = Path(__file__).resolve().parents[2]
SIZE = 16
TRANSPARENT = (0,0,0,0)
# Original, hand-tuned ramps, ordered dark to light. Do not sample third-party art.
PALETTES = {
    'copper': ('39282a','69413a','a85d40','d98b56','f6c38b'),
    'verdigris': ('173735','315e52','52967d','83c2a3','c6e7ca'),
    'amethyst': ('352a48','594268','885fa2','b68ad3','ead0ef'),
    'steel': ('282d34','49515c','75818c','aab5bc','dce1de'),
    'gold': ('48341d','8a5f26','c9933d','edc45e','fff0ad'),
    'azure': ('183348','285878','408caf','83c5de','d3eff4'),
}
STONE = ('454548','55565a','66676a','757678','858589')
# Sprite geometry, composed at native resolution, not downscaled from a render.
# Original compact ingot geometry, independently authored as a bootstrap starter.
# It reflects the owner's later preferred EOG ingot example, not finished art.
INGOT = (
'................','................','................','................',
'......44444.....','.....4333334....','....433333324...',
'...43333332224..','..433332222221..','..333222222211..',
'..122222221110..','...1111111100...','....0000000.....',
'................','................','................')
CRYSTAL = (
'................','.......4........','......434.......','.....43324......',
'.....43224......','....4332224.....','....4322224.....','...433222114....',
'...432221114....','...332211110....','....3211110.....','....321110......',
'.....2110.......','......10........','................','................')


def rgba(code):
    return tuple(bytes.fromhex(code))+(255,)


def draw(kind, palette):
    ramp=[rgba(c) for c in PALETTES[palette]]
    stone=[rgba(c) for c in STONE]
    if kind in ('ingot','crystal'):
        rows=INGOT if kind=='ingot' else CRYSTAL
        assert len(rows)==16 and all(len(row)==16 for row in rows)
        return [[TRANSPARENT if ch=='.' else ramp[int(ch)] for ch in row] for row in rows]
    # Coherent repeating clusters: no independent random speckle.
    pixels=[[stone[2] for _ in range(16)] for _ in range(16)]
    if kind=='ore':
        for cx,cy in ((2,2),(9,1),(14,7),(5,9),(11,13),(1,14)):
            for dx,dy,v in ((0,0,1),(1,0,1),(0,1,3),(1,1,3),(2,1,2),(1,2,4)):
                pixels[(cy+dy)%16][(cx+dx)%16]=stone[v]
        for cx,cy in ((3,4),(10,8),(13,2),(4,13)):
            for dx,dy,v in ((0,-1,4),(1,-1,3),(-1,0,3),(0,0,3),(1,0,2),(-1,1,1),(0,1,2),(1,1,0),(0,2,0)):
                pixels[(cy+dy)%16][(cx+dx)%16]=ramp[v]
    elif kind=='tile':
        for y in range(16):
            for x in range(16):
                xx=(x+(4 if y>=8 else 0))%8; yy=y%8
                pixels[y][x]=ramp[0 if xx==7 or yy==7 else 3 if xx==0 or yy==0 else 1 if xx==6 or yy==6 else 2]
    elif kind=='machine':
        for y in range(16):
            for x in range(16):
                pixels[y][x]=ramp[0 if x==15 or y==15 else 4 if x==0 or y==0 else 1 if x in (1,14) or y in (1,14) else 2]
        for y in range(4,12):
            for x in range(4,12):
                pixels[y][x]=ramp[0 if x in (4,11) or y in (4,11) else 3 if y in (6,9) else 1]
        for x,y in ((2,2),(13,2),(2,13),(13,13)):
            pixels[y][x]=ramp[4]
    return pixels


def chunk(kind, data):
    return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)


def encode(pixels):
    data=b''.join(b'\0'+bytes(c for pixel in row for c in pixel) for row in pixels)
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',SIZE,SIZE,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(data,9))+chunk(b'IEND',b'')


def inspect(path, expected=16):
    data=path.read_bytes()
    if data[:8]!=b'\x89PNG\r\n\x1a\n': raise ValueError('Invalid PNG signature')
    i=8; header=None; idat=[]; ended=False
    while i+12<=len(data):
        size=struct.unpack('>I',data[i:i+4])[0]; kind=data[i+4:i+8]; end=i+12+size
        if end>len(data): raise ValueError('Truncated PNG')
        payload=data[i+8:end-4]
        if zlib.crc32(kind+payload)&0xffffffff != struct.unpack('>I',data[end-4:end])[0]: raise ValueError('PNG CRC mismatch')
        if i==8 and kind!=b'IHDR': raise ValueError('Missing first IHDR')
        if kind==b'IHDR': header=struct.unpack('>IIBBBBB',payload)
        if kind==b'IDAT': idat.append(payload)
        if kind==b'IEND': ended=True; i=end; break
        i=end
    if not header or not idat or not ended or i!=len(data): raise ValueError('Incomplete PNG')
    w,h,depth,color,compression,filter_method,interlace=header
    if (w,h)!=(expected,expected): raise ValueError(f'Expected {expected}x{expected}, got {w}x{h}')
    if (depth,color,compression,filter_method,interlace)!=(8,6,0,0,0): raise ValueError('Starter validator requires noninterlaced 8-bit RGBA PNG; normalize intentionally with a lossless tool')
    # Decode standard PNG row filters to inspect actual RGBA alpha and color count.
    stride=w*4; max_bytes=(stride+1)*h
    dec=zlib.decompressobj(); raw=dec.decompress(b''.join(idat),max_bytes+1)
    if len(raw)!=max_bytes or not dec.eof or dec.unused_data: raise ValueError('Unexpected pixel stream')
    prev=[0]*stride; colors=set(); alpha=set()
    def paeth(a,b,c):
        p=a+b-c; ds=[abs(p-a),abs(p-b),abs(p-c)]
        return (a,b,c)[ds.index(min(ds))]
    for y in range(h):
        mode=raw[y*(stride+1)]; row=list(raw[y*(stride+1)+1:(y+1)*(stride+1)])
        if mode>4: raise ValueError('Unknown PNG row filter')
        for x in range(stride):
            a=row[x-4] if x>=4 else 0; b=prev[x]; c=prev[x-4] if x>=4 else 0
            prediction=(0,a,b,(a+b)//2,paeth(a,b,c))[mode]
            row[x]=(row[x]+prediction)&255
        for x in range(0,stride,4):
            alpha.add(row[x+3])
            if row[x+3]: colors.add(tuple(row[x:x+3]))
        prev=row
    return {'size':[w,h],'opaque_colors':len(colors),'alpha_values':sorted(alpha),'structural_pass':True,'visual_review':'PENDING'}


def local(path):
    p=(ROOT/path).resolve()
    if not p.is_relative_to(ROOT) or p.suffix.lower()!='.png': raise ValueError('Use a project-local .png path')
    return p


def main():
    p=argparse.ArgumentParser(description=__doc__); s=p.add_subparsers(dest='cmd',required=True)
    g=s.add_parser('generate'); g.add_argument('kind',choices=['ingot','crystal','ore','tile','machine']); g.add_argument('palette',choices=sorted(PALETTES)); g.add_argument('output'); g.add_argument('--replace',action='store_true')
    v=s.add_parser('inspect'); v.add_argument('path'); v.add_argument('--size',type=int,choices=[16,32,64],default=16)
    a=p.parse_args()
    if a.cmd=='generate':
        path=local(a.output); path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('wb' if a.replace else 'xb') as f: f.write(encode(draw(a.kind,a.palette)))
        print(json.dumps(inspect(path),indent=2))
    else: print(json.dumps(inspect(local(a.path),a.size),indent=2))

if __name__=='__main__': main()
