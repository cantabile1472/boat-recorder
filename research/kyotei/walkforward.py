"""ウォークフォワード検証。期間を区切って「それより前だけで決めて、次の期間で試す」を順にずらしていく。

  python3 walkforward.py zure            締切オッズのズレ（期待値1.2以上・イン鉄板見送り）を週ごとに
  python3 walkforward.py b1b_topnat      1号艇B級のとき2〜5号艇で全国勝率1位の単勝（オッズなし）を月ごとに
  python3 walkforward.py winner_gbm      1号艇が負けたレースの勝者モデル（月ごとに学習し直す）

新しい作戦を足すときは RULES に関数を1つ足す。
  ・しきい値なしのルール：rule(test_df) → 買う行
  ・学習が要るもの：rule(train_df, test_df) → 買う行（train_df はテスト期間より前のデータだけ）
結果は「期間ごとの点数・的中・回収率」と、全期間で100%を超えた期間の数。準ホールドアウト（holdout.SEMI_HOLDOUT）は別枠で表示する。
実行するたびに experiments.csv へ1行追記する（--nolog で追記しない）。
"""
import sys, os, csv, datetime
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import holdout
WORK = os.path.join(HERE, 'work')


def load(name):
    return holdout.guard(pd.read_pickle(os.path.join(WORK, name + '.pkl')))


# ---------- 作戦 ----------
def zure(test, ev_min=1.2, o_max=30, iron=0.68):
    """締切オッズで判定した仮の成績（実際には締切前に買うので、これは上限）"""
    return test[(test.boat <= 5) & (test.o > 0) & (test.o < o_max) & (test.ev >= ev_min) & (test.q1 < iron)]


def b1b_topnat(test):
    t = test.copy(); t['rid'] = t.dt + t.jcd + t.R.astype(str)
    b1 = t[t.boat == 1].set_index('rid').cls
    x = t[t.rid.map(b1).isin(['B1', 'B2']) & t.boat.between(2, 5)].dropna(subset=['nat'])
    return x.sort_values(['rid', 'nat', 'boat'], ascending=[True, False, True]).groupby('rid').head(1)


def winner_gbm(train, test):
    """1号艇が負けたレースで、2〜6号艇のどれが勝つかを当てる（的中率を見る。賭けではない）"""
    from sklearn.ensemble import HistGradientBoostingClassifier
    def prep(D):
        D = D.copy(); D['rid'] = D.dt + D.jcd + D.R.astype(str); D['A'] = D.cls.map({'A1': 3, 'A2': 2, 'B1': 1, 'B2': 0})
        g = D.groupby('rid')
        for c in ['nat', 'nat2', 'mot2', 'tenji', 'ast']: D[c + '_d'] = D[c] - g[c].transform('mean')
        D['trank'] = g.tenji.rank(); lose = D[D.boat == 1].set_index('rid').win == 0
        return D[(D.boat > 1) & D.rid.map(lose).fillna(False)]
    F = ['boat', 'A', 'nat_d', 'nat2_d', 'mot2_d', 'tenji_d', 'trank', 'ast_d', 'sdst', 'maeduke']
    tr, te = prep(train), prep(test)
    m = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, min_samples_leaf=80, random_state=0).fit(tr[F], tr.win)
    te['p'] = m.predict_proba(te[F])[:, 1]
    return te.sort_values('p').groupby('rid').tail(1).assign(ret=lambda x: x.win * 100)   # ret=的中なら100（的中率をそのまま回収率の欄に出す）


RULES = {'zure': ('odds44', zure, 'W'), 'b1b_topnat': ('features', b1b_topnat, 'M'), 'winner_gbm': ('features', winner_gbm, 'M')}


def run(name, log=True, note=''):
    src, fn, freq = RULES[name]; D = load(src)
    if 'ret' not in D: D['ret'] = D.pay
    D['per'] = pd.to_datetime(D.dt).dt.to_period(freq).astype(str)
    pers = sorted(D.per.unique()); needs_train = fn.__code__.co_argcount >= 2 and fn.__code__.co_varnames[0] == 'train'
    out = []
    for i, p in enumerate(pers):
        te = D[D.per == p]
        if needs_train:
            tr = D[D.dt < te.dt.min()]
            if tr.dt.nunique() < 60: continue          # 学習に最低60日
            b = fn(tr, te)
        else:
            b = fn(te)
        if len(b) == 0: continue
        out.append(dict(期間=p, 点数=len(b), 的中=round((b.ret > 0).mean() * 100, 1), 回収率=round(b.ret.mean(), 1), 準HO=holdout.is_semi(te.dt.max())))
    R = pd.DataFrame(out)
    dev, semi = R[~R.準HO], R[R.準HO]
    print(R.to_string(index=False))
    wsum = lambda x: round((x.回収率 * x.点数).sum() / x.点数.sum(), 1) if len(x) else None
    over = f'{(dev.回収率 > 100).sum()}/{len(dev)}'
    print(f'\n開発期間：回収率{wsum(dev)}%（100%超えの期間 {over}）  準ホールドアウト：{wsum(semi)}%')
    if log:
        with open(os.path.join(HERE, 'experiments.csv'), 'a', newline='', encoding='utf-8') as f:
            csv.writer(f).writerow([datetime.date.today().isoformat(), name, f'walkforward {freq}', f'{pers[0]}〜{pers[-1]}', int(R.点数.sum()),
                                    wsum(dev), over, wsum(semi), 'no', note])
    return R


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    run(args[0], log='--nolog' not in sys.argv, note=' '.join(args[1:]))
