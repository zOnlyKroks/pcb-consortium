"""Tiny KiCad s-expression helpers (text slicing, no reformatting)."""
import re

BS = chr(92)
LP = chr(40)


def block_end(t, i):
    """index just past the balanced block starting at t[i] (an opening paren)"""
    d = 0
    k = i
    n = len(t)
    instr = False
    while k < n:
        c = t[k]
        if instr:
            if c == BS:
                k += 1
            elif c == '"':
                instr = False
        else:
            if c == '"':
                instr = True
            elif c == LP:
                d += 1
            elif c == ')':
                d -= 1
                if d == 0:
                    return k + 1
        k += 1
    raise ValueError("unbalanced")


def children(t, i0, i1):
    """yield (start, end) of the direct child forms between t[i0:i1]"""
    k = i0
    while k < i1:
        if t[k] == LP:
            e = block_end(t, k)
            yield k, e
            k = e
        else:
            k += 1


def load(p):
    return open(p, encoding='utf8', newline='').read().replace('\r\n', '\n')


def head(t, a):
    m = re.match(r'.(\w+)', t[a:a + 60])
    return m[1]


def top_items(t):
    s = t.index(LP)
    return [(head(t, a), a, b) for a, b in children(t, s + 1, block_end(t, s) - 1)]


PROP = re.compile(r'.property "([^"]*)" "([^"]*)"')


def props(blk):
    """property name -> value of the direct 'property' children of a symbol block"""
    out = {}
    s = blk.index(LP) + 1
    for a, b in children(blk, s, len(blk) - 1):
        if blk.startswith(LP + 'property', a):
            m = PROP.match(blk[a:b])
            out[m[1]] = m[2]
    return out
