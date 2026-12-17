#!/usr/bin/env python3
"""Složí build/sumice.pk3 z vygenerované mapy (build/TEXTMAP) a textur (build/pk3/)."""
import os, struct, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = os.path.join(ROOT, 'build')
SRC = os.path.join(ROOT, 'pk3src')   # ručně psané lumpy (MAPINFO, DECORATE, …)


def wad(lumps):
    """PWAD z [(jméno, data)]"""
    data = b''
    dirs = []
    off = 12
    for name, d in lumps:
        dirs.append((off, len(d), name))
        data += d
        off += len(d)
    head = struct.pack('<4sii', b'PWAD', len(lumps), off)
    dr = b''.join(struct.pack('<ii8s', o, l, n.encode().ljust(8, b'\0')) for o, l, n in dirs)
    return head + data + dr


def main():
    textmap = open(os.path.join(B, 'TEXTMAP'), 'rb').read()
    mapwad = wad([('MAP01', b''), ('TEXTMAP', textmap), ('ENDMAP', b'')])
    out = os.path.join(B, 'sumice.pk3')
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('maps/MAP01.wad', mapwad)
        for base in (os.path.join(B, 'pk3'), SRC):
            for dp, _, fs in os.walk(base):
                for f in sorted(fs):
                    p = os.path.join(dp, f)
                    z.write(p, os.path.relpath(p, base))
    print('hotovo:', out, os.path.getsize(out) // 1024, 'kB')


if __name__ == '__main__':
    main()
