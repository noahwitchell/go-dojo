#!/usr/bin/env python3
"""Turn raw KataGo game records into readable per-move digests for narrators.
Usage: python3 digest.py g01 [g02 ...]  -> prints text; or 'all' writes digest/gNN.txt
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
N = 9
LET = 'ABCDEFGHJ'


def idx(mv):
    if mv == 'pass':
        return -1
    return (N - int(mv[1:])) * N + LET.index(mv[0])


def name(i):
    return LET[i % N] + str(N - i // N)


def nbrs(i):
    x, y = i % N, i // N
    if x > 0: yield i - 1
    if x < N - 1: yield i + 1
    if y > 0: yield i - N
    if y < N - 1: yield i + N


def chain(b, i):
    c = b[i]; st = [i]; seen = {i}; libs = set()
    while st:
        p = st.pop()
        for q in nbrs(p):
            if b[q] == 0: libs.add(q)
            elif b[q] == c and q not in seen:
                seen.add(q); st.append(q)
    return seen, libs


def play(b, i, c):
    """returns list of captured stones"""
    b[i] = c
    o = 2 if c == 1 else 1
    cap = []
    for q in nbrs(i):
        if b[q] == o:
            s, l = chain(b, q)
            if not l:
                for p in s: b[p] = 0
                cap += list(s)
    s, l = chain(b, i)
    if not l:
        for p in s: b[p] = 0
    return cap


def region(points):
    if not points: return ''
    xs = sum(p % N for p in points) / len(points); ys = sum(p // N for p in points) / len(points)
    col = 'left' if xs < 2.8 else 'right' if xs > 5.2 else ''
    row = 'top' if ys < 2.8 else 'bottom' if ys > 5.2 else ''
    if col and row: return f'{row}-{col} corner'
    if row: return f'{row} side'
    if col: return f'{col} side'
    return 'center'


def ascii_board(b, last):
    out = ['    ' + ' '.join(LET)]
    for y in range(N):
        row = []
        for x in range(N):
            i = y * N + x
            ch = '.XO'[b[i]]
            row.append(ch)
        line = f'{N - y:>2}  ' + ' '.join(row)
        if last is not None and last >= 0 and last // N == y:
            line += f'   <- last move {name(last)}'
        out.append(line)
    return '\n'.join(out)


def groups_report(b, own):
    out = []
    seen = set()
    for i in range(N * N):
        if b[i] and i not in seen:
            s, l = chain(b, i); seen |= s
            c = b[i]
            o = sum(own[p] for p in s) / len(s)
            mine = o if c == 1 else -o
            if len(l) <= 2 or mine < 0.6:
                status = 'DEAD/captured soon' if mine < -0.3 else 'weak/unsettled' if mine < 0.6 else 'short of liberties'
                stones = ','.join(name(p) for p in sorted(s))
                out.append(f"  {'Black' if c == 1 else 'White'} [{stones}] {len(l)} libs, engine safety {mine:+.2f} -> {status}")
    return out


def digest(g):
    recs = g['recs']
    b = [0] * (N * N)
    lines = [f"GAME {g['id']}  (9x9, komi {g['komi']}, White strength: {g['profile']}, result {g['result']})",
             'Scores are Black\'s lead in points (positive = Black ahead). Ownership: +1 Black, -1 White.', '']
    prev = None
    for k, r in enumerate(recs):
        c = 1 if r['c'] == 'B' else 2
        who = 'Black' if c == 1 else 'White'
        mv = r['m']
        nxt_own = recs[k + 1]['before']['own'] if k + 1 < len(recs) else g['final']['own']
        after_score = recs[k + 1]['before']['score'] if k + 1 < len(recs) else g['final']['score']
        lines.append(f"=== Move {r['n']} · {who} {mv} ===")
        if c == 1:
            lines.append(ascii_board(b, prev))
        before_score = r['before']['score']
        lines.append(f"Score (Black's lead, komi included) before {before_score:+.1f}, after {after_score:+.1f}.")
        if r.get('loss', 0) > 0.8:
            lines.append(f"!! This move lost {r['loss']:.1f} points vs the engine's best ({r['before']['cands'][0]['m']}).")
        if c == 1:
            cs = ', '.join(f"{x['m']} ({x['s']:+.1f})" for x in r['before']['cands'][:6])
            lines.append(f"Engine's top Black choices: {cs}")
        t = r.get('threat')
        if t:
            gain = (before_score - t['score']) if c == 1 else (t['score'] - before_score)
            opp = 'White' if c == 1 else 'Black'
            lines.append(f"If {who} had passed instead, {opp} would play {t['m']} (then {' '.join(t['pv'][1:4])}); {who} would be {gain:.1f} points worse off.")
        if r.get('pv') and len(r['pv']) > 1:
            lines.append(f"Expected continuation after {mv}: {' '.join(r['pv'][1:5])}")
        if mv != 'pass':
            i = idx(mv)
            cap = play(b, i, c)
            if cap:
                lines.append(f"Captures {len(cap)} stone(s): {','.join(name(p) for p in sorted(cap))}")
            # atari / contact
            o = 2 if c == 1 else 1
            touched = set()
            for q in nbrs(i):
                if b[q] == o and q not in touched:
                    s, l = chain(b, q); touched |= s
                    lines.append(f"Touches {'White' if o == 2 else 'Black'} group [{','.join(name(p) for p in sorted(s))}] now {len(l)} libs" + (' (ATARI)' if len(l) == 1 else ''))
            s, l = chain(b, i)
            if len(s) > 1 or len(l) <= 2:
                lines.append(f"{who}'s group with the new stone: {len(s)} stones, {len(l)} libs")
            # what this move does compared with passing (both positions have the opponent to move)
            sign = 1 if c == 1 else -1
            if r.get('threat') and 'own' in r['threat']:
                base = r['threat']['own']
                gain_pts = [p for p in range(N * N) if sign * (nxt_own[p] - base[p]) > 0.3 and b[p] != (1 if c == 1 else 2) and max(abs(p % N - i % N), abs(p // N - i // N)) <= 2]
                if gain_pts:
                    lines.append(f"Engine hint (noisy): nearby points this move firms up vs passing: {region(gain_pts)} ({','.join(name(p) for p in gain_pts[:16])})")
        else:
            lines.append('PASS')
        if c == 1 and mv != 'pass':
            gr = groups_report(b, nxt_own)
            if gr:
                lines.append('Groups after the move (weak / unsettled / low liberties):')
                lines += gr
        prev = idx(mv) if mv != 'pass' else None
        lines.append('')
    lines.append(f"FINAL: {g['result']} (Black lead {g['final']['score']:+.1f})")
    lines.append(ascii_board(b, prev))
    return '\n'.join(lines)


if __name__ == '__main__':
    ids = sys.argv[1:]
    if ids == ['all']:
        os.makedirs(os.path.join(HERE, 'digest'), exist_ok=True)
        for f in sorted(os.listdir(os.path.join(HERE, 'raw'))):
            g = json.load(open(os.path.join(HERE, 'raw', f)))
            open(os.path.join(HERE, 'digest', f.replace('.json', '.txt')), 'w').write(digest(g))
    else:
        for i in ids:
            print(digest(json.load(open(os.path.join(HERE, 'raw', i + '.json')))))
