"""データの土台を作る。raw/ → work/ に3つの表を書き出す（work/ はgitに入れない。いつでも作り直せる）。

  python3 build.py races     公式の番組表＋成績 → work/races.pkl（{(日付, 場, R): {K, B}}）
  python3 build.py features  1艇1行の特徴量 → work/features.pkl
  python3 build.py odds44    44日分の締切オッズ → work/odds44.pkl（1艇1行。q＝3連単の1着率, ev, 単勝払戻）
  python3 build.py all       上の3つを順に

どの表も holdout.guard を通すので、封印期間（holdout.SEALED_FROM 以降）は入らない。
"""
import sys, os, glob, pickle
from collections import defaultdict, deque
from concurrent.futures import ProcessPoolExecutor
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from lib import official
from lib.market import q_from_t3, num, entropy
import holdout

RAW = os.path.join(HERE, 'raw'); WORK = os.path.join(HERE, 'work'); os.makedirs(WORK, exist_ok=True)


def races():
    ks = sorted(glob.glob(os.path.join(RAW, 'official', 'k*.lzh')))
    ks = [k for k in ks if '20' + os.path.basename(k)[1:7] < holdout.SEALED_FROM]
    allr = {}
    with ProcessPoolExecutor(max(1, (os.cpu_count() or 2))) as ex:
        for res in ex.map(official.parse_day, ks, chunksize=10):
            allr.update(res)
    pickle.dump(allr, open(os.path.join(WORK, 'races.pkl'), 'wb'))
    print('races', len(allr))


def features():
    """1艇1行。過去の成績から作る特徴（平均STなど）は『その日より前』の走だけを使う（同じ日の結果は翌日から）。"""
    R = pickle.load(open(os.path.join(WORK, 'races.pkl'), 'rb'))
    hist = defaultdict(lambda: deque(maxlen=30)); rows = []; cur = None; buf = []
    for k in sorted(R):
        if k[0] != cur:
            for t, s, fr in buf: hist[t].append((s, fr))
            buf.clear(); cur = k[0]
        v = R[k]; Br = {r['boat']: r for r in v['B']['rows']}; Kr = {r['boat']: r for r in v['K']['rows']}
        if len(Kr) < 6: continue
        wind = v['K'].get('wind') or (None, np.nan, np.nan)
        for b in range(1, 7):
            br, kr = Br[b], Kr[b]; h = hist[br['toban']]; sts = [x[0] for x in h if x[0] is not None]
            rows.append(dict(dt=k[0], jcd=k[1], R=k[2], boat=b, toban=br['toban'], name=br['name'], cls=br['cls'], age=br['age'], wt=br['wt'],
                             nat=br['nat'], nat2=br['nat2'], loc=br['loc'], loc2=br['loc2'], mot2=br['mot2'], boat2=br['boat2'],
                             tenji=kr['tenji'], course=kr['course'],                       # course は本番の進入（展示の進入とほぼ同じだが厳密には事後）
                             ast=np.mean(sts) if len(sts) >= 3 else np.nan, sdst=np.std(sts) if len(sts) >= 5 else np.nan,
                             maeduke=np.mean([x[1] for x in h]) if h else 0.0, nh=len(h),
                             wdir=wind[0], wspd=wind[1], wave=wind[2],                        # 風と波は成績表の値（レース時点。厳密には事後）
                             win=int(v['K']['win'] == b), pay=v['K']['pay'] if v['K']['win'] == b else 0,
                             fin=kr['fin'], st=kr['st'], kimarite=v['K'].get('kimarite')))
        for b in range(1, 7):
            try: s = float(Kr[b]['st'])
            except ValueError: s = None
            buf.append((Br[b]['toban'], s, b - Kr[b]['course']))
    D = holdout.guard(pd.DataFrame(rows))
    D.to_pickle(os.path.join(WORK, 'features.pkl')); print('features', D.shape)


def odds44():
    res = pd.read_csv(os.path.join(RAW, 'odds44', 'results.csv'), dtype={'jcd': str, 'date': str})
    pay = {}
    for _, r in res.iterrows():
        for x in str(r.tansho).split():
            if ':' in x:
                b, p = x.split(':'); pay[(r.date, r.jcd.zfill(2), int(r.R), int(b))] = int(p)
    rows = []
    for f in sorted(glob.glob(os.path.join(RAW, 'odds44', 'close_odds', '*.csv.gz'))):
        d = os.path.basename(f)[:8]; C = pd.read_csv(f, dtype={'jcd': str})
        for _, c in C.iterrows():
            q = q_from_t3([num(v) for v in str(c.t3).split()]); tan = [num(v) for v in str(c.tf).split()[:6]]
            if q is None or len(tan) < 6: continue
            e = entropy(q); jcd = c.jcd.zfill(2)
            for b in range(6):
                rows.append(dict(dt=d, jcd=jcd, R=int(c.R), boat=b + 1, q=q[b], q1=q[0], ent=e, o=tan[b] or np.nan,
                                 ev=q[b] * tan[b] if tan[b] else np.nan, ret=pay.get((d, jcd, int(c.R), b + 1), 0)))
    D = holdout.guard(pd.DataFrame(rows))
    D.to_pickle(os.path.join(WORK, 'odds44.pkl')); print('odds44', D.shape)


if __name__ == '__main__':
    step = sys.argv[1] if len(sys.argv) > 1 else 'all'
    for name, fn in [('races', races), ('features', features), ('odds44', odds44)]:
        if step in (name, 'all'): fn()
