"""かんた式3連単の検証（2026-12-11 宣言どおり）。experiments.csv の【宣言】行を参照。"""
import sys, os, glob, itertools
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from lib.market import num, q_from_t3
import holdout
F = holdout.guard(pd.read_pickle(os.path.join(HERE, 'work', 'features.pkl')))
nat = F.set_index(['dt', 'jcd', 'R', 'boat']).nat.to_dict()
res = pd.read_csv(os.path.join(HERE, 'raw', 'odds44', 'results.csv'), dtype={'jcd': str, 'date': str})
res['jcd'] = res.jcd.str.zfill(2); res = res.set_index(['date', 'jcd', 'R'])
PAIRS = {f: sorted(itertools.permutations([b for b in range(1, 7) if b != f], 2)) for f in range(1, 7)}
idx = lambda f, s, t: PAIRS[f].index((s, t)) * 6 + f - 1
rows = []
for fp in sorted(glob.glob(os.path.join(HERE, 'raw', 'odds44', 'close_odds', '*.csv.gz'))):
    d = os.path.basename(fp)[:8]; C = pd.read_csv(fp, dtype={'jcd': str})
    for _, c in C.iterrows():
        jcd = c.jcd.zfill(2); R = int(c.R); t3 = [num(v) for v in str(c.t3).split()]; q = q_from_t3(t3)
        if q is None or (d, jcd, R) not in res.index: continue
        rr = res.loc[(d, jcd, R)]
        try: hit = tuple(int(x) for x in str(rr.sanrentan).split(':')[0].split('-')); pay = int(str(rr.sanrentan).split(':')[1])
        except Exception: continue
        ns = {b: nat.get((d, jcd, R, b)) for b in range(2, 7)}
        if any(v is None for v in ns.values()): continue
        weak = set(sorted(ns, key=lambda b: (ns[b], -b))[:2])        # 全国勝率が低い2艇（同率なら外枠を格下）
        combos = [(1, s, t) for s, t in PAIRS[1]]
        od = {cb: t3[idx(*cb)] for cb in combos}
        mk = sorted([cb for cb in combos if od[cb] > 0], key=lambda cb: od[cb])
        sets = {'A 1が頭の20通り全部': combos,
                'B 格下を外す': [cb for cb in combos if cb[1] not in weak and cb[2] not in weak],
                'C Bから市場の本線1組を外す': [cb for cb in combos if cb[1] not in weak and cb[2] not in weak and cb != mk[0]],
                'D Bから市場の上位3組を外す': [cb for cb in combos if cb[1] not in weak and cb[2] not in weak and cb not in mk[:3]]}
        for nm, s in sets.items():
            s = [cb for cb in s if od[cb] > 0]
            rows.append(dict(dt=d, set=nm, n=len(s), inv=100 * len(s), ret=pay if hit in s else 0, hit=hit in s, win1=hit[0] == 1, q1=q[0],
                             weak_in=(hit[1] in weak or hit[2] in weak) if hit[0] == 1 else None))
D = pd.DataFrame(rows); D['wk'] = pd.to_datetime(D.dt).dt.to_period('W').astype(str)
def rep(title, X):
    print('■' + title)
    g = X.groupby('set').agg(R=('n', 'size'), 点数=('n', 'mean'), 的中=('hit', 'mean'), inv=('inv', 'sum'), ret=('ret', 'sum'))
    g['回収率'] = (g.ret / g.inv * 100).round(1); g['的中'] = (g.的中 * 100).round(1); g['点数'] = g.点数.round(1)
    w = X.groupby(['set', 'wk']).apply(lambda x: x.ret.sum() / x.inv.sum() * 100).unstack()
    g['100%超えの週'] = (w > 100).sum(axis=1).astype(str) + '/' + w.notna().sum(axis=1).astype(str)
    print(g[['R', '点数', '的中', '回収率', '100%超えの週']].to_string())
rep('① 1号艇が実際に勝ったレース（イン逃げ予想が完璧なときの上限）', D[D.win1])
rep('② 市場の1号艇1着率60%以上のレース全部（イン逃げ予想＝市場と同じ）', D[D.q1 >= 0.6])
w1 = D[D.win1 & (D.set == 'A 1が頭の20通り全部')]
print(f'\n参考：1号艇が勝ったとき、2着か3着に格下（勝率の低い2艇）が入った割合 {w1.weak_in.mean():.1%}（ランダムなら約70%）')
print('\n■市場の1号艇1着率ごと：B（格下を外す）')
B = D[D.set == 'B 格下を外す'].copy(); B['qb'] = pd.cut(B.q1, [0, .4, .5, .6, .7, .8, 1])
t = B.groupby('qb').apply(lambda x: pd.Series({'R': len(x), '実際のイン逃げ率': x.win1.mean() * 100, '市場の見立て': x.q1.mean() * 100,
     'イン逃げ時の回収率': x[x.win1].ret.sum() / x[x.win1].inv.sum() * 100, '全部買った回収率': x.ret.sum() / x.inv.sum() * 100}))
t['必要なイン逃げ的中率'] = 100 / t['イン逃げ時の回収率'] * 100
print(t.round(1).to_string())
