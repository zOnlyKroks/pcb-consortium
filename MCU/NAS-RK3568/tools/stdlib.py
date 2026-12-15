"""KiCad standard library symbols: text for embedding, and pin positions."""
import os
import re

SYMDIR = r'C:\Program Files\KiCad\10.0\share\kicad\symbols'
_cache = {}


def _block(s, i):
    d = 0
    j = i
    while True:
        c = s[j]
        d += c == '('
        d -= c == ')'
        j += 1
        if d == 0:
            return s[i:j]


def text(libid):
    """symbol definition renamed to lib:name, as lib_symbols wants it"""
    if libid not in _cache:
        lib, name = libid.split(':')
        s = open(os.path.join(SYMDIR, lib + '.kicad_sym'), encoding='utf-8').read()
        i = s.index('\n\t(symbol %s' % ('"%s"' % name)) + 2
        t = _block(s, i)
        assert '(extends' not in t, libid
        _cache[libid] = t.replace('(symbol "%s"' % name, '(symbol "%s"' % libid, 1)
    return _cache[libid]


def pins(libid):
    """pin number -> (x, y, angle) of the pin's connection point, symbol coordinates (y up)"""
    out = {}
    for m in re.finditer(r'\(pin \w+ \w+\s*\(at ([-\d.]+) ([-\d.]+) (\d+)\)(.*?)\(number "([^"]+)"', text(libid), re.S):
        out[m.group(5)] = (float(m.group(1)), float(m.group(2)), int(m.group(3)))
    return out


def place(libid, angle):
    """pin number -> (dx, dy, outward direction) in schematic coordinates (y down) for a symbol at angle"""
    out = {}
    for n, (x, y, a) in pins(libid).items():
        sx, sy = x, -y
        # the pin points from its end into the body; outward is the opposite
        d = {0: (-1, 0), 90: (0, 1), 180: (1, 0), 270: (0, -1)}[a]
        for _ in range(angle // 90):
            sx, sy = sy, -sx
            d = (d[1], -d[0])
        out[n] = (round(sx, 3), round(sy, 3), d)
    return out


if __name__ == '__main__':
    for s in ('Device:R', 'Device:C', 'Device:L', 'Device:FerriteBead', 'Device:C_Polarized', 'Device:D_TVS',
              'Device:LED', 'Device:Fuse', 'Device:Crystal', 'Device:Crystal_GND24', 'Switch:SW_Push',
              'Switch:SW_Push_Dual', 'Connector_Generic:Conn_01x02', 'Connector_Generic:Conn_01x03',
              'Connector:Screw_Terminal_01x02', 'power:GND', 'power:VCC', 'power:+12V', 'power:PWR_FLAG'):
        print(s, pins(s), place(s, 90))
