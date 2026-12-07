#!/usr/bin/env python3
"""Validate narration files: python3 check_narr.py g01 g02 ..."""
import json, os, sys, re

HERE = os.path.dirname(os.path.abspath(__file__))
COORD = re.compile(r'^[A-HJ][1-9]$')
bad = 0
for gid in sys.argv[1:]:
    raw = json.load(open(os.path.join(HERE, 'raw', gid + '.json')))
    try:
        n = json.load(open(os.path.join(HERE, 'narr', gid + '.json')))
    except Exception as e:
        print(gid, 'INVALID JSON', e); bad += 1; continue
    errs = []
    total = len(raw['moves'])
    missing = [k for k in range(1, total + 1) if not n.get('notes', {}).get(str(k), '').strip()]
    if missing: errs.append(f'missing notes for moves {missing}')
    extra = [k for k in n.get('notes', {}) if not k.isdigit() or int(k) > total]
    if extra: errs.append(f'notes for moves that do not exist: {extra}')
    for key in ('title', 'summary', 'plan', 'clarity'):
        if not n.get(key): errs.append('missing ' + key)
    for k, v in n.get('aim', {}).items():
        if int(k) > total or raw['moves'][int(k) - 1][0] != 'B': errs.append(f'aim on non-Black move {k}')
        for part in v.split():
            ends = part.split('-')
            if len(ends) > 2 or not all(COORD.match(e) for e in ends): errs.append(f'bad aim "{v}" at {k}')
    for k, v in n.get('focus', {}).items():
        if not all(COORD.match(c) for c in v): errs.append(f'bad focus at {k}: {v}')
    for p in n.get('plan', []):
        if not (isinstance(p, list) and len(p) == 2 and 1 <= int(p[0]) <= total): errs.append(f'bad plan entry {p}')
    print(gid, 'OK' if not errs else 'PROBLEMS:\n  ' + '\n  '.join(errs), f'({total} moves)')
    bad += bool(errs)
sys.exit(1 if bad else 0)
