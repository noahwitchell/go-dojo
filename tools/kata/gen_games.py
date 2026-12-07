#!/usr/bin/env python3
"""Generate 9x9 study games with KataGo (Black strong, White of varied strength)
and record per-move analysis for narration.

Usage: python3 gen_games.py <count> [first_index]
Writes tools/kata/raw/gNN.json
"""
import json, os, random, subprocess, sys, threading, queue
from concurrent.futures import ThreadPoolExecutor
POOL = ThreadPoolExecutor(48)

HERE = os.path.dirname(os.path.abspath(__file__))
N = 9
KOMI = 7.5
LET = 'ABCDEFGHJ'
MODEL = open(os.path.join(HERE, 'model.txt')).read().strip()
os.makedirs(os.path.join(HERE, 'raw'), exist_ok=True)


class Kata:
    def __init__(self):
        self.p = subprocess.Popen(
            ['katago', 'analysis', '-config', os.path.join(HERE, 'analysis.cfg'), '-model', MODEL,
             '-override-config', 'numAnalysisThreads=8,numSearchThreadsPerAnalysisThread=4'],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=open('/tmp/kata_stderr.txt','w'), text=True, bufsize=1)
        self.lock = threading.Lock()
        self.waiting = {}
        self.n = 0
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        for line in self.p.stdout:
            try:
                r = json.loads(line)
            except Exception:
                continue
            q = self.waiting.pop(r.get('id'), None)
            if q:
                q.put(r)

    def ask(self, moves, visits, ownership=True, policy=False):
        with self.lock:
            self.n += 1
            qid = 'q%d' % self.n
            q = queue.Queue()
            self.waiting[qid] = q
            req = {'id': qid, 'moves': moves, 'rules': 'chinese', 'komi': KOMI, 'boardXSize': N, 'boardYSize': N,
                   'maxVisits': visits, 'includeOwnership': ownership, 'includePolicy': policy}
            self.p.stdin.write(json.dumps(req) + '\n')
            self.p.stdin.flush()
        r = q.get(timeout=600)
        if 'error' in r:
            raise RuntimeError(r)
        return r


def own_list(r):
    # KataGo ownership is row-major from the top row; positive = Black (reportAs BLACK)
    return [round(v, 2) for v in r['ownership']]


def cands(r, k=10):
    out = []
    for m in sorted(r['moveInfos'], key=lambda m: m['order'])[:k]:
        out.append({'m': m['move'], 'v': m['visits'], 's': round(m['scoreLead'], 2),
                    'w': round(m['winrate'], 3), 'pv': m['pv'][:6]})
    return out


PROFILES = {
    'strong': (0.2, 1.5, 5.0),
    'club': (0.30, 2.0, 8.0),
    'weak': (0.45, 3.0, 15.0),
}


def play_game(kata, idx, profile, seed):
    rng = random.Random(seed)
    mprob, lo, hi = PROFILES[profile]
    moves, recs = [], []
    passes = 0
    result = None
    while len(moves) < 90:
        color = 'B' if len(moves) % 2 == 0 else 'W'
        r = kata.ask(moves, 700, policy=True)
        info = sorted(r['moveInfos'], key=lambda m: m['order'])
        best = info[0]
        rec = {'n': len(moves) + 1, 'c': color, 'before': {'score': round(r['rootInfo']['scoreLead'], 2),
               'win': round(r['rootInfo']['winrate'], 3), 'own': own_list(r), 'cands': cands(r)}}
        chosen = best
        sign = 1 if color == 'B' else -1  # how much the mover likes a higher black scoreLead
        ok = [m for m in info if m['visits'] >= 5 and m['move'] != 'pass']
        if len(moves) < 4:
            # opening variety: anything within 1.2 points of best
            pool = [m for m in ok if sign * (best['scoreLead'] - m['scoreLead']) <= 1.2]
            if pool:
                chosen = rng.choice(pool)
        # score the policy's other plausible moves too (for White's mistakes and Black guess feedback)
        pol = r.get('policy') or []
        known = {m['move'] for m in info if m['visits'] >= 20}
        extra = [i for i in sorted(range(N * N), key=lambda i: -pol[i]) if pol[i] > 0.004][:14]
        extra = [LET[i % N] + str(N - i // N) for i in extra]
        extra = [m for m in extra if m not in known]
        evals = {}
        if extra and (color == 'B' or (len(moves) >= 4 and rng.random() < mprob)):
            futs = {m: POOL.submit(kata.ask, moves + [[color, m]], 150, False) for m in extra}
            for m, f in futs.items():
                evals[m] = f.result()['rootInfo']['scoreLead']
            if color == 'B':
                for m, sc in evals.items():
                    rec['before']['cands'].append({'m': m, 'v': 150, 's': round(sc, 2), 'w': None, 'pv': []})
            else:
                pool = [m for m, sc in evals.items() if lo <= sign * (best['scoreLead'] - sc) <= hi]
                if pool:
                    m = rng.choice(pool)
                    chosen = {'move': m, 'pv': [m], 'scoreLead': evals[m]}
                    rec['mistake'] = round(sign * (best['scoreLead'] - evals[m]), 1)
        if chosen['move'] == 'pass' or best['move'] == 'pass':
            # play out the neutral points and borders before passing, so the end looks finished
            own0 = rec['before']['own']
            def neutral(m):
                x, y = LET.index(m['move'][0]), N - int(m['move'][1:])
                return abs(own0[y * N + x]) < 0.7
            fill = [m for m in ok if sign * (best['scoreLead'] - m['scoreLead']) <= 0.6 and neutral(m)]
            if fill:
                chosen = fill[0]
        mv = chosen['move']
        # after the opponent passes, don't fill your own territory: pass too
        if moves and moves[-1][1] == 'pass' and mv != 'pass':
            x, y = LET.index(mv[0]), N - int(mv[1:])
            if sign * rec['before']['own'][y * N + x] > 0.7:
                mv = 'pass'; chosen = {'move': 'pass', 'pv': [], 'scoreLead': best['scoreLead']}
        rec['m'] = mv
        rec['pv'] = chosen['pv'][:6]
        rec['loss'] = round(sign * (best['scoreLead'] - chosen['scoreLead']), 2)
        # threat: what the opponent would do if the mover passed here
        if mv != 'pass':
            t = kata.ask(moves + [[color, 'pass']], 300)
            ti = sorted(t['moveInfos'], key=lambda m: m['order'])[0]
            rec['threat'] = {'m': ti['move'], 'score': round(t['rootInfo']['scoreLead'], 2), 'pv': ti['pv'][:5], 'own': own_list(t)}
        moves.append([color, mv])
        recs.append(rec)
        if mv == 'pass':
            passes += 1
            if passes >= 2:
                break
        else:
            passes = 0
        # resign check after the move
        if len(moves) >= 30 and len(moves) % 2 == 1:
            lead = best['scoreLead'] if chosen is best else chosen['scoreLead']
            if lead > 30:
                result = 'B+R'
                break
    fin = kata.ask(moves, 800)
    lead = fin['rootInfo']['scoreLead']
    final = {'score': round(lead, 2), 'own': own_list(fin)}
    if not result:
        pts = round(lead * 2) / 2
        if abs(pts - round(pts)) < 0.01:
            pts += 0.5 if lead > pts else -0.5
        result = ('B+%g' % pts) if pts > 0 else ('W+%g' % -pts)
    g = {'id': 'g%02d' % idx, 'profile': profile, 'seed': seed, 'komi': KOMI, 'size': N, 'moves': moves,
         'recs': recs, 'final': final, 'result': result}
    with open(os.path.join(HERE, 'raw', 'g%02d.json' % idx), 'w') as f:
        json.dump(g, f)
    print('done', g['id'], profile, len(moves), result, flush=True)


def main():
    count = int(sys.argv[1])
    first = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    kata = Kata()
    order = ['club', 'strong', 'weak', 'club', 'club', 'strong', 'weak', 'club', 'strong', 'club']
    ths = []
    for k in range(count):
        idx = first + k
        prof = order[(idx - 1) % len(order)]
        th = threading.Thread(target=play_game, args=(kata, idx, prof, 1000 + idx * 17))
        th.start()
        ths.append(th)
    for th in ths:
        th.join()
    kata.p.stdin.close()


if __name__ == '__main__':
    main()
